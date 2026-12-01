# -*- coding: utf-8 -*-
"""组件巡检框架：按清单对 MySQL/PostgreSQL/Redis/Elasticsearch/Nacos/Nginx/RocketMQ/XXL-JOB/EMQX/Cassandra
执行自动巡检；无法自动探测的细项作为「手动巡检项」返回给用户填写。
另含 K8S 集群节点 Ready 与工作负载(Deployment/DaemonSet/StatefulSet) Ready 检查。
每个组件条目结构:
  {id, name, type, host, port, username, password, enabled, extra:{...}, manual_items:[{name, note}]}
check 返回: {"ok": bool, "error": str, "items": [{"name", "status"(正常/异常/手动), "detail"}]}
"""
import json
import socket
import base64
import tempfile
import os
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

STATUS_OK = "正常"
STATUS_BAD = "异常"
STATUS_WARN = "警告"
STATUS_MANUAL = "手动"

COMPONENT_TYPES = [
    "elasticsearch", "nacos", "nginx", "kafka",
    "rocketmq", "xxl-job", "emqx", "cassandra",
    "rabbitmq", "traefik", "flink",
]

# 《中间件巡检表》自动化实现（mw_checks.py）：覆盖 Redis/Nacos/Kafka/XXL-JOB/EMQX/
# RabbitMQ/Nginx/Traefik/Flink 的可自动化巡检项，集群内服务经 K8s Pod exec 执行。
try:
    import mw_checks as _mw
except Exception:      # pragma: no cover
    _mw = None

# 数据库类深度巡检（统一归入「数据库」类别，不再单独建组件）
DB_TYPES = ["mysql", "postgresql", "redis", "cassandra"]

# 《中间件与数据库运维巡检清单》对照：无法自动探测的项目以「手动巡检项」列出，留给人工填写
# 说明：Cassandra / Elasticsearch / PostgreSQL / MySQL 的清单项已基本自动化，
#       此处只保留确实无法自动获取的少数项目。
CHECKLIST_MANUAL_ITEMS = {
    "elasticsearch": [
        {"name": "服务日志异常", "note": "节点异常重启、分片损坏（需服务端日志权限）"},
    ],
    "cassandra": [
        {"name": "Repair 执行覆盖", "note": "gc_grace_seconds 内是否完成一次 repair（需业务侧确认）"},
        {"name": "Hints 堆积", "note": "hints 堆积占用磁盘且需 repair（需业务侧确认）"},
        {"name": "键空间与副本配置", "note": "RF 不足时单节点故障即丢数据（需业务侧确认）"},
        {"name": "磁盘 IO 与延迟分布", "note": "写超时/读超时/请求堆积（需业务侧确认）"},
        {"name": "集群时钟同步", "note": "时间漂移导致数据覆盖与删除复活（需业务侧确认）"},
    ],
    "redis": [
        {"name": "大 Key / 热 Key", "note": "--bigkeys/--hotkeys 需全库扫描，会阻塞业务，须低峰期人工执行"},
    ],
    "rocketmq": [
        {"name": "主从同步状态", "note": "broker 角色与 slave 同步进度"},
        {"name": "消息堆积", "note": "堆积超 fileReservedTime 后消息会被删除"},
        {"name": "消费者在线与订阅关系", "note": "同组订阅不一致会丢消息"},
        {"name": "重试与死信队列", "note": "DLQ 需人工补偿"},
        {"name": "磁盘使用率与过期清理", "note": "磁盘 85% 以上转只读"},
        {"name": "页缓存与刷盘", "note": "页缓存不足导致写盘 IO 飙升"},
        {"name": "生产/消费 TPS 与延迟", "note": "发送超时、消费变慢"},
        {"name": "JVM 与 GC", "note": "长 GC 造成 broker 假死"},
        {"name": "Topic 与队列配置", "note": "队列不均导致单 broker 热点"},
        {"name": "定时与事务消息", "note": "延迟消息不投递、事务消息悬而未决"},
        {"name": "连接与带宽", "note": "带宽打满导致发送超时"},
        {"name": "访问控制与配置合规", "note": "未授权访问导致消息被消费或删除"},
        {"name": "Broker 日志异常", "note": "数据文件损坏、broker 启动失败"},
        {"name": "版本与配置一致性", "note": "滚动升级失败、主从行为不一致"},
    ],
    "kafka": [
        {"name": "请求处理与延迟", "note": "需 JMX 采集与压测抽样（kafka-producer-perf-test），不宜常规自动执行"},
    ],
    "xxl-job": [
        {"name": "xxl_job 日志表与数据库增长", "note": "需调度中心数据库权限统计 xxl_job_log 行数与表空间"},
    ],
    "emqx": [
        {"name": "告警规则覆盖与送达验证", "note": "需核对告警 Webhook 配置并模拟告警验证送达"},
    ],
    "nacos": [
        {"name": "慢 SQL 与主从延迟", "note": "需 Nacos 所用数据库的慢查询日志与主从状态"},
        {"name": "配置与实例数据量增长", "note": "需 config_info/instance 表统计权限（周环比）"},
    ],
    "nginx": [
        {"name": "upstream 后端实际可用性", "note": "需结合业务探测确认各后端节点可用与权重合理"},
    ],
    "traefik": [
        {"name": "请求错误率与延迟", "note": "需 Prometheus 指标或访问日志聚合（P95/P99、5xx 比例）"},
        {"name": "配置备份与回滚能力", "note": "需核对配置/acme.json 备份与回滚演练记录"},
    ],
    "flink": [
        {"name": "Savepoint 与恢复能力", "note": "需触发 savepoint 并验证恢复（需存储权限与恢复演练）"},
    ],
    "rabbitmq": [
        {"name": "镜像与仲裁队列同步", "note": "需 list_queues 镜像状态与 quorum leader 逐队列核对"},
        {"name": "交换机、绑定与不可路由消息", "note": "需 list_exchanges/list_bindings 与 unroutable 指标"},
        {"name": "死信队列与 TTL", "note": "需核对 x-dead-letter-exchange/TTL 与死信堆积"},
    ],
}


# 常见端口 -> 服务名（自动探测用，端口无法识别时的兜底）
SERVICE_PORT_GUESS = {
    22: "SSH", 80: "Nginx/HTTP", 443: "HTTPS", 6443: "K8S API Server",
    2181: "ZooKeeper", 2379: "etcd", 2381: "etcd Client", 3306: "MySQL",
    5432: "PostgreSQL", 6379: "Redis", 6380: "Redis Sentinel",
    8080: "HTTP/XXL-JOB", 8081: "HTTP", 8443: "HTTPS", 8848: "Nacos",
    9042: "Cassandra", 9160: "Cassandra", 9200: "Elasticsearch", 9300: "ES Transport",
    9090: "Kafka控制台", 9092: "Kafka",
    9876: "RocketMQ NameServer", 10909: "RocketMQ Broker", 10911: "RocketMQ Broker",
    10912: "RocketMQ Broker", 18083: "EMQX Dashboard", 1883: "MQTT", 27017: "MongoDB",
    5672: "RabbitMQ", 15672: "RabbitMQ 管理", 3000: "Grafana", 8086: "InfluxDB",
    2181: "ZooKeeper", 6667: "Cassandra", 7000: "Cassandra", 7001: "Cassandra",
    10250: "K8S Kubelet", 10255: "K8S ReadOnly", 10256: "K8S Healthz",
    10257: "K8S Controller", 10259: "K8S Scheduler", 24224: "K8S Flannel",
    33060: "MySQL", 16379: "Redis", 36379: "Redis", 6380: "Redis Sentinel",
    8081: "Flink", 8082: "Flink", 6123: "Flink", 9000: "Flink",
    18080: "Kuboard", 8000: "应用服务", 5557: "RocketMQ Dashboard",
    18081: "RocketMQ Dashboard", 10909: "RocketMQ Broker", 10912: "RocketMQ Broker",
}


def _item(name, status, detail=""):
    return {"name": name, "status": status, "detail": detail or ""}


def _manual_items(entry):
    out = []
    for it in (entry.get("manual_items") or []):
        if isinstance(it, dict) and (it.get("name") or "").strip():
            out.append(_item(it["name"].strip(), STATUS_MANUAL, it.get("note") or ""))
    return out


def _http_json(url, timeout=5, headers=None, method="GET", data=None, auth=None):
    """极简 HTTP 客户端，返回 (status_code, body_text)；失败抛异常。
    内网地址一律绕过系统代理（HTTP_PROXY 环境变量会把内网请求也转发给代理，导致 404/失败）。"""
    import urllib.request
    import urllib.parse
    req = urllib.request.Request(url, method=method)
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    for k, v in (headers or {}).items():
        req.add_header(k, str(v))
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode("utf-8")).decode("ascii")
        req.add_header("Authorization", "Basic " + token)
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, data=body, timeout=timeout) as resp:
        return int(getattr(resp, "status", 0) or 0), resp.read().decode("utf-8", "replace")


def _resp_command(host, port, *parts, password=None, timeout=5):
    """原生 RESP 执行单条 Redis 命令，返回解码字符串（简易实现，内联 INFO 场景）。"""
    def enc(s):
        b = str(s).encode("utf-8")
        return f"${len(b)}\r\n".encode() + b + b"\r\n"
    s = socket.socket()
    s.settimeout(timeout)
    s.connect((host, int(port)))
    if password:
        s.sendall(f"*2\r\n".encode() + enc(password))
        r = s.recv(256)
        if not r.startswith(b"+OK"):
            s.close()
            raise RuntimeError("Redis AUTH 失败")
    out = f"*{len(parts)}\r\n".encode()
    for p in parts:
        out += enc(p)
    s.sendall(out)
    buf = b""
    while True:
        try:
            chunk = s.recv(65536)
        except socket.timeout:
            break
        if not chunk:
            break
        buf += chunk
        if b"\r\n" in buf and (buf.rstrip().endswith(b"\r\n")):
            # 尽量读全（INFO/慢日志等多行）；简单以双 CRLF 结尾判断
            if len(buf) > 2 and buf.endswith(b"\r\n"):
                break
    s.close()
    text = buf.decode("utf-8", "replace")
    # 去掉 bulk string 头部 $N\r\n
    if text.startswith("$"):
        idx = text.find("\r\n")
        if idx >= 0:
            text = text[idx + 2:]
    return text.rstrip("\r\n")


def _parse_info(text):
    info = {}
    for line in text.splitlines():
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        info[k.strip()] = v.strip()
    return info


# 数据监控类组件（node-exporter / prometheus 等）：非业务中间件，不纳入巡检
MONITORING_KEYWORDS = (
    "node_exporter", "node-exporter", "nodeexporter",
    "prometheus", "pushgateway", "telegraf", "collectd", "zabbix_agent",
    "filebeat", "logstash_exporter", "blackbox_exporter", "alertmanager",
    "exporter",
)
# 监控类常用端口（无进程名可识别时按端口判定）
MONITORING_PORTS = {9100, 9113, 9114, 9090, 9115, 9187}


def _is_monitoring_name(name):
    """判断是否为数据监控类组件（不巡检）。"""
    low = (name or "").strip().lower()
    if not low:
        return False
    return any(k in low for k in MONITORING_KEYWORDS)


# ---------- MySQL / PostgreSQL：性能与锁 ----------
def _slow_query_seconds(entry):
    """慢 SQL 判定阈值（秒）：来自阈值设置 thresholds.database.slow_query_time，默认 3 秒。"""
    try:
        v = entry.get("slow_query_seconds")
        if v is None:
            v = (entry.get("extra") or {}).get("slow_query_seconds")
        if v is None:
            v = 3
        v = float(v)
        if v <= 0:
            v = 3
        return min(3600.0, max(0.1, v))
    except (TypeError, ValueError):
        return 3.0


def _mysql_running_slow_queries(cur, slow_sec):
    """返回 (超过阈值的执行中查询数, 最长耗时秒, 错误信息)。
    普通账号可能没有 PROCESS 权限：依次降级 information_schema → performance_schema → SHOW。"""
    attempts = [
        ("SELECT COUNT(*), COALESCE(MAX(TIME),0) FROM information_schema.PROCESSLIST "
         "WHERE COMMAND <> 'Sleep' AND TIME >= %s", (slow_sec,)),
        ("SELECT COUNT(*), COALESCE(MAX(TIME),0) FROM performance_schema.processlist "
         "WHERE COMMAND <> 'Sleep' AND TIME >= %s", (slow_sec,)),
    ]
    last_err = ""
    for sql, params in attempts:
        try:
            cur.execute(sql, params)
            r = cur.fetchone()
            return int(r[0] or 0), int(r[1] or 0), ""
        except Exception as e:
            last_err = str(e)
    try:
        cur.execute("SHOW FULL PROCESSLIST")
        rows = cur.fetchall() or []
        cnt = 0
        mx = 0
        for row in rows:
            try:
                cmd = row[4]
                t = float(row[5] or 0)
            except (IndexError, TypeError, ValueError):
                continue
            if str(cmd).lower() == "sleep":
                continue
            if t >= slow_sec:
                cnt += 1
                mx = max(mx, int(t))
        return cnt, mx, ""
    except Exception as e:
        return 0, 0, (last_err or str(e))


def _mysql_replica_status(cur):
    """检测从库配置情况：返回 (是否有从库, 从库信息 dict)。"""
    for sql in ("SHOW REPLICA STATUS", "SHOW SLAVE STATUS"):
        try:
            cur.execute(sql)
            row = cur.fetchone()
            cols = [d[0] for d in (cur.description or [])]
            if row:
                return True, dict(zip(cols, row))
        except Exception:
            continue
    return False, {}


def _mysql_error_log_24h(cur):
    """最近 1 天错误日志条数（MySQL 8.0 performance_schema.error_log）。"""
    cur.execute(
        "SELECT COUNT(*) FROM performance_schema.error_log "
        "WHERE data > NOW() - INTERVAL 1 DAY")
    total = int((cur.fetchone() or [0])[0] or 0)
    cur.execute(
        "SELECT COUNT(*) FROM performance_schema.error_log "
        "WHERE data > NOW() - INTERVAL 1 DAY "
        "AND (data LIKE '%[Error]%' OR data LIKE '%[Fatal]%')")
    errs = int((cur.fetchone() or [0])[0] or 0)
    return total, errs


def _mysql_table_risks(cur):
    """表结构风险：无主键表数量、最大表、碎片率最高表。"""
    no_pk = 0
    try:
        cur.execute(
            "SELECT COUNT(*) FROM information_schema.tables t "
            "WHERE t.table_type='BASE TABLE' "
            "AND t.table_schema NOT IN ('mysql','information_schema','performance_schema','sys') "
            "AND NOT EXISTS (SELECT 1 FROM information_schema.table_constraints c "
            "WHERE c.table_schema=t.table_schema AND c.table_name=t.table_name "
            "AND c.constraint_type='PRIMARY KEY')")
        no_pk = int((cur.fetchone() or [0])[0] or 0)
    except Exception:
        pass
    biggest = ""
    try:
        cur.execute(
            "SELECT table_schema, table_name, ROUND((data_length+index_length)/1073741824, 2) "
            "FROM information_schema.tables WHERE table_type='BASE TABLE' "
            "AND table_schema NOT IN ('mysql','information_schema','performance_schema','sys') "
            "ORDER BY (data_length+index_length) DESC LIMIT 1")
        r = cur.fetchone()
        if r and r[1]:
            biggest = f"{r[0]}.{r[1]} {r[2]}GB"
    except Exception:
        pass
    frag = ""
    try:
        cur.execute(
            "SELECT table_schema, table_name, "
            "ROUND(data_free/((data_length+index_length+data_free)+1)*100, 2) "
            "FROM information_schema.tables WHERE table_type='BASE TABLE' "
            "AND (data_length+index_length+data_free) > 0 "
            "AND table_schema NOT IN ('mysql','information_schema','performance_schema','sys') "
            "ORDER BY data_free/((data_length+index_length+data_free)+1) DESC LIMIT 1")
        r = cur.fetchone()
        if r and r[1]:
            frag = f"{r[0]}.{r[1]} {min(float(r[2] or 0), 100.0)}%"
    except Exception:
        pass
    return no_pk, biggest, frag


def _mysql_account_risks(cur):
    """账号与权限：用户数、匿名用户、root 远程登录、空密码账号、审计插件。"""
    users = []
    try:
        cur.execute("SELECT user, host FROM mysql.user")
        users = [(r[0] or "", r[1] or "") for r in (cur.fetchall() or [])]
    except Exception:
        return None
    anon = [u for u in users if not u[0]]
    remote_root = [u for u in users if u[0] == "root" and "%" in u[1]]
    empty_pwd = []
    try:
        cur.execute("SELECT user, host, plugin, LENGTH(IFNULL(authentication_string,'')) "
                    "FROM mysql.user WHERE user NOT IN ('', 'mysql.infoschema', 'mysql.session', 'mysql.sys')")
        for r in (cur.fetchall() or []):
            if int(r[3] or 0) == 0:
                empty_pwd.append(f"{r[0]}@{r[1]}")
    except Exception:
        pass
    audit = "未启用"
    try:
        cur.execute("SHOW VARIABLES LIKE 'audit_log'")
        r = cur.fetchone()
        if r and str(r[1]).upper() == "ON":
            audit = "audit_log=ON"
    except Exception:
        pass
    return {"users": len(users), "anon": anon, "remote_root": remote_root,
            "empty_pwd": empty_pwd, "audit": audit}


def _mysql_auto_increment_risk(cur):
    """自增与 ID 溢出：自增列为 int 类型且当前值接近上限。"""
    risks = []
    try:
        cur.execute(
            "SELECT t.table_schema, t.table_name, t.auto_increment, c.column_type "
            "FROM information_schema.tables t "
            "JOIN information_schema.columns c ON c.table_schema=t.table_schema "
            "AND c.table_name=t.table_name AND c.extra LIKE '%auto_increment%' "
            "WHERE t.auto_increment IS NOT NULL "
            "AND t.table_schema NOT IN ('mysql','information_schema','performance_schema','sys') "
            "ORDER BY t.auto_increment DESC LIMIT 5")
        for r in (cur.fetchall() or []):
            ai = int(r[2] or 0)
            ctype = str(r[3] or "").lower()
            limit = 2147483647 if ctype.startswith("int") else 9223372036854775807
            if ai > limit * 0.85:
                risks.append(f"{r[0]}.{r[1]} 已用 {ai}/{limit}")
    except Exception:
        pass
    return risks


def _mysql_io_stats(cur):
    """数据库实例磁盘 IO 统计（performance_schema）。"""
    try:
        cur.execute(
            "SELECT ROUND(SUM(COUNT_READ)/1024/1024, 1), ROUND(SUM(COUNT_WRITE)/1024/1024, 1) "
            "FROM performance_schema.file_summary_by_instance "
            "WHERE FILE_NAME LIKE '%ibdata%' OR FILE_NAME LIKE '%ib_logfile%' "
            "OR FILE_NAME LIKE '%mysql%' OR FILE_NAME LIKE '%binlog%'")
        r = cur.fetchone()
        if r:
            return float(r[0] or 0), float(r[1] or 0)
    except Exception:
        pass
    return None, None


def _ssh_host_metrics(ssh_info):
    """SSH 到数据库主机采集 CPU/内存/磁盘/磁盘 IO。失败返回 None。"""
    if not ssh_info:
        return None
    host = ssh_info.get("host") or ""
    user = ssh_info.get("username") or "root"
    pwd = ssh_info.get("password") or ""
    try:
        port = int(ssh_info.get("port") or 22)
    except (TypeError, ValueError):
        port = 22
    try:
        import paramiko
    except ImportError:
        return None
    cmd = ("echo '=CPU='; top -bn1 2>/dev/null | grep -i 'Cpu(s)' | head -1; "
           "echo '=MEM='; free -m 2>/dev/null | sed -n '2p'; "
           "echo '=DISK='; df -h / 2>/dev/null | tail -1; "
           "echo '=IO='; (command -v iostat >/dev/null 2>&1 && iostat -dx 1 2 2>/dev/null | tail -3) "
           "|| cat /proc/diskstats 2>/dev/null | awk '$4 ~ /^(sd|vd|xvd)/ {print $3, $6, $10}' | head -3")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(hostname=host, port=port, username=user, password=pwd,
                    timeout=6, look_for_keys=False, allow_agent=False)
        _, out, _ = ssh.exec_command(cmd, timeout=15)
        text = out.read().decode("utf-8", "replace")
    except Exception:
        return None
    finally:
        try:
            ssh.close()
        except Exception:
            pass
    cpu = mem = disk = io = ""
    mode = ""
    for ln in text.splitlines():
        ln = ln.strip()
        if ln.startswith("=CPU="):
            mode = "cpu"
            continue
        if ln.startswith("=MEM="):
            mode = "mem"
            continue
        if ln.startswith("=DISK="):
            mode = "disk"
            continue
        if ln.startswith("=IO="):
            mode = "io"
            continue
        if not ln:
            continue
        if mode == "cpu" and "Cpu(s)" in ln:
            try:
                parts = [p.strip() for p in ln.split(",")]
                us = float(parts[0].split()[0].replace("%", ""))
                sy = float(parts[1].split()[0].replace("%", ""))
                cpu = f"{round(us + sy, 1)}%"
            except Exception:
                cpu = ""
        elif mode == "mem":
            parts = ln.split()
            try:
                total, used = float(parts[1]), float(parts[2])
                mem = f"{int(used)}MB/{int(total)}MB ({round(used * 100 / total, 1)}%)"
            except Exception:
                mem = ""
        elif mode == "disk":
            parts = ln.split()
            if len(parts) >= 5 and parts[-1].startswith("/"):
                disk = f"{parts[-2]} 已用 {parts[4]}"
        elif mode == "io" and not io:
            io = ln[:120]
    if not (cpu or mem or disk):
        return None
    return {"cpu": cpu, "memory": mem, "disk": disk, "io": io}


def check_mysql(entry):
    """MySQL 深度巡检：管理员凭据可用时尽可能自动化，结果异常一律标记为「警告」
    （只有实例整体不可用才算「异常」）。"""
    import pymysql
    host, port = entry.get("host"), int(entry.get("port") or 3306)
    user, pwd = entry.get("username"), entry.get("password")
    extra = entry.get("extra") or {}
    long_trx_sec = int(extra.get("long_trx_seconds") or 60)
    conn = pymysql.connect(host=host, port=port, user=user, password=pwd,
                           connect_timeout=5, read_timeout=15, write_timeout=5)
    items = []
    try:
        cur = conn.cursor()
        # ---- 锁等待 ----
        try:
            cur.execute("SHOW GLOBAL STATUS LIKE 'Innodb_row_lock_current_waits'")
            row = cur.fetchone()
            lock_waits = int(row[1] or 0) if row else 0
            items.append(_item("锁等待", STATUS_OK if lock_waits == 0 else STATUS_WARN,
                               f"当前 InnoDB 行锁等待数: {lock_waits}"))
        except Exception as e:
            items.append(_item("锁等待", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 死锁 ----
        try:
            cur.execute("SHOW GLOBAL STATUS LIKE 'Innodb_deadlocks'")
            row = cur.fetchone()
            deadlocks = int(row[1] or 0) if row else -1
            if deadlocks < 0:
                items.append(_item("死锁", STATUS_MANUAL, "当前 MySQL 版本无 Innodb_deadlocks 计数，请人工确认"))
            else:
                items.append(_item("死锁", STATUS_OK if deadlocks == 0 else STATUS_WARN,
                                   f"实例累计死锁次数: {deadlocks}"))
        except Exception as e:
            items.append(_item("死锁", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 长事务 ----
        try:
            cur.execute(
                "SELECT COUNT(*), IFNULL(MAX(TIMESTAMPDIFF(SECOND, trx_started, NOW())),0) "
                "FROM information_schema.INNODB_TRX "
                "WHERE TIMESTAMPDIFF(SECOND, trx_started, NOW()) >= %s", (long_trx_sec,))
            r = cur.fetchone()
            long_trx, max_sec = int(r[0] or 0), int(r[1] or 0)
            items.append(_item("长事务", STATUS_OK if long_trx == 0 else STATUS_WARN,
                               f"运行超过 {long_trx_sec}s 的事务: {long_trx} 个（最长 {max_sec}s）"))
        except Exception as e:
            items.append(_item("长事务", STATUS_MANUAL, f"读取失败（需 PROCESS 权限）: {e}"))
        # ---- 慢 SQL（按阈值秒数） ----
        slow_sec = _slow_query_seconds(entry)
        try:
            running_slow, max_slow, perm_err = _mysql_running_slow_queries(cur, slow_sec)
            slow_total = 0
            try:
                cur.execute("SHOW GLOBAL STATUS LIKE 'Slow_queries'")
                row = cur.fetchone()
                slow_total = int(row[1] or 0) if row else 0
            except Exception:
                pass
            if perm_err:
                items.append(_item("慢 SQL", STATUS_MANUAL,
                                   f"无权限查看执行中查询（需 PROCESS 权限）: {perm_err[:110]}；"
                                   f"实例累计慢查询数 {slow_total}"))
            elif running_slow:
                items.append(_item("慢 SQL", STATUS_WARN,
                                   f"超过 {slow_sec}s 的执行中查询 {running_slow} 条（最长 {max_slow}s）；"
                                   f"实例累计慢查询数 {slow_total}"))
            else:
                items.append(_item("慢 SQL", STATUS_OK,
                                   f"无超过 {slow_sec}s 的执行中查询；实例累计慢查询数 {slow_total}"))
        except Exception as e:
            items.append(_item("慢 SQL", STATUS_MANUAL, f"判定失败: {e}"))
        # ---- 连接数 / QPS ----
        def _status(name):
            cur.execute("SHOW GLOBAL STATUS LIKE %s", (name,))
            r = cur.fetchone()
            return int(r[1] or 0) if r else 0
        try:
            threads_conn = _status("Threads_connected")
            max_used = _status("Max_used_connections")
            items.append(_item("连接数", STATUS_OK, f"当前连接 {threads_conn}，历史峰值 {max_used}（阈值见 max_connections）"))
        except Exception as e:
            items.append(_item("连接数", STATUS_MANUAL, f"读取失败: {e}"))
        try:
            uptime = _status("Uptime")
            questions = _status("Questions")
            qps = round(questions / uptime, 2) if uptime else 0
            items.append(_item("QPS", STATUS_OK, f"Questions {questions}，平均 QPS {qps}"))
        except Exception as e:
            items.append(_item("QPS", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- Buffer Pool 命中率 ----
        try:
            bp_read = _status("Innodb_buffer_pool_read_requests")
            bp_reads = _status("Innodb_buffer_pool_reads")
            hit = round(100.0 * (bp_read - bp_reads) / bp_read, 2) if bp_read else 100.0
            items.append(_item("Buffer Pool 命中率", STATUS_OK if hit >= 95 else STATUS_WARN,
                               f"InnoDB 缓冲池命中率 {hit}%（阈值 95%）"))
        except Exception as e:
            items.append(_item("Buffer Pool 命中率", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 临时表与排序 ----
        try:
            tmp_disk = _status("Created_tmp_disk_tables")
            tmp_all = _status("Created_tmp_tables")
            ratio = round(100.0 * tmp_disk / tmp_all, 2) if tmp_all else 0
            items.append(_item("临时表与排序", STATUS_OK if ratio < 25 else STATUS_WARN,
                               f"磁盘临时表比例 {ratio}%（阈值 25%），Sort_merge_passes {_status('Sort_merge_passes')}"))
        except Exception as e:
            items.append(_item("临时表与排序", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 主从复制状态（先检测是否有从库） ----
        has_replica, rep = False, {}
        try:
            has_replica, rep = _mysql_replica_status(cur)
        except Exception as e:
            items.append(_item("主从复制状态", STATUS_MANUAL, f"检测从库失败: {e}"))
        if has_replica:
            io_run = rep.get("Replica_IO_Running") or rep.get("Slave_IO_Running") or "未知"
            sql_run = rep.get("Replica_SQL_Running") or rep.get("Slave_SQL_Running") or "未知"
            lag = rep.get("Seconds_Behind_Source")
            if lag is None:
                lag = rep.get("Seconds_Behind_Master")
            master = rep.get("Source_Host") or rep.get("Master_Host") or "?"
            mport = rep.get("Source_Port") or rep.get("Master_Port") or "?"
            ok = (io_run == "Yes" and sql_run == "Yes")
            items.append(_item("主从复制状态", STATUS_OK if ok else STATUS_WARN,
                               f"已配置从库 {master}:{mport}，IO={io_run}, SQL={sql_run}, 延迟 {lag}s"))
        else:
            items.append(_item("主从复制状态", STATUS_OK, "未配置从库（单实例），无需检查复制"))
        # ---- 主从参数与版本一致（依赖从库判断） ----
        try:
            params = []
            for name in ("version", "innodb_buffer_pool_size", "sql_mode",
                         "character_set_server", "gtid_mode", "server_id", "binlog_format"):
                try:
                    cur.execute("SHOW VARIABLES LIKE %s", (name,))
                    r = cur.fetchone()
                    if r:
                        params.append(f"{r[0]}={r[1]}")
                except Exception:
                    continue
            if not has_replica:
                items.append(_item("主从参数与版本一致", STATUS_OK,
                                   "未配置从库，无需比对；主库关键参数: " + "，".join(params[:5])))
            else:
                rep_user = extra.get("replica_username") or ""
                rep_pwd = extra.get("replica_password") or ""
                rep_host = rep.get("Source_Host") or rep.get("Master_Host") or ""
                try:
                    rep_port = int(rep.get("Source_Port") or rep.get("Master_Port") or 0)
                except (TypeError, ValueError):
                    rep_port = 0
                if rep_user and rep_pwd and rep_host and rep_port:
                    try:
                        rconn = pymysql.connect(host=rep_host, port=rep_port, user=rep_user,
                                                 password=rep_pwd, connect_timeout=5, read_timeout=10)
                        rcur = rconn.cursor()
                        rparams = []
                        for name in ("version", "innodb_buffer_pool_size", "sql_mode",
                                     "character_set_server", "gtid_mode"):
                            rcur.execute("SHOW VARIABLES LIKE %s", (name,))
                            rr = rcur.fetchone()
                            if rr:
                                rparams.append(f"{rr[0]}={rr[1]}")
                        rconn.close()
                        m = dict(p.split("=", 1) for p in params if "=" in p)
                        s = dict(p.split("=", 1) for p in rparams if "=" in p)
                        diff = [k for k in s if k in m and m[k] != s[k]]
                        items.append(_item("主从参数与版本一致",
                                           STATUS_OK if not diff else STATUS_WARN,
                                           "主从参数一致" if not diff
                                           else "主从参数不一致: " + ", ".join(diff)))
                    except Exception as e:
                        items.append(_item("主从参数与版本一致", STATUS_MANUAL,
                                           f"无法连接从库比对参数（{rep_host}:{rep_port}）: {str(e)[:100]}"))
                else:
                    items.append(_item("主从参数与版本一致", STATUS_MANUAL,
                                       "已配置从库，但未提供从库账号密码，无法自动比对参数"))
        except Exception as e:
            items.append(_item("主从参数与版本一致", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 错误日志异常（最近 1 天） ----
        try:
            total_logs, err_logs = _mysql_error_log_24h(cur)
            items.append(_item("错误日志异常", STATUS_OK if err_logs == 0 else STATUS_WARN,
                               f"最近 1 天错误日志 {err_logs} 条（共 {total_logs} 条日志）"))
        except Exception as e:
            items.append(_item("错误日志异常", STATUS_MANUAL,
                               f"无法读取错误日志（需 MySQL 8.0 performance_schema.error_log）: {str(e)[:100]}"))
        # ---- 表结构风险 ----
        try:
            no_pk, biggest, frag = _mysql_table_risks(cur)
            detail = f"无主键表 {no_pk} 个"
            if biggest:
                detail += f"；最大表 {biggest}"
            if frag:
                detail += f"；碎片率最高 {frag}"
            items.append(_item("表结构风险", STATUS_OK if no_pk == 0 else STATUS_WARN, detail))
        except Exception as e:
            items.append(_item("表结构风险", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 账号与权限 ----
        try:
            acc = _mysql_account_risks(cur)
            if not acc:
                items.append(_item("账号与权限", STATUS_MANUAL, "无权限读取 mysql.user（需 SELECT 权限）"))
            else:
                risks = []
                if acc["anon"]:
                    risks.append("匿名用户 " + ",".join(acc["anon"][:3]))
                if acc["remote_root"]:
                    risks.append("root 允许远程登录 " + ",".join(f"{u}@{h}" for u, h in acc["remote_root"][:3]))
                if acc["empty_pwd"]:
                    risks.append("空密码账号 " + ",".join(acc["empty_pwd"][:3]))
                if acc["audit"] == "未启用":
                    risks.append("未启用审计插件")
                items.append(_item("账号与权限", STATUS_OK if not risks else STATUS_WARN,
                                   f"账号数 {acc['users']}" + ("；" + "；".join(risks) if risks else "；未发现账号风险")))
        except Exception as e:
            items.append(_item("账号与权限", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 自增与 ID 溢出 ----
        try:
            risks = _mysql_auto_increment_risk(cur)
            items.append(_item("自增与 ID 溢出", STATUS_OK if not risks else STATUS_WARN,
                               "未发现接近上限的自增列" if not risks else "；".join(risks)))
        except Exception as e:
            items.append(_item("自增与 ID 溢出", STATUS_MANUAL, f"读取失败: {e}"))
        # ---- 主机系统资源（CPU/内存/磁盘/磁盘 IO） ----
        try:
            metrics = _ssh_host_metrics(entry.get("ssh"))
            if metrics:
                parts = [f"CPU {metrics.get('cpu') or '-'}", f"内存 {metrics.get('memory') or '-'}",
                         f"磁盘 {metrics.get('disk') or '-'}"]
                if metrics.get("io"):
                    parts.append(f"IO {metrics['io']}")
                items.append(_item("主机系统资源", STATUS_OK, "；".join(parts)))
            else:
                rd, wr = _mysql_io_stats(cur)
                io_txt = f"实例读 {rd}MB/写 {wr}MB" if rd is not None else ""
                items.append(_item("主机系统资源", STATUS_MANUAL,
                                   "未配置该数据库主机的 SSH 凭据，无法采集 CPU/内存/磁盘"
                                   + ("；" + io_txt if io_txt else "") + "，请人工确认"))
        except Exception as e:
            items.append(_item("主机系统资源", STATUS_MANUAL, f"采集失败: {e}"))
        # ---- binlog ----
        try:
            cur.execute("SHOW VARIABLES LIKE 'log_bin'")
            r = cur.fetchone()
            items.append(_item("binlog", STATUS_OK if (r and str(r[1]).upper() == "ON") else STATUS_MANUAL,
                               f"log_bin={r[1] if r else '未知'}"))
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return {"ok": True, "error": "", "items": items}


def check_postgresql(entry):
    import psycopg2
    host, port = entry.get("host"), int(entry.get("port") or 5432)
    user, pwd = entry.get("username"), entry.get("password")
    extra = entry.get("extra") or {}
    long_trx_sec = int(extra.get("long_trx_seconds") or 60)
    dbname = (extra.get("database") or "postgres").strip() or "postgres"
    conn = psycopg2.connect(host=host, port=port, user=user, password=pwd,
                            dbname=dbname, connect_timeout=5)
    # 只读巡检：每条语句独立事务，避免单条查询失败导致后续查询全部 aborted
    try:
        conn.autocommit = True
    except Exception:
        pass
    items = []
    try:
        cur = conn.cursor()
        try:
            cur.execute("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'")
            lock_waits = int(cur.fetchone()[0] or 0)
            items.append(_item("锁等待", STATUS_OK if lock_waits == 0 else STATUS_WARN,
                               f"当前锁等待会话数: {lock_waits}"))
        except Exception as e:
            items.append(_item("锁等待", STATUS_MANUAL, f"读取失败: {e}"))
        try:
            cur.execute("SELECT COALESCE(sum(deadlocks),0) FROM pg_stat_database")
            deadlocks = int(cur.fetchone()[0] or 0)
            items.append(_item("死锁", STATUS_OK if deadlocks == 0 else STATUS_WARN,
                               f"库累计死锁次数: {deadlocks}"))
        except Exception as e:
            items.append(_item("死锁", STATUS_MANUAL, f"读取失败: {e}"))
        try:
            cur.execute(
                "SELECT count(*), COALESCE(max(extract(epoch from (now() - xact_start)))::int, 0) "
                "FROM pg_stat_activity WHERE xact_start IS NOT NULL "
                "AND extract(epoch from (now() - xact_start)) >= %s", (long_trx_sec,))
            r = cur.fetchone()
            long_trx, max_sec = int(r[0] or 0), int(r[1] or 0)
            items.append(_item("长事务", STATUS_OK if long_trx == 0 else STATUS_WARN,
                               f"运行超过 {long_trx_sec}s 的事务: {long_trx} 个（最长 {max_sec}s）"))
        except Exception as e:
            items.append(_item("长事务", STATUS_MANUAL, f"读取失败: {e}"))
        # 连接数
        try:
            cur.execute("SELECT count(*) FROM pg_stat_activity")
            conns = int(cur.fetchone()[0] or 0)
            cur.execute("SHOW max_connections")
            maxc = int((cur.fetchone() or [0])[0] or 0)
            items.append(_item("连接数", STATUS_OK if (not maxc or conns < maxc * 0.8) else STATUS_WARN,
                               f"当前连接 {conns} / max_connections {maxc}（阈值 80%）"))
        except Exception:
            pass
        # 缓存命中率
        try:
            cur.execute("SELECT COALESCE(sum(blks_hit),0), COALESCE(sum(blks_read),0) FROM pg_stat_database")
            hit, rd = cur.fetchone()
            hit, rd = int(hit or 0), int(rd or 0)
            rate = round(100.0 * hit / (hit + rd), 2) if (hit + rd) else 100.0
            items.append(_item("缓存命中率", STATUS_OK if rate >= 95 else STATUS_WARN,
                               f"共享缓存命中率 {rate}%（阈值 95%）"))
        except Exception:
            pass
        # 主从复制
        try:
            cur.execute("SELECT count(*), COALESCE(max(extract(epoch from replay_lag))::int,0) "
                        "FROM pg_stat_replication")
            rep, rlag = cur.fetchone()
            items.append(_item("主从复制状态", STATUS_OK if int(rep or 0) > 0 else STATUS_OK,
                               (f"备库数 {int(rep or 0)}，最大回放延迟 {int(rlag or 0)}s" if int(rep or 0) > 0
                                else "未配置备库（单实例），无需检查复制")))
        except Exception:
            pass
        # XID 回卷余量
        try:
            cur.execute("SELECT COALESCE(max(age(datfrozenxid)),0) FROM pg_class")
            xid_age = int(cur.fetchone()[0] or 0)
            items.append(_item("事务 ID 回卷", STATUS_OK if xid_age < 100000000 else STATUS_WARN,
                               f"最老事务年龄 {xid_age}（阈值 1 亿）"))
        except Exception:
            pass
        # WAL 归档
        try:
            cur.execute("SELECT failed_count, COALESCE(last_failed_wal,'') FROM pg_stat_archiver")
            failed, last_failed = cur.fetchone()
            items.append(_item("WAL 归档", STATUS_OK if int(failed or 0) == 0 else STATUS_WARN,
                               f"归档失败次数 {int(failed or 0)}，最近失败 {last_failed or '无'}"))
        except Exception:
            pass
        # 慢 SQL：按配置的秒数阈值判定（pg_stat_activity 中正在执行且超过阈值的查询）
        slow_sec = _slow_query_seconds(entry)
        try:
            cur.execute(
                "SELECT COUNT(*), COALESCE(MAX(EXTRACT(EPOCH FROM (now() - query_start))),0) "
                "FROM pg_stat_activity WHERE state = 'active' AND query_start IS NOT NULL "
                "AND pid <> pg_backend_pid() AND EXTRACT(EPOCH FROM (now() - query_start)) >= %s",
                (slow_sec,))
            r2 = cur.fetchone()
            running_slow = int(r2[0] or 0)
            max_slow_sec = int(r2[1] or 0)
            if running_slow:
                items.append(_item("慢 SQL", STATUS_WARN,
                                   f"超过 {slow_sec}s 的执行中查询 {running_slow} 条（最长 {max_slow_sec}s）"))
            else:
                items.append(_item("慢 SQL", STATUS_OK,
                                   f"无超过 {slow_sec}s 的执行中查询（慢 SQL 明细需 pg_stat_statements 扩展）"))
        except Exception as e:
            items.append(_item("慢 SQL", STATUS_MANUAL, f"判定失败: {e}"))
        # ---- 索引健康 ----
        try:
            cur.execute(
                "SELECT count(*) FROM pg_index i JOIN pg_class c ON c.oid=i.indexrelid "
                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE NOT i.indisvalid AND n.nspname NOT IN ('pg_catalog','information_schema')")
            invalid = int((cur.fetchone() or [0])[0] or 0)
            cur.execute(
                "SELECT count(*) FROM pg_stat_user_indexes s JOIN pg_index i ON i.indexrelid=s.indexrelid "
                "WHERE NOT i.indisunique AND s.idx_scan = 0 AND pg_relation_size(s.indexrelid) > 8*1024*1024")
            unused = int((cur.fetchone() or [0])[0] or 0)
            items.append(_item("索引健康", STATUS_OK if invalid == 0 else STATUS_WARN,
                               f"无效索引 {invalid} 个，长期未使用且大于 8MB 的普通索引 {unused} 个"))
        except Exception as e:
            items.append(_item("索引健康", STATUS_MANUAL, f"读取索引统计失败: {e}"))
        # ---- 磁盘与对象大小 ----
        try:
            cur.execute(
                "SELECT pg_database_size(current_database())/1024/1024/1024, "
                "(SELECT COALESCE(sum(pg_total_relation_size(c.oid)),0)/1024/1024/1024 "
                " FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                " WHERE c.relkind='r' AND n.nspname NOT IN ('pg_catalog','information_schema'))")
            r = cur.fetchone()
            db_gb = round(float(r[0] or 0), 2)
            obj_gb = round(float(r[1] or 0), 2)
            cur.execute(
                "SELECT nspname||'.'||relname, pg_size_pretty(pg_total_relation_size(c.oid)) "
                " FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                " WHERE c.relkind='r' AND n.nspname NOT IN ('pg_catalog','information_schema') "
                " ORDER BY pg_total_relation_size(c.oid) DESC LIMIT 3")
            tops = [f"{a}({b})" for a, b in (cur.fetchall() or [])]
            items.append(_item("磁盘与对象大小", STATUS_OK,
                               f"库大小 {db_gb}GB，业务表合计 {obj_gb}GB；最大表: " + (", ".join(tops) if tops else "-")))
        except Exception as e:
            items.append(_item("磁盘与对象大小", STATUS_MANUAL, f"读取对象大小失败: {e}"))
        # ---- 日志异常（统计视图口径） ----
        try:
            cur.execute(
                "SELECT COALESCE(sum(xact_commit),0), COALESCE(sum(xact_rollback),0), "
                "COALESCE(sum(deadlocks),0), COALESCE(sum(temp_files),0), COALESCE(sum(conflicts),0) "
                "FROM pg_stat_database WHERE datname = current_database()")
            r = cur.fetchone()
            commit, rollback, deadlock, tempf, conflict = [int(x or 0) for x in r]
            total = commit + rollback
            rollback_pct = round(100.0 * rollback / total, 2) if total else 0
            items.append(_item("日志异常", STATUS_OK if (deadlock == 0 and rollback_pct < 5) else STATUS_WARN,
                               f"提交 {commit}，回滚 {rollback}（{rollback_pct}%），死锁 {deadlock}，"
                               f"临时文件 {tempf}，冲突 {conflict}"))
        except Exception as e:
            items.append(_item("日志异常", STATUS_MANUAL, f"读取统计视图失败: {e}"))
        # ---- 账号与访问控制 ----
        try:
            cur.execute("SELECT rolname, rolsuper FROM pg_roles "
                        "WHERE rolname NOT LIKE 'pg\\_%' AND rolname <> 'postgres'")
            roles = cur.fetchall() or []
            supers = [r[0] for r in roles if r[1]]
            items.append(_item("账号与访问控制", STATUS_OK if not supers else STATUS_WARN,
                               f"业务角色 {len(roles)} 个，超级用户 {len(supers)} 个"
                               + (("：" + ", ".join(supers[:3])) if supers else "")))
        except Exception as e:
            items.append(_item("账号与访问控制", STATUS_MANUAL, f"读取角色失败: {e}"))
        # ---- 序列与主键风险 ----
        try:
            cur.execute(
                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE c.relkind='r' AND n.nspname NOT IN ('pg_catalog','information_schema') "
                "AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid=c.oid AND k.contype='p')")
            no_pk = int((cur.fetchone() or [0])[0] or 0)
            near = []
            try:
                cur.execute("SELECT sequencename, last_value, max_value FROM pg_sequences "
                            "WHERE last_value IS NOT NULL AND max_value IS NOT NULL")
                for name, lv, mv in (cur.fetchall() or []):
                    try:
                        lv_i, mv_i = int(lv), int(mv)
                        if mv_i > 0 and lv_i / mv_i > 0.85:
                            near.append(f"{name}({lv_i}/{mv_i})")
                    except (TypeError, ValueError):
                        continue
            except Exception:
                pass
            items.append(_item("序列与主键风险", STATUS_OK if (no_pk == 0 and not near) else STATUS_WARN,
                               f"无主键表 {no_pk} 个" + ("；接近上限的序列: " + ", ".join(near[:3]) if near else "")))
        except Exception as e:
            items.append(_item("序列与主键风险", STATUS_MANUAL, f"读取主键/序列失败: {e}"))
        # ---- 无效对象与扩展 ----
        try:
            cur.execute("SELECT count(*) FROM pg_extension")
            ext_cnt = int((cur.fetchone() or [0])[0] or 0)
            cur.execute("SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE c.relkind='v' AND n.nspname NOT IN ('pg_catalog','information_schema')")
            views = int((cur.fetchone() or [0])[0] or 0)
            items.append(_item("无效对象与扩展", STATUS_OK,
                               f"已安装扩展 {ext_cnt} 个，业务视图 {views} 个"))
        except Exception as e:
            items.append(_item("无效对象与扩展", STATUS_MANUAL, f"读取扩展失败: {e}"))
        # ---- 主备参数一致性 ----
        try:
            cur.execute("SELECT count(*) FROM pg_stat_replication")
            reps = int((cur.fetchone() or [0])[0] or 0)
            if reps:
                cur.execute("SELECT application_name, sync_state, replay_lag FROM pg_stat_replication")
                det = [f"{an}(sync={ss}, replay_lag={rl})" for an, ss, rl in (cur.fetchall() or [])]
                items.append(_item("主备参数一致性", STATUS_OK, f"备库 {reps} 个: " + "; ".join(det)[:180]))
            else:
                items.append(_item("主备参数一致性", STATUS_OK, "未配置备库（单实例），无需比对"))
        except Exception as e:
            items.append(_item("主备参数一致性", STATUS_MANUAL, f"读取复制状态失败: {e}"))
        # ---- 主机系统资源（SSH 到数据库主机采集） ----
        try:
            metrics = _ssh_host_metrics(entry.get("ssh"))
            if metrics:
                parts = [f"CPU {metrics.get('cpu') or '-'}", f"内存 {metrics.get('memory') or '-'}",
                         f"磁盘 {metrics.get('disk') or '-'}"]
                if metrics.get("io"):
                    parts.append(f"IO {metrics['io']}")
                items.append(_item("主机系统资源", STATUS_OK, "；".join(parts)))
            else:
                items.append(_item("主机系统资源", STATUS_MANUAL,
                                   "未配置该数据库主机的 SSH 凭据，无法采集 CPU/内存/磁盘，请人工确认"))
        except Exception as e:
            items.append(_item("主机系统资源", STATUS_MANUAL, f"采集失败: {e}"))
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return {"ok": True, "error": "", "items": items}


# ---------- Redis：主从复制 + 性能 ----------
def check_redis(entry):
    host, port = entry.get("host"), int(entry.get("port") or 6379)
    pwd = entry.get("password")
    items = []
    repl_raw = _resp_command(host, port, "INFO", "replication", password=pwd)
    repl = _parse_info(repl_raw)
    role = (repl.get("role") or "").lower()
    if role == "master":
        n_slaves = int(repl.get("connected_slaves") or 0)
        slave_states = []
        for i in range(n_slaves):
            s = repl.get(f"slave{i}") or ""
            parts = [p.strip() for p in s.split(",")]
            ip = parts[0] if parts else ""
            state = next((p.split("=")[1] for p in parts if p.startswith("state=")), "")
            lag = next((p.split("=")[1] for p in parts if p.startswith("lag=")), "?")
            slave_states.append(f"{ip} {state}(lag={lag})")
        bad = any("online" not in st for st in slave_states)
        items.append(_item("主从复制状态",
                           STATUS_WARN if bad else STATUS_OK,
                           f"master，已连接从库 {n_slaves} 个: " + ("; ".join(slave_states) or "无")))
        expected = int((entry.get("extra") or {}).get("expected_slaves") or 0)
        if expected and n_slaves < expected:
            items.append(_item("从库数量", STATUS_WARN,
                               f"期望从库 {expected} 个，实际 {n_slaves} 个"))
    elif role == "slave":
        link = (repl.get("master_link_status") or "").lower()
        items.append(_item("主从复制状态", STATUS_OK if link == "up" else STATUS_WARN,
                           f"slave，master: {repl.get('master_host')}:{repl.get('master_port')}，连接: {link or '未知'}"))
    else:
        items.append(_item("实例状态", STATUS_MANUAL, "无法识别主从角色（可能为 Cluster/Sentinel 节点），请人工确认"))
    # Sentinel
    sent_addr = (entry.get("extra") or {}).get("sentinel_addr") or ""
    if sent_addr.strip():
        try:
            sip, _, sport = sent_addr.strip().partition(":")
            masters_raw = _resp_command(sip, int(sport or 26379), "SENTINEL", "masters")
            items.append(_item("Sentinel", STATUS_OK, f"Sentinel 可用，监控 master 数: {masters_raw.count(chr(10)) or '-'}"))
        except Exception as e:
            items.append(_item("Sentinel", STATUS_WARN, f"Sentinel {sent_addr} 检查失败: {e}"))
    else:
        items.append(_item("Sentinel/Cluster", STATUS_MANUAL, "未配置 Sentinel 地址，如使用请人工确认节点状态"))
    # 性能
    stats = _parse_info(_resp_command(host, port, "INFO", "stats", password=pwd))
    evicted = int(stats.get("evicted_keys") or 0)
    items.append(_item("key 淘汰/驱逐", STATUS_OK if evicted == 0 else STATUS_WARN,
                       f"累计 evicted_keys: {evicted}"))
    # 内存使用率与碎片率
    try:
        mem = _parse_info(_resp_command(host, port, "INFO", "memory", password=pwd))
        used = float(mem.get("used_memory") or 0)
        maxmem = float(mem.get("maxmemory") or 0)
        ratio = mem.get("mem_fragmentation_ratio") or "0"
        if maxmem:
            items.append(_item("内存使用率", STATUS_OK if used < maxmem * 0.8 else STATUS_WARN,
                               f"used {int(used / 1048576)}MB / max {int(maxmem / 1048576)}MB"
                               f"（{round(used * 100 / maxmem, 1)}%，阈值 80%）"))
        else:
            items.append(_item("内存使用率", STATUS_MANUAL,
                               f"used {int(used / 1048576)}MB，未设置 maxmemory，碎片率 {ratio}"))
        items.append(_item("内存碎片率", STATUS_OK if float(ratio or 0) >= 1 else STATUS_WARN,
                           f"mem_fragmentation_ratio {ratio}（<1 表示已用 swap）"))
    except Exception:
        pass
    # 命中率
    try:
        hits = int(stats.get("keyspace_hits") or 0)
        misses = int(stats.get("keyspace_misses") or 0)
        if (hits + misses) > 0:
            rate = round(100.0 * hits / (hits + misses), 2)
            items.append(_item("缓存命中率", STATUS_OK if rate >= 90 else STATUS_WARN,
                               f"命中率 {rate}%（阈值 90%）"))
    except Exception:
        pass
    # 连接与拒绝
    try:
        cli_info = _parse_info(_resp_command(host, port, "INFO", "clients", password=pwd))
        conn = int(cli_info.get("connected_clients") or 0)
        blocked = int(cli_info.get("blocked_clients") or 0)
        rejected = int(stats.get("rejected_connections") or 0)
        items.append(_item("连接数与拒绝", STATUS_OK if rejected == 0 else STATUS_WARN,
                           f"已连接 {conn}，阻塞 {blocked}，累计拒绝 {rejected}"))
    except Exception:
        pass
    # 持久化状态
    try:
        per = _parse_info(_resp_command(host, port, "INFO", "persistence", password=pwd))
        rdb = per.get("rdb_last_bgsave_status") or "未知"
        aof = per.get("aof_enabled") or "0"
        fork_us = int(per.get("latest_fork_usec") or 0)
        items.append(_item("持久化状态", STATUS_OK if rdb == "ok" else STATUS_WARN,
                           f"RDB 最近 bgsave: {rdb}，AOF 启用: {aof}，最近 fork 耗时 {fork_us / 1000:.1f}ms（阈值 100ms）"))
    except Exception:
        pass
    # 集群槽位
    try:
        raw = _resp_command(host, port, "CLUSTER", "INFO", password=pwd)
        info = _parse_info(raw)
        state = (info.get("cluster_state") or "").strip()
        assigned = info.get("cluster_slots_assigned") or "0"
        if state:
            items.append(_item("集群槽位与状态", STATUS_OK if state == "ok" else STATUS_WARN,
                               f"cluster_state={state}，已分配槽位 {assigned}/16384"))
    except Exception:
        pass
    # 慢 SQL（按阈值秒数判定 SLOWLOG 中的慢命令）
    try:
        slow_sec = _slow_query_seconds(entry)
        raw_slow = _resp_command(host, port, "SLOWLOG", "GET", "20", password=pwd)
        over = []
        max_us = 0
        for line in (raw_slow or "").splitlines():
            parts = [p.strip().strip('"') for p in line.split(",")]
            if len(parts) < 4:
                continue
            try:
                dur_us = float(parts[2])
            except (TypeError, ValueError):
                continue
            max_us = max(max_us, dur_us)
            if dur_us >= slow_sec * 1000000:
                over.append((parts[0], parts[3][:80], round(dur_us / 1000000.0, 3)))
        if over:
            detail = "；".join(f"{c} 耗时 {d}s" for _, c, d in over[:3])
            items.append(_item("慢 SQL", STATUS_BAD,
                               f"超过 {slow_sec}s 的慢命令 {len(over)} 条（最长 {round(max_us / 1000000.0, 3)}s）：{detail}"))
        else:
            items.append(_item("慢 SQL", STATUS_OK,
                               f"无超过 {slow_sec}s 的慢命令（SLOWLOG 最近 20 条，最长 {round(max_us / 1000000.0, 3)}s）"))
    except Exception:
        pass
    try:
        slow_raw = _resp_command(host, port, "SLOWLOG", "LEN", password=pwd)
        slow_len = int(slow_raw.splitlines()[-1].strip() or 0) if slow_raw.strip() else 0
        items.append(_item("慢查询", STATUS_OK if slow_len < 100 else STATUS_BAD,
                           f"慢查询日志条数: {slow_len}"))
    except Exception as e:
        items.append(_item("慢查询", STATUS_MANUAL, f"SLOWLOG LEN 读取失败: {e}"))
    items.append(_item("大 key", STATUS_MANUAL, "需 redis-cli --bigkeys 扫描（有阻塞风险），请人工在低峰期执行"))
    return {"ok": True, "error": "", "items": items}


# ---------- Elasticsearch：集群健康 + 分片索引 ----------
def check_elasticsearch(entry):
    host, port = entry.get("host"), int(entry.get("port") or 9200)
    scheme = (entry.get("extra") or {}).get("scheme") or "http"
    base = f"{scheme}://{host}:{port}"
    headers = {}
    if entry.get("username"):
        token = base64.b64encode(f"{entry.get('username')}:{entry.get('password') or ''}".encode()).decode()
        headers["Authorization"] = "Basic " + token
    code, body = _http_json(f"{base}/_cluster/health?level=indices", timeout=6, headers=headers)
    data = json.loads(body)
    health = (data.get("status") or "unknown").lower()
    n_nodes = data.get("number_of_nodes")
    n_data = data.get("number_of_data_nodes")
    items = [
        _item("集群健康状态", STATUS_OK if health == "green" else STATUS_BAD,
              f"集群健康: {health}（节点 {n_nodes}，数据节点 {n_data}）"),
        _item("节点加入", STATUS_OK if (n_nodes or 0) > 0 else STATUS_BAD,
              f"当前节点数: {n_nodes}"),
    ]
    indices = data.get("indices") or {}
    red_idx = [k for k, v in indices.items() if (v or {}).get("status") == "red"]
    yellow_idx = [k for k, v in indices.items() if (v or {}).get("status") == "yellow"]
    items.append(_item("索引状态", STATUS_OK if not red_idx else STATUS_BAD,
                       f"red 索引 {len(red_idx)} 个" + (f": {', '.join(red_idx[:5])}" if red_idx else "") +
                       f"；yellow 索引 {len(yellow_idx)} 个"))
    unassigned = int(data.get("unassigned_shards") or 0)
    items.append(_item("分片", STATUS_OK if unassigned == 0 else STATUS_BAD,
                       f"unassigned shards: {unassigned}；索引总数: {len(indices)}"))
    # 节点堆内存 / 磁盘 / 线程池拒绝
    try:
        code, body = _http_json(f"{base}/_nodes/stats/jvm,fs,thread_pool", timeout=8, headers=headers)
        ns = json.loads(body).get("nodes") or {}
        heap_max = 0
        heap_pct = 0.0
        disk_max = 0
        disk_pct = 0.0
        rejected = 0
        for nd in ns.values():
            jvm = nd.get("jvm") or {}
            mem = ((jvm.get("mem") or {}).get("heap_used_in_bytes") or 0)
            maxb = ((jvm.get("mem") or {}).get("heap_max_in_bytes") or 0)
            heap_max += maxb
            heap_pct += mem
            fs = nd.get("fs") or {}
            for d in (fs.get("data") or []):
                disk_max += d.get("total_in_bytes") or 0
                disk_pct += d.get("used_in_bytes") or 0
            tp = nd.get("thread_pool") or {}
            for key in ("write", "search"):
                t = tp.get(key) or {}
                rejected += int(t.get("rejected") or 0)
        if heap_max:
            hp = round(heap_pct * 100.0 / heap_max, 2)
            items.append(_item("堆内存使用率", STATUS_OK if hp < 75 else STATUS_BAD,
                               f"集群堆内存使用率 {hp}%（阈值 75%）"))
        if disk_max:
            dp = round(disk_pct * 100.0 / disk_max, 2)
            items.append(_item("磁盘使用率", STATUS_OK if dp < 75 else STATUS_BAD,
                               f"数据盘使用率 {dp}%（阈值 75%）"))
        items.append(_item("线程池拒绝", STATUS_OK if rejected == 0 else STATUS_BAD,
                           f"write/search 累计拒绝 {rejected}（应为 0）"))
    except Exception as e:
        items.append(_item("节点资源指标", STATUS_MANUAL, f"读取节点指标失败: {e}"))
    # ---- 主节点稳定性 ----
    try:
        code, body = _http_json(f"{base}/_nodes/_all?filter_path=nodes.*.name,nodes.*.roles", timeout=8, headers=headers)
        nodes = json.loads(body).get("nodes") or {}
        master_cnt = 0
        master_names = []
        for nd in nodes.values():
            roles = nd.get("roles") or []
            if "master" in roles:
                master_cnt += 1
                master_names.append(nd.get("name") or "")
        items.append(_item("主节点稳定性", STATUS_OK if master_cnt in (0, 1) else STATUS_WARN,
                           f"集群 master 角色节点数 {master_cnt}"
                           + ("（" + ", ".join(master_names[:3]) + "）" if master_names else "")))
    except Exception as e:
        items.append(_item("主节点稳定性", STATUS_MANUAL, f"读取节点角色失败: {e}"))
    # ---- GC 频次与停顿 ----
    try:
        code, body = _http_json(f"{base}/_nodes/stats/jvm?filter_path=nodes.*.jvm.gc", timeout=8, headers=headers)
        ns = json.loads(body).get("nodes") or {}
        gc_total = 0
        gc_ms = 0
        for nd in ns.values():
            gcs = ((nd.get("jvm") or {}).get("gc") or {}).get("collectors") or {}
            for c in gcs.values():
                gc_total += int(c.get("collection_count") or 0)
                gc_ms += int(c.get("collection_time_in_millis") or 0)
        avg_ms = round(gc_ms / gc_total, 1) if gc_total else 0
        items.append(_item("GC 频次与停顿", STATUS_OK if avg_ms < 200 else STATUS_WARN,
                           f"累计 GC {gc_total} 次，累计停顿 {gc_ms}ms，平均单次 {avg_ms}ms（阈值 200ms）"))
    except Exception as e:
        items.append(_item("GC 频次与停顿", STATUS_MANUAL, f"读取 GC 统计失败: {e}"))
    # ---- 分片数量与单分片大小 / 索引数量与存储增长 ----
    try:
        code, body = _http_json(f"{base}/_cat/shards?format=json&bytes=b", timeout=10, headers=headers)
        shards = json.loads(body) or []
        sizes = []
        for sh in shards:
            try:
                sizes.append(int(sh.get("store") or 0))
            except (TypeError, ValueError):
                pass
        max_shard = max(sizes) / 1048576.0 if sizes else 0
        count_shards = len(shards)
        items.append(_item("分片数量与单分片大小", STATUS_OK if (count_shards < 2000 and max_shard < 50) else STATUS_WARN,
                           f"分片总数 {count_shards}（阈值 2000），单分片最大 {max_shard:.1f}MB（阈值 50MB）"))
    except Exception as e:
        items.append(_item("分片数量与单分片大小", STATUS_MANUAL, f"读取分片失败: {e}"))
    try:
        code, body = _http_json(f"{base}/_cat/indices?format=json&bytes=b", timeout=10, headers=headers)
        idx_list = json.loads(body) or []
        total_store = 0
        big = []
        for ix in idx_list:
            try:
                sz = int(ix.get("store.size") or 0)
            except (TypeError, ValueError):
                continue
            total_store += sz
            if sz > 30 * 1048576 * 1024:
                big.append(f"{ix.get('index')}({sz / 1073741824:.1f}GB)")
        items.append(_item("索引数量与存储增长", STATUS_OK if not big else STATUS_WARN,
                           f"索引 {len(idx_list)} 个，总存储 {total_store / 1073741824:.2f}GB"
                           + ("；超 30GB 的索引: " + ", ".join(big[:3]) if big else "")))
    except Exception as e:
        items.append(_item("索引数量与存储增长", STATUS_MANUAL, f"读取索引失败: {e}"))
    # ---- 写入/查询队列 ----
    try:
        code, body = _http_json(f"{base}/_nodes/stats/thread_pool?filter_path=nodes.*.thread_pool.*.queue,nodes.*.thread_pool.*.rejected", timeout=8, headers=headers)
        ns = json.loads(body).get("nodes") or {}
        queue_max = 0
        queue_desc = ""
        rej_total = 0
        for nd in ns.values():
            for tname, t in ((nd.get("thread_pool") or {}).items()):
                q = int(t.get("queue") or 0)
                rej_total += int(t.get("rejected") or 0)
                if q > queue_max:
                    queue_max = q
                    queue_desc = tname
        items.append(_item("写入/查询队列", STATUS_OK if queue_max < 1000 else STATUS_WARN,
                           f"最大队列 {queue_max}（{queue_desc or '-'}，阈值 1000），累计拒绝 {rej_total}"))
    except Exception as e:
        items.append(_item("写入/查询队列", STATUS_MANUAL, f"读取队列失败: {e}"))
    # ---- 段合并与 refresh 开销（ES 7.x 不支持 segments stats metric，改用 _cat/segments） ----
    try:
        code, body = _http_json(f"{base}/_cat/segments?format=json", timeout=10, headers=headers)
        segs = json.loads(body) or []
        seg_total = len(segs) if isinstance(segs, list) else 0
        items.append(_item("段合并与 refresh 开销", STATUS_OK if seg_total < 5000 else STATUS_WARN,
                           f"集群段总数 {seg_total}（阈值 5000，段过多查询变慢）"))
    except Exception as e:
        items.append(_item("段合并与 refresh 开销", STATUS_MANUAL, f"读取段统计失败: {e}"))
    # ---- 状态变更与恢复进度 ----
    try:
        code, body = _http_json(f"{base}/_cat/recovery?format=json", timeout=8, headers=headers)
        rec = json.loads(body) or []
        active = [r for r in rec if str(r.get("stage") or "") != "DONE"]
        items.append(_item("状态变更与恢复进度", STATUS_OK if not active else STATUS_WARN,
                           f"进行中的恢复任务 {len(active)} 个" +
                           ("（" + ", ".join(str(r.get('index')) for r in active[:3]) + "）" if active else "")))
    except Exception as e:
        items.append(_item("状态变更与恢复进度", STATUS_MANUAL, f"读取恢复状态失败: {e}"))
    # ---- 快照与备份 ----
    try:
        code, body = _http_json(f"{base}/_snapshot?format=json", timeout=8, headers=headers)
        snaps = json.loads(body) or []
        if isinstance(snaps, dict):
            snaps = [{"snapshot": k} for k in snaps.keys()]
        items.append(_item("快照备份", STATUS_OK,
                           f"快照仓库 {len(snaps)} 个" + ("：" + ", ".join(str(s.get('snapshot')) for s in snaps[:3]) if snaps else "（未配置仓库）")))
    except Exception as e:
        items.append(_item("快照备份", STATUS_MANUAL, f"读取快照失败（需 snapshot 权限或未配置仓库）: {e}"))
    # ---- ILM 执行状态 ----
    try:
        code, body = _http_json(f"{base}/_ilm/policy", timeout=8, headers=headers)
        pol = json.loads(body) or {}
        items.append(_item("ILM 执行状态", STATUS_OK,
                           f"ILM 策略 {len(pol)} 个" + ("：" + ", ".join(list(pol)[:3]) if pol else "（未配置策略）")))
    except Exception as e:
        items.append(_item("ILM 执行状态", STATUS_MANUAL, f"读取 ILM 失败（未启用或无权限）: {e}"))
    # ---- 证书与 License ----
    try:
        code, body = _http_json(f"{base}/_ssl/certificates", timeout=8, headers=headers)
        certs = json.loads(body) or []
        items.append(_item("证书与 License", STATUS_OK,
                           f"集群证书 {len(certs)} 张" + ("，到期时间 " + str(certs[0].get("expiry")) if certs else "")))
    except Exception as e:
        items.append(_item("证书与 License", STATUS_MANUAL, f"读取证书失败（需管理权限）: {e}"))
    # ---- 访问控制与暴露面 ----
    try:
        code, body = _http_json(f"{base}/_security/_authenticate", timeout=8, headers=headers)
        items.append(_item("访问控制与暴露面", STATUS_OK, f"当前账号鉴权正常（{json.loads(body).get('username', '?')}）"))
    except Exception as e:
        items.append(_item("访问控制与暴露面", STATUS_MANUAL, f"访问控制校验失败: {e}"))
    # ---- 系统资源与 IO ----
    try:
        code, body = _http_json(f"{base}/_nodes/stats/os?filter_path=nodes.*.os.cpu,nodes.*.os.mem,nodes.*.process", timeout=8, headers=headers)
        ns = json.loads(body).get("nodes") or {}
        cpus = []
        mems = []
        for nd in ns.values():
            osd = nd.get("os") or {}
            cpu = osd.get("cpu") or {}
            if cpu.get("percent") is not None:
                cpus.append(int(cpu.get("percent") or 0))
            mem = osd.get("mem") or {}
            used = int(mem.get("used_percent") or 0)
            if used:
                mems.append(used)
        if cpus or mems:
            items.append(_item("系统资源与 IO", STATUS_OK if (max(cpus or [0]) < 85 and max(mems or [0]) < 85) else STATUS_WARN,
                               f"节点 CPU 峰值 {max(cpus or [0])}%，内存峰值 {max(mems or [0])}%（阈值 85%）"))
    except Exception as e:
        items.append(_item("系统资源与 IO", STATUS_MANUAL, f"读取系统资源失败: {e}"))
    return {"ok": True, "error": "", "items": items}


# ---------- Nacos ----------
def check_nacos(entry):
    host, port = entry.get("host"), int(entry.get("port") or 8848)
    base = f"http://{host}:{port}"
    user, pwd = entry.get("username"), entry.get("password")
    qs = ""
    if user:
        try:
            code, body = _http_json(f"{base}/nacos/v1/auth/login", timeout=5, method="POST",
                                    data={"username": user, "password": pwd or ""})
            qs = "accessToken=" + json.loads(body).get("accessToken", "")
        except Exception as e:
            return {"ok": False, "error": f"Nacos 登录失败: {e}", "items": []}
    items = []
    try:
        code, body = _http_json(f"{base}/nacos/v1/console/server/state?{qs}", timeout=5)
        state = json.loads(body)
        items.append(_item("控制台可用", STATUS_OK, f"版本: {state.get('version') or '未知'}"))
    except Exception as e:
        return {"ok": False, "error": f"Nacos 控制台不可达: {e}", "items": []}
    try:
        code, body = _http_json(f"{base}/nacos/v1/ns/operator/metrics?{qs}", timeout=5)
        m = json.loads(body)
        st = (m.get("status") or "UP").upper()
        svc = m.get("serviceCount")
        sub = m.get("subscribeCount") or m.get("clientCount") or "-"
        items.append(_item("服务状态", STATUS_OK if st == "UP" else STATUS_BAD, f"节点状态: {st}"))
        items.append(_item("服务发现", STATUS_OK,
                           f"注册服务数: {svc if svc is not None else '-'}；订阅/客户端: {sub}（心跳异常请结合控制台人工确认）"))
    except Exception as e:
        items.append(_item("服务状态", STATUS_BAD, f"metrics 接口读取失败: {e}"))
    return {"ok": True, "error": "", "items": items}


# ---------- Nginx ----------
def check_nginx(entry):
    host = entry.get("host")
    port = int(entry.get("port") or 80)
    extra = entry.get("extra") or {}
    items = []
    try:
        s = socket.socket()
        s.settimeout(4)
        s.connect((host, port))
        s.close()
        items.append(_item("服务端口", STATUS_OK, f"{host}:{port} 可连接"))
    except Exception as e:
        return {"ok": False, "error": f"端口不可达: {e}", "items": []}
    stub = (extra.get("stub_path") or "").strip()
    if stub:
        try:
            code, body = _http_json(f"http://{host}:{port}{stub if stub.startswith('/') else '/' + stub}", timeout=5)
            import re
            m_act = re.search(r"Active connections:\s*(\d+)", body)
            m_rd = re.search(r"Reading:\s*(\d+)", body)
            m_wr = re.search(r"Writing:\s*(\d+)", body)
            m_wait = re.search(r"Waiting:\s*(\d+)", body)
            act = int(m_act.group(1)) if m_act else -1
            max_conn = int(extra.get("max_connections") or 0)
            status = STATUS_OK
            if max_conn and act >= max_conn:
                status = STATUS_BAD
            detail = f"Active={act} Reading={m_rd.group(1) if m_rd else '?'} Writing={m_wr.group(1) if m_wr else '?'} Waiting={m_wait.group(1) if m_wait else '?'}"
            if max_conn:
                detail += f"；配置上限 {max_conn}"
            items.append(_item("连接状态", status, detail))
        except Exception as e:
            items.append(_item("连接状态", STATUS_MANUAL,
                               f"stub_status({stub}) 读取失败: {e}；请确认已启用 ngx_http_stub_status_module"))
    else:
        items.append(_item("连接状态", STATUS_MANUAL, "未配置 stub_status 路径，无法自动读取连接数"))
    items.append(_item("负载均衡", STATUS_MANUAL, "upstream 后端健康请结合 Nginx 日志/业务人工确认"))
    return {"ok": True, "error": "", "items": items}


# ---------- RocketMQ ----------
def check_rocketmq(entry):
    extra = entry.get("extra") or {}
    items = []
    dash = (extra.get("dashboard_url") or "").strip()
    if dash:
        try:
            code, body = _http_json(dash.rstrip("/") + "/cluster/list.do", timeout=6)
            data = json.loads(body)
            cluster_list = data.get("clusterList") or data.get("data") or []
            n = len(cluster_list) if isinstance(cluster_list, list) else 0
            items.append(_item("集群状态", STATUS_OK if n > 0 else STATUS_BAD,
                               f"dashboard 可达，Broker/集群条目 {n} 个；master/slave 状态请在 dashboard 中人工复核"))
        except Exception as e:
            items.append(_item("集群状态", STATUS_BAD, f"dashboard {dash} 读取失败: {e}"))
    else:
        items.append(_item("集群状态", STATUS_MANUAL, "未配置 rocketmq-dashboard 地址，无法自动获取 Broker 列表"))
    addrs = (extra.get("addresses") or "").strip()
    if addrs:
        for a in [x.strip() for x in addrs.replace("，", ",").split(",") if x.strip()]:
            try:
                h, _, p = a.partition(":")
                s = socket.socket()
                s.settimeout(4)
                s.connect((h, int(p or 9876)))
                s.close()
                items.append(_item(f"端口 {a}", STATUS_OK, "可连接"))
            except Exception as e:
                items.append(_item(f"端口 {a}", STATUS_BAD, f"不可达: {e}"))
    else:
        items.append(_item("NameServer/Broker 端口", STATUS_MANUAL, "未配置地址列表（如 ip:9876,ip:10911），请填写后自动探测"))
    return {"ok": True, "error": "", "items": items}


# ---------- XXL-JOB ----------
def check_xxl_job(entry):
    extra = entry.get("extra") or {}
    admin = (extra.get("admin_url") or "").strip().rstrip("/")
    items = []
    if not admin:
        return {"ok": False, "error": "未配置 XXL-JOB 控制台地址（如 http://ip:8080/xxl-job-admin）", "items": []}
    import urllib.request, urllib.parse
    try:
        code, body = _http_json(admin + "/login", timeout=6, method="POST",
                                data={"userName": entry.get("username") or "admin",
                                      "password": entry.get("password") or ""})
        resp = json.loads(body)
        if resp.get("code") != 200:
            return {"ok": False, "error": f"登录失败: {resp.get('msg') or body[:200]}", "items": []}
        cookie = ""
        for k, v in (resp.get("cookies") or {}).items():
            cookie += f"{k}={v}; "
        items.append(_item("控制台登录", STATUS_OK, "账号密码登录成功"))
    except Exception as e:
        return {"ok": False, "error": f"控制台不可达或登录异常: {e}", "items": []}
    # 执行器注册
    try:
        req = urllib.request.Request(admin + "/jobgroup/pageList", method="POST")
        req.add_header("Cookie", cookie)
        with urllib.request.urlopen(req, urllib.parse.urlencode(
                {"start": 0, "length": 100}).encode(), timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        groups = data.get("data") or []
        offline = [g.get("appName") for g in groups
                   if not (g.get("registryList") or [])]
        items.append(_item("执行器状态", STATUS_OK if not offline else STATUS_BAD,
                           f"执行器组 {len(groups)} 个" + (f"；离线: {', '.join(map(str, offline))}" if offline else "，注册均在线")))
    except Exception as e:
        items.append(_item("执行器状态", STATUS_MANUAL, f"jobgroup 接口读取失败: {e}"))
    # 近期任务执行结果
    try:
        req = urllib.request.Request(admin + "/joblog/pageList", method="POST")
        req.add_header("Cookie", cookie)
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        from datetime import timedelta
        now = datetime.now()
        fmt = "%Y-%m-%d %H:%M:%S"
        body = urllib.parse.urlencode({
            "jobGroup": -1, "jobId": -1, "logStatus": -1,
            "filterTime": f"{(now - timedelta(days=1)).strftime(fmt)} - {now.strftime(fmt)}",
            "start": 0, "length": 500,
        }).encode()
        with urllib.request.urlopen(req, body, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        logs = data.get("data") or []
        fail = [l for l in logs if int(l.get("handleCode") or 0) not in (0, 200)]
        items.append(_item("任务执行(近24h)", STATUS_OK if not fail else STATUS_BAD,
                           f"触发 {len(logs)} 次，失败/异常 {len(fail)} 次" +
                           (f"（logId: {', '.join(str(l.get('id')) for l in fail[:5])}）" if fail else "")))
    except Exception as e:
        items.append(_item("任务执行", STATUS_MANUAL, f"joblog 接口读取失败: {e}"))
    return {"ok": True, "error": "", "items": items}


# ---------- EMQX ----------
def check_emqx(entry):
    extra = entry.get("extra") or {}
    base = (extra.get("api_url") or f"http://{entry.get('host')}:{extra.get('api_port') or 18083}").rstrip("/")
    api_key, api_secret = extra.get("api_key") or entry.get("username"), extra.get("api_secret") or entry.get("password")
    ver = (extra.get("api_version") or "v5").lower()
    items = []
    try:
        if ver.startswith("v5"):
            headers = {"X-API-Key": api_key or "", "X-API-Secret": api_secret or ""}
            code, body = _http_json(f"{base}/api/v5/nodes", timeout=6, headers=headers)
        else:
            code, body = _http_json(f"{base}/api/v4/nodes", timeout=6, auth=(api_key or "", api_secret or ""))
        nodes = json.loads(body)
        if isinstance(nodes, dict):
            nodes = nodes.get("data") or []
        down = [n.get("node") or n.get("name") for n in nodes
                if str((n.get("status") or "Running")).lower() not in ("running", "started", "up")]
        conn_total = sum(int(n.get("live_connections") or n.get("connections") or 0) for n in nodes)
        sub_total = sum(int(n.get("subscriptions") or n.get("subscription_count") or 0) for n in nodes)
        items.append(_item("集群节点", STATUS_OK if not down else STATUS_BAD,
                           f"节点 {len(nodes)} 个" + (f"；异常: {', '.join(map(str, down))}" if down else "，全部在线")))
        items.append(_item("连接/订阅", STATUS_OK, f"会话 {conn_total}，订阅 {sub_total}"))
    except Exception as e:
        return {"ok": False, "error": f"EMQX API 不可达或鉴权失败: {e}", "items": []}
    items.append(_item("规则引擎/数据集成", STATUS_MANUAL,
                       "规则引擎命中与 WebHook 成功率请在 Dashboard Monitor 页人工确认"))
    items.append(_item("资源与容量", STATUS_MANUAL, "EMQX 容器/主机 CPU、内存、磁盘请结合主机巡检人工确认"))
    return {"ok": True, "error": "", "items": items}


def _ssh_credentials(entry):
    """解析组件巡检使用的 SSH 凭据，返回 (user, password, port)。

    注意：组件自身的 username/password 是**业务协议账号**（Cassandra 的 CQL 账号、
    Kafka/EMQX 的客户端账号等），不能拿来登录 SSH；用它们连 22 端口必然 Authentication failed。
    SSH 凭据来源优先级：
      1) entry["ssh_user"] / entry["ssh_password"]：组件级显式填写；
      2) extra.ssh_user / extra.ssh_password：高级参数里的显式覆盖；
      3) entry["ssh"]：「配置管理-主机」中该主机的 SSH 账号密码（由 app.py 注入）；
      4) 兜底 root。
    """
    extra = entry.get("extra") or {}
    ssh_info = entry.get("ssh") if isinstance(entry.get("ssh"), dict) else {}
    user = (entry.get("ssh_user") or extra.get("ssh_user") or "").strip()
    pwd = entry.get("ssh_password") or extra.get("ssh_password") or ""
    if not user:
        user = (ssh_info.get("username") or "").strip()
    pwd = pwd or ssh_info.get("password") or ""
    try:
        port = int(ssh_info.get("port") or entry.get("ssh_port") or extra.get("ssh_port") or 22)
    except (TypeError, ValueError):
        port = 22
    return (user or "root"), (pwd or ""), port


# ---------- Cassandra（SSH + nodetool）----------
def _nodetool_failed(text):
    """判断 nodetool 输出是否为执行失败信息（而非有效结果）。"""
    low = (text or "").lower()
    for kw in ("executable file not found", "oci runtime exec failed", "no such file or directory",
               "command not found", "cannot connect", "connection refused", "permission denied"):
        if kw in low:
            return True
    return False


def check_cassandra(entry):
    """Cassandra 巡检：nodetool 需在节点主机上通过 SSH 执行。
    注意：组件的 port 是 CQL 端口(9042)，SSH 必须使用独立端口 ssh_port（默认 22）。"""
    items = []
    try:
        import paramiko
    except ImportError:
        return {"ok": False, "error": "未安装 paramiko", "items": []}
    host = entry.get("host")
    extra = entry.get("extra") or {}
    # SSH 凭据与业务协议账号分开取：组件里填的账号是 CQL 账号，不能用于 SSH。
    user, pwd, ssh_port = _ssh_credentials(entry)
    nodetool = (extra.get("nodetool_cmd") or "nodetool status").strip()
    jmx_user = extra.get("jmx_user") or ""
    jmx_pwd = extra.get("jmx_password") or ""
    nt_prefix = ""
    if jmx_user:
        nt_prefix = f"nodetool -u {jmx_user} " + (f"-p {jmx_pwd} " if jmx_pwd else "")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(hostname=host, port=ssh_port, username=user,
                    password=pwd, timeout=8, look_for_keys=False, allow_agent=False)
        # 定位 nodetool：优先宿主机，其次 docker exec 进容器并用容器内绝对路径
        nt_prefix = ""
        try:
            _, o_nt, _ = ssh.exec_command(
                "NT=$(command -v nodetool 2>/dev/null || ls /usr/local/bin/nodetool /opt/cassandra/bin/nodetool 2>/dev/null | head -1); "
                "if [ -z \"$NT\" ] && command -v docker >/dev/null 2>&1; then "
                "CID=$(docker ps --format '{{.Names}}|{{.Image}}' 2>/dev/null | grep -i cassandra | grep -vi exporter | head -1 | cut -d'|' -f1); "
                "if [ -n \"$CID\" ]; then "
                "IN=$(docker exec $CID sh -c 'command -v nodetool || ls /opt/cassandra/bin/nodetool /usr/local/bin/nodetool 2>/dev/null | head -1' 2>/dev/null | tr -d '\\r'); "
                "[ -n \"$IN\" ] && NT=\"docker exec $CID $IN\"; fi; fi; echo \"$NT\"", timeout=25)
            nt_prefix = (o_nt.read().decode("utf-8", "replace") or "").strip().splitlines()[-1].strip() \
                if o_nt else ""
        except Exception:
            nt_prefix = ""
        nodetool_cmd = nt_prefix or "nodetool"
        if nodetool_cmd:
            nodetool = f"{nodetool_cmd} status"
        _, stdout, stderr = ssh.exec_command(nodetool, timeout=30)
        out = stdout.read().decode("utf-8", "replace")
        err = stderr.read().decode("utf-8", "replace")
        if not out.strip() and err.strip():
            return {"ok": False,
                    "error": f"nodetool 执行失败（SSH {host}:{ssh_port} 用户 {user}）: {err[:300]}",
                    "items": []}
        lines = out.splitlines()
        nodes = []
        dcs = 0
        for ln in lines:
            ln = ln.strip()
            if ln.startswith("Datacenter"):
                dcs += 1
                continue
            parts = ln.split()
            if len(parts) >= 2 and parts[0] in ("UN", "UP", "DN", "UL", "UD", "UJ", "UM"):
                nodes.append({"state": parts[0], "address": parts[1]})
        bad = [n for n in nodes if n["state"] not in ("UN", "UP")]
        items.append(_item("集群状态", STATUS_OK if nodes and not bad else STATUS_BAD,
                           f"数据中心 {dcs} 个，节点 {len(nodes)} 个；状态: " +
                           (", ".join(f"{n['state']}={n['address']}" for n in nodes) or "无输出") +
                           ("；异常节点: " + ", ".join(f"{n['state']}={n['address']}" for n in bad) if bad else "")))
        # 磁盘使用率（SSH 直查）
        try:
            _, o2, _ = ssh.exec_command("df -h / /var/lib/cassandra 2>/dev/null | awk 'NR>1 && NF>4 {print $5, $6}' | head -3",
                                        timeout=12)
            disk_txt = " | ".join(x.strip() for x in o2.read().decode("utf-8", "replace").splitlines() if x.strip())
            if disk_txt:
                pct = max([int(p.strip("%")) for p in disk_txt.split() if p.strip("%").isdigit()] or [0])
                items.append(_item("磁盘使用率", STATUS_OK if pct < 70 else STATUS_BAD,
                                   f"数据盘使用率 {disk_txt}（阈值 70%）"))
        except Exception:
            pass
        # TPStats 丢弃
        try:
            _, o3, _ = ssh.exec_command(f"{nodetool_cmd} tpstats 2>/dev/null | grep -E 'Dropped|Active|Pending' | head -12",
                                        timeout=20)
            tp = o3.read().decode("utf-8", "replace")
            dropped = sum(int(x) for x in __import__("re").findall(r"Dropped\s*:\s*(\d+)", tp))
            if tp.strip():
                items.append(_item("TPStats 丢弃", STATUS_OK if dropped == 0 else STATUS_BAD,
                                   f"Dropped 合计 {dropped}（应长期为 0）"))
        except Exception:
            pass
        # Compaction 积压
        try:
            _, o4, _ = ssh.exec_command(f"{nodetool_cmd} compactionstats 2>/dev/null | head -20", timeout=25)
            cs = o4.read().decode("utf-8", "replace")
            if cs.strip():
                import re as _re
                pend = [int(x) for x in _re.findall(r"pending tasks:\s*(\d+)", cs)]
                pend = pend[0] if pend else 0
                items.append(_item("Compaction 积压", STATUS_OK if pend < 20 else STATUS_BAD,
                                   f"pending tasks {pend}（参考阈值 20 且需趋势下降）"))
        except Exception:
            pass
        # 版本与堆
        try:
            _, o5, _ = ssh.exec_command(f"{nodetool_cmd} info 2>/dev/null | grep -E 'Native Transport active|^Release version|heap'", timeout=20)
            info = " | ".join(x.strip() for x in o5.read().decode("utf-8", "replace").splitlines() if x.strip())
            if info:
                items.append(_item("版本与运行信息", STATUS_OK, info[:180]))
        except Exception:
            pass
        # ---- Gossip 心跳 ----
        try:
            _, o6, _ = ssh.exec_command(f"{nodetool_cmd} gossipinfo 2>/dev/null | grep -E '^generation|^heartbeat' | head -6", timeout=20)
            ginfo = o6.read().decode("utf-8", "replace")
            gens = [int(x) for x in __import__("re").findall(r"generation:\s*(\d+)", ginfo)]
            hbs = [int(x) for x in __import__("re").findall(r"heartbeat:\s*(\d+)", ginfo)]
            if gens:
                spread = max(gens) - min(gens)
                items.append(_item("Gossip 心跳", STATUS_OK if spread <= 2 else STATUS_WARN,
                                   f"generation {min(gens)}~{max(gens)}（差 {spread}），心跳计数 {len(hbs)}"))
        except Exception:
            pass
        # ---- 数据分布均衡度 ----
        try:
            _, o7, _ = ssh.exec_command(f"{nodetool_cmd} describecluster 2>/dev/null | head -30", timeout=25)
            dc_txt = o7.read().decode("utf-8", "replace")
            owns = [float(x) for x in __import__("re").findall(r"Owns\s*:\s*([\d.]+)%", dc_txt)]
            loads = [float(x) for x in __import__("re").findall(r"Load\s*:\s*([\d.]+)", dc_txt)]
            if owns:
                own_spread = max(owns) - min(owns)
                load_spread = (max(loads) - min(loads)) if loads else 0
                items.append(_item("数据分布均衡度", STATUS_OK if own_spread < 10 else STATUS_WARN,
                                   f"各节点 Owns {min(owns):.1f}%~{max(owns):.1f}%（偏差 {own_spread:.1f}%，阈值 10%），"
                                   f"Load 差距 {load_spread:.2f}"))
        except Exception:
            pass
        # ---- Stream 传输与 repair 进度 ----
        try:
            _, o8, _ = ssh.exec_command(f"{nodetool_cmd} netstats 2>/dev/null | grep -E 'Repair|Read Repair|Stream' | head -8", timeout=25)
            ns = o8.read().decode("utf-8", "replace")
            if ns.strip():
                items.append(_item("Stream 传输与 repair 进度", STATUS_OK, "；".join(
                    x.strip() for x in ns.splitlines() if x.strip())[:220]))
        except Exception:
            pass
        # ---- Repair 覆盖（nodetool repair 状态难直读，用 nodetool status 的节点数与 GC grace 提示） ----
        try:
            _, o9, _ = ssh.exec_command(f"{nodetool_cmd} status 2>/dev/null | tail -3", timeout=20)
            tail = o9.read().decode("utf-8", "replace").strip()
            if tail and not _nodetool_failed(tail):
                items.append(_item("节点状态概览", STATUS_OK, tail.replace("\n", " ")[:200]))
        except Exception:
            pass
        # ---- SSTable 数量与墓碑 ----
        try:
            _, o10, _ = ssh.exec_command(f"{nodetool_cmd} tablestats 2>/dev/null | tail -8", timeout=30)
            ts_txt = o10.read().decode("utf-8", "replace")
            if ts_txt.strip() and not _nodetool_failed(ts_txt):
                import re as _re2
                tombs = [int(x) for x in _re2.findall(r"Cell tombstone deletion time:\s*([\d.]+)", ts_txt)]
                items.append(_item("SSTable 与墓碑统计", STATUS_OK,
                                   "；".join(x.strip() for x in ts_txt.splitlines() if x.strip())[:220]))
        except Exception:
            pass
        # ---- 快照与备份 ----
        try:
            _, o11, _ = ssh.exec_command(f"{nodetool_cmd} listsnapshots 2>/dev/null | head -12", timeout=25)
            snaps = [x.strip() for x in o11.read().decode("utf-8", "replace").splitlines() if x.strip()]
            if snaps and not _nodetool_failed(" ".join(snaps)):
                items.append(_item("快照与备份", STATUS_OK, "最近快照: " + " | ".join(snaps[:4])[:200]))
        except Exception:
            pass
        # ---- 堆与 GC ----
        try:
            _, o12, _ = ssh.exec_command(f"{nodetool_cmd} info 2>/dev/null | grep -E 'heap|GC' | head -8", timeout=20)
            heap = o12.read().decode("utf-8", "replace")
            if heap.strip():
                items.append(_item("堆与 GC", STATUS_OK, " | ".join(x.strip() for x in heap.splitlines() if x.strip())[:200]))
        except Exception:
            pass
        # ---- 系统日志异常（读取 Cassandra 自身日志） ----
        try:
            _, o13, _ = ssh.exec_command(
                "for f in /var/log/cassandra/system.log /opt/cassandra/logs/system.log "
                "/var/log/cassandra/*.log; do [ -f \"$f\" ] && echo \"FILE:$f\" && tail -50 \"$f\" | "
                "grep -ciE 'ERROR|FATAL|Exception' && break; done", timeout=20)
            ltxt = o13.read().decode("utf-8", "replace").strip()
            if ltxt:
                import re as _re3
                cnt = _re3.findall(r"^(\d+)$", ltxt, _re3.M)
                n = int(cnt[0]) if cnt else 0
                items.append(_item("系统日志异常", STATUS_OK if n == 0 else STATUS_WARN,
                                   f"最近 50 行日志中 ERROR/FATAL/Exception 出现 {n} 次"))
        except Exception:
            pass
    except Exception as e:
        return {"ok": False,
                "error": (f"SSH/nodetool 失败（{host}:{ssh_port}，SSH 用户 {user}）：{e}。"
                          f"组件中填写的账号仅用于 CQL 端口 {entry.get('port') or 9042} 的协议连接，"
                          f"nodetool 需要节点主机的 SSH 账号：请在「配置管理-主机」中补齐 {host} 的 "
                          f"SSH 账号密码，或在组件 extra 中填写 ssh_user / ssh_password"),
                "items": []}
    finally:
        try:
            ssh.close()
        except Exception:
            pass
    return {"ok": True, "error": "", "items": items}


# ---------- Kafka（kafka CLI）----------
def check_kafka(entry):
    """Kafka 巡检：优先使用 kafka-topics/kafka-consumer-groups CLI；无 CLI 时全部转手动。"""
    extra = entry.get("extra") or {}
    # 集群内服务：优先用集群内 svc 地址（在节点上执行 CLI 时该域名可解析）
    svc_host = (extra.get("service_host") or "").strip()
    svc_port = (extra.get("service_port") or "").strip()
    bootstrap = (extra.get("bootstrap_servers")
                 or (f"{svc_host}:{svc_port}" if svc_host and svc_port else "")
                 or f"{entry.get('host')}:{entry.get('port') or 9092}")
    topics_cmd = (extra.get("topics_cmd") or "kafka-topics.sh").strip()
    groups_cmd = (extra.get("groups_cmd") or "kafka-consumer-groups.sh").strip()
    # SASL 集群需要 --command-config 携带 JAAS 凭据（节点上的 kafka.properties）
    sasl_cfg = (extra.get("sasl_config") or "").strip()
    sasl_arg = (" --command-config %s" % sasl_cfg) if sasl_cfg else ""
    items = []
    try:
        import paramiko
    except ImportError:
        return {"ok": False, "error": "未安装 paramiko", "items": []}
    host = entry.get("host")
    # Kafka CLI 需要登录节点主机执行，组件账号是业务账号，不能当 SSH 账号用
    user, pwd, ssh_port = _ssh_credentials(entry)
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        ssh.connect(hostname=host, port=ssh_port, username=user, password=pwd,
                    timeout=8, look_for_keys=False, allow_agent=False)
        _, o1, e1 = ssh.exec_command(f"{topics_cmd} --bootstrap-server {bootstrap}{sasl_arg} --describe 2>&1 | head -40", timeout=30)
        out1 = o1.read().decode("utf-8", "replace")
        low1 = out1.lower()
        if "authentication failed" in low1 or "sasl authentication" in low1:
            return {"ok": False,
                    "error": "Kafka SASL 认证失败：CLI 未携带有效的 JAAS/SASL 凭据，"
                             "请在组件扩展参数中配置 sasl_config（--command-config 文件）后重试",
                    "items": [_item("Broker 与 Topic", STATUS_BAD,
                                    "kafka-topics.sh 连接被拒（Authentication failed），需要 SASL 凭据")]}
        if "not found" in out1.lower() or "command not found" in out1.lower() or not out1.strip():
            items.append(_item("Broker 与 Topic", STATUS_MANUAL,
                               f"未找到 {topics_cmd} 或无输出，请人工执行 kafka-topics.sh --describe（bootstrap={bootstrap}）"))
            items.append(_item("消费组 Lag", STATUS_MANUAL,
                               f"请人工执行 {groups_cmd} --bootstrap-server {bootstrap} --describe --all-groups"))
            items.append(_item("副本与分区配置", STATUS_MANUAL, "关键 topic RF=3、min.insync=2、分区数是否合理"))
            items.append(_item("磁盘使用与保留策略", STATUS_MANUAL, "磁盘水位与 retention 配置"))
            items.append(_item("认证与授权", STATUS_MANUAL, "SASL/SSL 与 ACL 配置"))
            return {"ok": True, "error": "", "items": items}
        import re as _re
        offline = len(_re.findall(r"Leader:\s*-1", out1))
        urp = len(_re.findall(r"ISR:", out1))
        items.append(_item("Broker 与 Topic", STATUS_OK if offline == 0 else STATUS_BAD,
                           f"topic 描述已读取，Leader=-1 的分区 {offline} 个（应为 0），ISR 记录 {urp} 条"))
        _, o2, _ = ssh.exec_command(f"{groups_cmd} --bootstrap-server {bootstrap}{sasl_arg} --describe --all-groups 2>&1 | head -40", timeout=30)
        out2 = o2.read().decode("utf-8", "replace")
        lags = [int(x) for x in _re.findall(r"LAG\s*[:=]?\s*(\d+)", out2)]
        if out2.strip():
            total = sum(lags)
            items.append(_item("消费组 Lag", STATUS_OK if total == 0 else STATUS_BAD,
                               f"消费组累计 Lag {total}（{len(lags)} 个分区有积压）"))
    except Exception as e:
        return {"ok": False, "error": f"Kafka CLI 执行失败: {e}", "items": []}
    finally:
        try:
            ssh.close()
        except Exception:
            pass
    return {"ok": True, "error": "", "items": items}


CHECKERS = {
    "mysql": check_mysql,
    "postgresql": check_postgresql,
    "redis": (_mw.check_redis_auto_v2 if _mw else check_redis),
    "elasticsearch": check_elasticsearch,
    "nacos": (_mw.check_nacos_auto_v2 if _mw else check_nacos),
    "nginx": (_mw.check_nginx_auto if _mw else check_nginx),
    "rocketmq": check_rocketmq,
    "xxl-job": (_mw.check_xxl_job_auto_v2 if _mw else check_xxl_job),
    "emqx": (_mw.check_emqx_auto_v2 if _mw else check_emqx),
    "cassandra": check_cassandra,
    "kafka": (_mw.check_kafka_auto_v2 if _mw else check_kafka),
    "rabbitmq": (_mw.check_rabbitmq_auto if _mw else None),
    "traefik": (_mw.check_traefik_auto if _mw else None),
    "flink": (_mw.check_flink_auto if _mw else None),
}
# CHECKERS 中值为 None 的类型表示该类型暂不支持自动巡检
CHECKERS = {k: v for k, v in CHECKERS.items() if v}

DB_DEEP_CHECKS = {
    "mysql": check_mysql,
    "postgresql": check_postgresql,
    "redis": (_mw.check_redis_auto_v2 if _mw else check_redis),
    "cassandra": check_cassandra,
}

# 数据库类型的默认手动巡检项（清单：备份/慢 SQL/大 key 等）
DB_MANUAL_ITEMS = {
    "mysql": [
        {"name": "备份是否成功", "note": ""},
    ],
    "postgresql": [
        {"name": "备份是否成功", "note": ""},
    ],
    "redis": [
        {"name": "大 key", "note": ""},
    ],
}

# 深度巡检的最长耗时（秒）：保障主巡检结果 10 秒内返回
DEEP_CHECK_TIMEOUT = 8
# 需要 SSH 执行 CLI/nodetool 的类型耗时更长，单独放宽（否则会被判定「超时跳过」，查不到数据）
DEEP_CHECK_TIMEOUT_BY_TYPE = {
    "cassandra": 60,   # nodetool status/tpstats/compactionstats 等
    "mysql": 15,
    "postgresql": 15,
    "redis": 60,      # 集群内 redis-cli 多次调用（Pod exec）
}


def _deep_backup_item(t, backup_info):
    """「备份是否成功」巡检项：优先依据主机计划任务的备份探测结论，无依据时保持手动。"""
    item = None
    for mi in DB_MANUAL_ITEMS.get(t, []):
        if mi.get("name") == "备份是否成功":
            item = mi
            break
    if not item:
        return None
    if not backup_info:
        return _item("备份是否成功", STATUS_MANUAL, item.get("note") or "未探测到备份计划任务，请人工确认")
    tasks = backup_info.get("tasks") or []
    if not tasks:
        return _item("备份是否成功", STATUS_MANUAL,
                     "该主机未发现数据库备份计划任务，请人工确认")
    # 同一主机可能有多个备份任务，优先匹配数据库类型
    type_keys = {"mysql": ("mysql", "mysqldump"), "postgresql": ("postgres", "pg_dump", "pgsql"),
                 "redis": ("redis",)}
    keys = type_keys.get(t, ())
    typed = [tk for tk in tasks
             if any(k in (tk.get("cron") or "").lower() or k in (tk.get("script") or "").lower() for k in keys)]
    pool = typed or tasks
    best = None
    for tk in pool:
        if tk.get("status") == "成功":
            best = tk
            break
        if best is None:
            best = tk
    status_map = {"成功": STATUS_OK, "失败": STATUS_WARN, "未备份": STATUS_WARN, "未知": STATUS_MANUAL}
    st = status_map.get(best.get("status"), STATUS_MANUAL)
    detail = best.get("detail") or ""
    if best.get("files"):
        detail = (detail + "；最近备份文件: " + "; ".join(best["files"][:3])).strip("；")
    return _item("备份是否成功", st, detail or item.get("note") or "")


def check_database_deep(db_entry, backup_info=None, slow_query_seconds=None):
    """数据库深度巡检（按类型）：MySQL/PG 性能与锁、Redis 主从与性能。
    返回巡检项列表 [{name,status,detail}]，异常项由调用方计入状态。
    backup_info: 该数据库所在主机的备份任务探测结果（来自自动探测）。
    slow_query_seconds: 慢 SQL 判定阈值（秒），来自阈值设置。"""
    t = (db_entry.get("type") or "").strip().lower()
    checker = DB_DEEP_CHECKS.get(t)
    items = []
    if checker:
        entry = {
            "host": db_entry.get("host"),
            "port": db_entry.get("port"),
            "username": db_entry.get("username"),
            "password": db_entry.get("password"),
            "extra": db_entry.get("extra") or {},
            "slow_query_seconds": slow_query_seconds,
            # 节点主机的 SSH 凭据（Cassandra 等需 SSH 执行 CLI 的检查用）
            "ssh": db_entry.get("ssh") or {},
            "ssh_port": db_entry.get("ssh_port") or 22,
        }
        holder = {}

        def _run():
            try:
                holder["res"] = checker(entry)
            except Exception as e:
                holder["err"] = f"{type(e).__name__}: {e}"

        timeout = DEEP_CHECK_TIMEOUT_BY_TYPE.get(t, DEEP_CHECK_TIMEOUT)
        th = threading.Thread(target=_run, daemon=True)
        th.start()
        th.join(timeout)
        if th.is_alive():
            items.append(_item("深度巡检", STATUS_MANUAL,
                               f"深度检查超过 {timeout} 秒未完成，本次跳过（保障巡检时效）"))
        elif "err" in holder:
            items.append(_item("深度巡检", STATUS_BAD, holder["err"]))
        else:
            res = holder.get("res") or {}
            items = list(res.get("items") or [])
            if not res.get("ok") and res.get("error"):
                items.append(_item("深度巡检", STATUS_BAD, res.get("error")))
    # 「备份是否成功」：有主机备份探测结论则给结论，否则保持手动
    bk = _deep_backup_item(t, backup_info)
    if bk:
        items.append(bk)
    for mi in DB_MANUAL_ITEMS.get(t, []):
        if mi.get("name") == "备份是否成功":
            continue
        items.append(_item(mi.get("name", ""), STATUS_MANUAL, mi.get("note") or ""))
    return items


def fetch_slow_queries(entry, limit=20):
    """抓取慢 SQL 列表（页面异步展示用，不参与主巡检，避免拖慢巡检耗时）。
    返回 {ok, source, items:[{sql, count, total_ms, avg_ms}], error}"""
    t = (entry.get("type") or "").strip().lower()
    host, port = entry.get("host"), int(entry.get("port") or 0)
    user, pwd = entry.get("username"), entry.get("password")
    limit = max(1, min(200, int(limit or 20)))
    try:
        if t == "mysql":
            return _fetch_slow_queries_mysql(host, port, user, pwd, limit,
                                             _slow_query_seconds(entry))
        if t == "postgresql":
            dbname = ((entry.get("extra") or {}).get("database") or "postgres").strip() or "postgres"
            return _fetch_slow_queries_pg(host, port, user, pwd, limit, dbname,
                                          _slow_query_seconds(entry))
        if t == "redis":
            return _fetch_slow_queries_redis(host, port, pwd, limit, _slow_query_seconds(entry))
        return {"ok": False, "error": "该数据库类型暂不支持慢 SQL 列表"}
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _fetch_slow_queries_mysql(host, port, user, pwd, limit, slow_sec=3.0):
    import pymysql
    conn = pymysql.connect(host=host, port=port, user=user, password=pwd,
                           connect_timeout=5, read_timeout=8, write_timeout=5)
    items = []
    source = ""
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                "SELECT LEFT(DIGEST_TEXT, 300), COUNT_STAR, "
                "ROUND(SUM_TIMER_WAIT/1000000000, 1), ROUND(AVG_TIMER_WAIT/1000000000, 2) "
                "FROM performance_schema.events_statements_summary_by_digest "
                "WHERE DIGEST_TEXT IS NOT NULL AND SUM_TIMER_WAIT > 0 "
                "ORDER BY SUM_TIMER_WAIT DESC LIMIT %s", (limit,))
            rows = cur.fetchall() or []
            if rows:
                source = "performance_schema"
                for r in rows:
                    items.append({"sql": r[0] or "", "count": int(r[1] or 0),
                                  "total_ms": float(r[2] or 0), "avg_ms": float(r[3] or 0),
                                  "over_threshold": float(r[3] or 0) >= slow_sec * 1000})
        except Exception:
            items = []
        if not items:
            try:
                cur.execute("SHOW VARIABLES LIKE 'slow_query_log'")
                row = cur.fetchone()
                enabled = bool(row and str(row[1]).upper() == "ON")
            except Exception:
                enabled = False
            if enabled:
                try:
                    cur.execute(
                        "SELECT LEFT(sql_text, 300), time, COUNT(*) FROM slow_query_log "
                        "GROUP BY sql_text, time ORDER BY COUNT(*) DESC LIMIT %s", (limit,))
                    rows = cur.fetchall() or []
                    source = "slow_query_log"
                    for r in rows:
                        items.append({"sql": r[0] or "", "count": int(r[2] or 0),
                                      "total_ms": float(r[1] or 0) * 1000, "avg_ms": float(r[1] or 0) * 1000,
                                      "over_threshold": float(r[1] or 0) >= slow_sec})
                except Exception as e:
                    return {"ok": False, "error": f"slow_query_log 读取失败: {e}"}
            else:
                return {"ok": False, "error": "慢查询未开启（slow_query_log=OFF）且 performance_schema 无数据"}
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return {"ok": True, "source": source, "items": items,
            "slow_query_seconds": slow_sec,
            "over_threshold_count": sum(1 for x in items if x.get("over_threshold"))}


def _fetch_slow_queries_pg(host, port, user, pwd, limit, dbname="postgres", slow_sec=3.0):
    import psycopg2
    conn = psycopg2.connect(host=host, port=port, user=user, password=pwd,
                            dbname=dbname, connect_timeout=5)
    try:
        conn.autocommit = True
    except Exception:
        pass
    items = []
    source = ""
    note = ""
    try:
        cur = conn.cursor()
        has_stat = False
        try:
            cur.execute("SELECT count(*) FROM pg_extension WHERE extname='pg_stat_statements'")
            has_stat = int((cur.fetchone() or [0])[0] or 0) > 0
        except Exception:
            has_stat = False

        if has_stat:
            # 注意：psycopg2 的占位符是 %s，SQL 文本里不能再出现裸 %（如 '%xxx%'），
            # 否则会被当成参数占位符，导致 IndexError: tuple index out of range。
            attempts = [
                ("SELECT LEFT(query, 300), calls, ROUND(total_exec_time::numeric, 1), "
                 "ROUND(mean_exec_time::numeric, 2) FROM pg_stat_statements "
                 "WHERE query NOT LIKE %s ORDER BY total_exec_time DESC LIMIT %s",
                 ("%pg_stat_statements%", limit)),
                ("SELECT LEFT(query, 300), calls, ROUND(total_time::numeric, 1), "
                 "ROUND(mean_time::numeric, 2) FROM pg_stat_statements "
                 "WHERE query NOT LIKE %s ORDER BY total_time DESC LIMIT %s",
                 ("%pg_stat_statements%", limit)),
            ]
            for sql, params in attempts:
                try:
                    cur.execute(sql, params)
                    rows = cur.fetchall() or []
                    source = "pg_stat_statements"
                    note = ""
                    for r in rows:
                        items.append({"sql": r[0] or "", "count": int(r[1] or 0),
                                      "total_ms": float(r[2] or 0), "avg_ms": float(r[3] or 0),
                                      "over_threshold": float(r[3] or 0) >= slow_sec * 1000})
                    break
                except Exception as e:
                    items = []
                    note = f"pg_stat_statements 读取失败，已降级为当前执行中查询：{e}"

        if not items:
            # 未启用/无权限/暂无统计时，降级展示当前超过阈值的执行中查询。
            source = "pg_stat_activity"
            if not note:
                note = ("未启用 pg_stat_statements，仅展示当前超过阈值的执行中查询"
                        if not has_stat else
                        "pg_stat_statements 暂无统计，仅展示当前超过阈值的执行中查询")
            cur.execute(
                "SELECT LEFT(query, 300), COUNT(*), "
                "ROUND(SUM(EXTRACT(EPOCH FROM (now() - query_start))) * 1000, 1), "
                "ROUND(AVG(EXTRACT(EPOCH FROM (now() - query_start))) * 1000, 2) "
                "FROM pg_stat_activity "
                "WHERE state = 'active' AND query_start IS NOT NULL AND pid <> pg_backend_pid() "
                "AND EXTRACT(EPOCH FROM (now() - query_start)) >= %s "
                "AND query NOT ILIKE %s "
                "GROUP BY LEFT(query, 300) "
                "ORDER BY MAX(EXTRACT(EPOCH FROM (now() - query_start))) DESC LIMIT %s",
                (slow_sec, "%pg_stat_activity%", limit))
            for r in cur.fetchall() or []:
                items.append({"sql": r[0] or "", "count": int(r[1] or 0),
                              "total_ms": float(r[2] or 0), "avg_ms": float(r[3] or 0),
                              "over_threshold": True})
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return {"ok": True, "source": source or "pg_stat_activity", "items": items,
            "slow_query_seconds": slow_sec, "note": note,
            "over_threshold_count": sum(1 for x in items if x.get("over_threshold"))}


def _fetch_slow_queries_redis(host, port, pwd, limit, slow_sec=3.0):
    raw = _resp_command(host, port, "SLOWLOG", "GET", str(limit), password=pwd)
    items = []
    for line in (raw or "").splitlines():
        parts = [p.strip().strip('"') for p in line.split(",")]
        if len(parts) < 4:
            continue
        try:
            dur_us = float(parts[2])
        except (TypeError, ValueError):
            dur_us = 0.0
        items.append({"sql": parts[3], "count": 1, "total_ms": round(dur_us / 1000.0, 2),
                      "avg_ms": round(dur_us / 1000.0, 2),
                      "over_threshold": dur_us >= slow_sec * 1000000})
    return {"ok": True, "source": "SLOWLOG", "items": items,
            "slow_query_seconds": slow_sec,
            "over_threshold_count": sum(1 for x in items if x.get("over_threshold"))}


def _friendly_error(text):
    """把底层异常文本转成可直接在巡检结果里展示的中文原因。"""
    raw = str(text or "").strip()
    low = raw.lower()
    if "authentication failed" in low or "authenticationexception" in low:
        if "ssh" in low or "paramiko" in low or "authentic banner" in low:
            return ("SSH 用户名或密码错误（Authentication failed）：请检查该组件的 SSH 账号、密码与端口"
                    + (f"；原始错误：{raw}" if raw else ""))
        return f"认证失败（账号或密码不正确）：{raw}"
    if "password" in low and ("none" in low or "required" in low):
        return f"SSH 认证失败（未提供密码或密钥）：{raw}"
    if "timed out" in low or "timeout" in low:
        return f"SSH 连接超时：请检查主机是否在线、22 端口是否开放；原始错误：{raw}"
    if "name or service not known" in low or "nodenames" in low:
        return f"SSH 主机地址无法解析：{raw}"
    return raw or "未知错误"


def _cluster_service_hint(entry):
    """K8s 集群内服务的提示：集群外无法用节点 IP:端口 直连。"""
    extra = entry.get("extra") or {}
    sh = (extra.get("service_host") or "").strip()
    if not sh:
        return ""
    sp = extra.get("service_port")
    return ("该服务运行在 K8s 集群内（%s%s），巡检机无法直连节点 IP:端口；"
            "建议在集群内执行检查，或将服务以 NodePort 暴露后再巡检") % (
        sh, (":" + str(sp)) if sp else "")


def check_component(entry):
    """巡检单个组件条目，永不抛异常。"""
    t = (entry.get("type") or "").strip().lower()
    checker = CHECKERS.get(t)
    manual = _manual_items(entry)

    def with_error(msg):
        """把检查失败原因作为首条「异常」巡检项，确保页面上能看到原因。"""
        full = _friendly_error(msg)
        hint = _cluster_service_hint(entry)
        low = str(msg or "").lower()
        if hint and ("refused" in low or "unreachable" in low or "不可达" in low
                     or "failed to establish" in low or "connection" in low):
            full = full + "；" + hint
        return {"ok": False, "error": full,
                "items": [_item("巡检失败原因", STATUS_BAD, full)] + list(manual)}

    if not checker:
        return with_error(f"未知组件类型 {t}")
    try:
        res = checker(entry)
        res["items"] = list(res.get("items") or []) + manual
        if not res.get("ok") and res.get("error"):
            msg = _friendly_error(res["error"])
            err_low = str(res.get("error")).lower()
            hint = _cluster_service_hint(entry)
            if hint and ("refused" in err_low or "unreachable" in err_low or "不可达" in err_low
                         or "failed to establish" in err_low):
                msg = msg + "；" + hint
            res["items"] = [_item("巡检失败原因", STATUS_BAD, msg)] + res["items"]
        return res
    except Exception as e:
        return with_error(f"{type(e).__name__}: {e}")


def component_overall_status(check_result):
    """组件整体状态：检查失败=异常；检查项有「警告」=警告；否则正常。"""
    if not check_result.get("ok"):
        return STATUS_BAD
    for it in check_result.get("items") or []:
        if it.get("status") == STATUS_BAD:
            return STATUS_BAD
    for it in check_result.get("items") or []:
        if it.get("status") == STATUS_WARN:
            return STATUS_WARN
    return STATUS_OK


# ---------- K8S：集群节点 Ready + 工作负载 ----------
def check_k8s_cluster(kubeconfig_content, watch_namespaces=None):
    """返回 {"ok": bool, "error": str,
       "nodes": {"total":N,"ready":N,"items":[{name,ready,cpu,memory}]},
       "workloads": {"total":N,"not_ready":N,"items":[{kind,namespace,name,desired,ready}]}}
    watch_namespaces: None=全部命名空间；list=仅这些命名空间。"""
    out = {"ok": False, "error": "", "nodes": None, "workloads": None}
    if not kubeconfig_content:
        out["error"] = "kubeconfig 为空"
        return out
    try:
        from kubernetes import client as k8s_client
        from kubernetes.config import load_kube_config
        from kubernetes.client import CustomObjectsApi, AppsV1Api
    except ImportError:
        out["error"] = "kubernetes 模块未安装"
        return out
    path = None
    try:
        fd, path = tempfile.mkstemp(suffix=".kubeconfig", prefix="ioc_comp_")
        os.write(fd, kubeconfig_content.encode("utf-8"))
        os.close(fd)
        load_kube_config(config_file=path)
        v1 = k8s_client.CoreV1Api()
        # 节点
        nodes = []
        try:
            for n in (v1.list_node().items or []):
                ready = False
                for c in (n.status.conditions or []):
                    if (c.type or "") == "Ready":
                        ready = (c.status or "").lower() == "true"
                alloc = getattr(n.status, "allocatable", None) or {}
                nodes.append({
                    "name": n.metadata.name,
                    "ready": ready,
                    "roles": ",".join([k.replace("node-role.kubernetes.io/", "")
                                       for k in (n.metadata.labels or {}) if k.startswith("node-role.kubernetes.io/")]) or "worker",
                })
        except Exception as e:
            out["error"] = f"节点列表获取失败: {e}"
            return out
        ready_n = sum(1 for n in nodes if n["ready"])
        out["nodes"] = {
            "total": len(nodes), "ready": ready_n, "items": nodes,
            "all_ready": ready_n == len(nodes) and len(nodes) > 0,
        }
        # 工作负载
        apps = AppsV1Api()
        not_ready = []
        total = 0
        def scan(kind, fetch):
            nonlocal total
            objs = []
            if watch_namespaces is None:
                try:
                    objs = fetch()
                except Exception as e:
                    return
            else:
                for ns in watch_namespaces:
                    try:
                        objs.extend(fetch(namespace=ns))
                    except Exception:
                        continue
            for o in objs:
                total += 1
                st = getattr(o, "status", None)
                spec = getattr(o, "spec", None)
                desired = getattr(st, "replicas", None) if st else None
                if desired is None:
                    desired = getattr(spec, "replicas", None) if spec else None
                ready_r = getattr(st, "ready_replicas", None) if st else None
                kind_name = {"D": "Deployment", "S": "StatefulSet", "A": "DaemonSet"}[kind]
                if kind_name == "DaemonSet":
                    desired = getattr(st, "desired_number_scheduled", None) if st else None
                    ready_r = getattr(st, "number_ready", None) if st else None
                if desired is not None and (ready_r or 0) < desired:
                    not_ready.append({
                        "kind": kind_name,
                        "namespace": o.metadata.namespace,
                        "name": o.metadata.name,
                        "desired": desired, "ready": ready_r or 0,
                    })
        scan("D", lambda **kw: apps.list_deployment_for_all_namespaces(**kw) if not kw else apps.list_namespaced_deployment(**kw))
        scan("S", lambda **kw: apps.list_stateful_set_for_all_namespaces(**kw) if not kw else apps.list_namespaced_stateful_set(**kw))
        scan("A", lambda **kw: apps.list_daemon_set_for_all_namespaces(**kw) if not kw else apps.list_namespaced_daemon_set(**kw))
        out["workloads"] = {"total": total, "not_ready": len(not_ready), "items": not_ready}
        out["ok"] = True
        return out
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        return out
    finally:
        if path and os.path.exists(path):
            try:
                os.unlink(path)
            except Exception:
                pass


def check_components_parallel(entries, max_workers=8):
    """并发巡检组件列表，返回 [{entry, check, status}]"""
    results = []
    def _one(entry):
        r = check_component(entry)
        return {"entry": entry, "check": r, "status": component_overall_status(r)}
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = {ex.submit(_one, e): e for e in entries}
        for fut in futs:
            try:
                results.append(fut.result())
            except Exception as e:
                results.append({"entry": futs[fut],
                                "check": {"ok": False, "error": str(e), "items": []},
                                "status": STATUS_BAD})
    return results
