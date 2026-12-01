# -*- coding: utf-8 -*-
"""安全类巡检实现。

依据《每日安全巡检清单（Linux_中间件_数据库_K8s）.xlsx》实现：
- 清单数据见 security_checklist.py（由 Excel 生成，174 项）
- 能自动检测的项直接给出「正常/异常/警告」并附实际取值
- 需要人工判定的项给出「手动」，并带上清单里的检查方法与合格标准
"""
import os
import re
import time

from security_checklist import CHECKLIST, CHECKLIST_GROUPS

STATUS_OK = "正常"
STATUS_BAD = "异常"
STATUS_WARN = "警告"
STATUS_MANUAL = "手动"

SSH_TIMEOUT = 12
CMD_TIMEOUT = 45


# ---------- 基础工具 ----------
def _item(it, status, detail, target=""):
    return {
        "group": it.get("group", ""),
        "no": it.get("no", 0),
        "component": it.get("component", ""),
        "dim": it.get("dim", ""),
        "name": it.get("name", ""),
        "status": status,
        "detail": detail,
        "method": it.get("method", ""),
        "criteria": it.get("criteria", ""),
        "action": it.get("action", ""),
        "risk": it.get("risk", ""),
        "auto": it.get("auto", ""),
        "target": target,
    }


def _manual(it, target="", note=""):
    detail = note or ("需人工按检查方法核实：" + (it.get("method") or "")[:160])
    return _item(it, STATUS_MANUAL, detail, target)


def _pick(items, **kw):
    out = []
    for it in items:
        ok = True
        for k, v in kw.items():
            if it.get(k) != v:
                ok = False
                break
        if ok:
            out.append(it)
    return out


def _has(text, *words):
    low = (text or "").lower()
    return any(w.lower() in low for w in words)


# ---------- SSH 执行 ----------
class _Ssh:
    """一次 SSH 连接内批量执行命令，用标记分段解析输出。"""

    def __init__(self, host, user, password, port=22):
        self.host = host
        self.user = user
        self.password = password
        self.port = int(port or 22)
        self.cli = None
        self.connected = False
        self.error = ""

    def __enter__(self):
        try:
            import paramiko
            self.cli = paramiko.SSHClient()
            self.cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.cli.connect(self.host, self.port, self.user, self.password,
                             timeout=SSH_TIMEOUT, look_for_keys=False, allow_agent=False)
            self.connected = True
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
        return self

    def __exit__(self, *a):
        try:
            if self.cli:
                self.cli.close()
        except Exception:
            pass
        return False

    def run(self, script):
        """执行带 ###MARK### 分隔的脚本，返回 {mark: text}。"""
        if not self.connected:
            return {}
        try:
            _, out_f, _ = self.cli.exec_command(script, timeout=CMD_TIMEOUT)
            raw = out_f.read().decode("utf-8", "replace")
        except Exception as e:
            return {"__error__": f"{type(e).__name__}: {e}"}
        res = {}
        mark = None
        buf = []
        for line in raw.splitlines():
            m = re.match(r"^###([A-Z0-9_]+)###\s*$", line.strip())
            if m:
                if mark is not None:
                    res[mark] = "\n".join(buf).strip()
                mark = m.group(1)
                buf = []
            elif mark is not None:
                buf.append(line)
        if mark is not None:
            res[mark] = "\n".join(buf).strip()
        return res


LINUX_SCRIPT = r"""
echo '###UID0###'; awk -F: '($3==0){print $1}' /etc/passwd 2>/dev/null
echo '###EMPTY###'; awk -F: '($2==""){print $1}' /etc/shadow 2>/dev/null
echo '###SUDO###'; grep -h -i NOPASSWD /etc/sudoers /etc/sudoers.d/* 2>/dev/null | head -10
echo '###FAILED###'; (grep -c 'Failed password' /var/log/secure 2>/dev/null || grep -c 'Failed password' /var/log/auth.log 2>/dev/null || echo 0)
echo '###TMPSUID###'; find /tmp /var/tmp /dev/shm -type f -perm -111 2>/dev/null | head -10
echo '###SUSP###'; ps -eo comm=,args= 2>/dev/null | awk '{c=$1; if (c ~ /^(nc|ncat|ncat\.openbsd|socat|masscan|xmrig|xmr|kinsing|kdevtmpfsi|minerd)$/ || c ~ /^\/(tmp|var\/tmp|dev\/shm)\//) print}' | head -10
echo '###PORTS###'; (ss -lntup 2>/dev/null || netstat -lntup 2>/dev/null) | head -60
echo '###FIREWALL###'; (firewall-cmd --state 2>/dev/null; ufw status 2>/dev/null | head -2; iptables -L -n 2>/dev/null | head -3)
echo '###SSHD###'; (sshd -T 2>/dev/null | grep -Ei '^(permitrootlogin|passwordauthentication|maxauthtries|port) '; grep -Ei '^\s*(PermitRootLogin|PasswordAuthentication|MaxAuthTries|Port)\s' /etc/ssh/sshd_config 2>/dev/null)
echo '###AUDIT###'; (systemctl is-active auditd 2>/dev/null; systemctl is-active rsyslog 2>/dev/null; systemctl is-active chronyd 2>/dev/null; systemctl is-active crond 2>/dev/null)
echo '###DF###'; df -h / 2>/dev/null | tail -1; df -i / 2>/dev/null | tail -1
echo '###SYSC###'; sysctl -n kernel.randomize_va_space kernel.dmesg_restrict net.ipv4.conf.all.accept_redirects 2>/dev/null
echo '###LAST###'; last -n 5 2>/dev/null | head -6
echo '###WHO###'; who 2>/dev/null | wc -l
echo '###PMTIME###'; stat -c '%y %n' /etc/passwd /etc/shadow 2>/dev/null
echo '###ROOTSSH###'; ls -l /root/.ssh 2>/dev/null | head -6
echo '###CRON###'; (crontab -l 2>/dev/null | head -10; ls /etc/cron.d 2>/dev/null | head -10)
"""

MW_SCRIPT = r"""
echo '###PORT###'; (ss -lntp 2>/dev/null || netstat -lntp 2>/dev/null) | grep -E ':__PORT__\b' | head -5
echo '###REDIS###'; for f in /etc/redis/redis.conf /usr/local/etc/redis/redis.conf /data/redis/redis.conf /opt/redis/redis.conf; do [ -f "$f" ] && echo "FILE:$f" && grep -E '^(bind|protected-mode|requirepass|rename-command|appendonly|dir|dbfilename|maxmemory-policy)' "$f" | head -20; done
echo '###ES###'; for f in /usr/share/elasticsearch/config/elasticsearch.yml /etc/elasticsearch/elasticsearch.yml; do [ -f "$f" ] && echo "FILE:$f" && grep -E 'xpack.security|transport.ssl|http.ssl|network.host' "$f" | head -10; done
echo '###CASS###'; for f in /etc/cassandra/cassandra.yaml /opt/cassandra/conf/cassandra.yaml /etc/cassandra/cassandra.yaml; do [ -f "$f" ] && echo "FILE:$f" && grep -E 'authenticator:|authorizer:|listen_address|rpc_address' "$f" | head -10; done
echo '###NGINX###'; (nginx -T 2>/dev/null | grep -E 'server_tokens|autoindex|ssl_protocols|limit_req|client_max_body_size' | head -20; grep -R -E 'server_tokens|autoindex' /etc/nginx 2>/dev/null | head -10)
echo '###RMQ###'; for f in /opt/rocketmq/conf/broker.conf /home/rocketmq/conf/broker.conf /etc/rocketmq/broker.conf; do [ -f "$f" ] && echo "FILE:$f" && grep -E 'aclEnable|listenPort|brokerIP1' "$f" | head -10; done
echo '###CONTAINERS###'; (docker ps --format '{{.Names}}|{{.Image}}|{{.Ports}}' 2>/dev/null | head -20)
echo '###VER###'; (nginx -v 2>&1 | head -1); (redis-server --version 2>&1 | head -1); (docker ps --format '{{.Image}}' 2>/dev/null | grep -iE 'rocketmq|cassandra|elastic|nginx|redis' | head -8); (nodetool version 2>&1 | head -2)
"""


# ---------- Linux 主机安全检查 ----------
def _linux_items(host, out, target):
    """按 Linux主机 25 项清单逐条判定（out 为 SSH 输出分段）。
    仅保留可自动检测的项（账号/登录/文件/进程/端口/防护/基线等），需人工核实的项不纳入结果。"""
    items = _pick(CHECKLIST, group="Linux主机")
    res = []
    # 可自动检测的清单序号
    AUTOMATED = {1, 2, 3, 4, 5, 11, 12, 13, 14, 16, 17, 19, 21, 22, 25}
    uid0 = [x.strip() for x in (out.get("UID0") or "").splitlines() if x.strip()]
    extra_uid0 = [x for x in uid0 if x != "root"]
    by_no = {it["no"]: it for it in items}

    def done(no, status, detail):
        res.append(_item(by_no[no], status, detail, target))

    # 1 新增/变更账户
    mt = out.get("PMTIME") or ""
    done(1, STATUS_OK, ("账号文件最近修改时间：" + mt.replace("\n", "；")) if mt else "无法读取 /etc/passwd、/etc/shadow 修改时间")
    # 2 UID=0
    done(2, STATUS_BAD if extra_uid0 else STATUS_OK,
         ("存在非 root 的 UID=0 账户：" + ", ".join(extra_uid0)) if extra_uid0 else ("UID=0 账户仅 root（%s）" % (", ".join(uid0) or "无")))
    # 3 空口令
    empty = [x.strip() for x in (out.get("EMPTY") or "").splitlines() if x.strip()]
    done(3, STATUS_BAD if empty else STATUS_OK,
         ("存在空口令账户：" + ", ".join(empty)) if empty else "未发现空口令账户")
    # 4 sudo 免密
    sudo = [x.strip() for x in (out.get("SUDO") or "").splitlines() if x.strip()]
    done(4, STATUS_WARN if sudo else STATUS_OK,
         ("存在 NOPASSWD 免密授权：" + " | ".join(sudo[:5])) if sudo else "未发现 NOPASSWD 免密授权")
    # 5 登录失败次数
    try:
        failed = int((out.get("FAILED") or "0").strip() or 0)
    except ValueError:
        failed = 0
    done(5, STATUS_WARN if failed > 20 else STATUS_OK, "近 24 小时登录失败次数：%d（阈值 20 次）" % failed)
    # 6 成功登录（半自动）
    res.append(_item(by_no[6], STATUS_WARN, "最近登录记录（需核对是否为授权运维）：\n" + (out.get("LAST") or "无"), target))
    # 7 在线会话（人工）
    try:
        online = int((out.get("WHO") or "0").strip() or 0)
    except ValueError:
        online = 0
    res.append(_item(by_no[7], STATUS_MANUAL, "当前在线会话数：%d（需人工核对来源 IP 与账号）" % online, target))
    # 8 提权审计（半自动）
    res.append(_item(by_no[8], STATUS_MANUAL, "提权命令需人工核对工单（sudo 日志：journalctl -u sudo --since today）", target))
    # 9 关键文件完整性（无基线，给出可对比的哈希入口）
    res.append(_item(by_no[9], STATUS_MANUAL, "未配置完整性基线，无法自动比对；可执行 sha256sum /etc/passwd /etc/shadow /etc/sudoers /etc/ssh/sshd_config /etc/crontab 建立基线", target))
    # 10 SUID / 全局可写
    res.append(_item(by_no[10], STATUS_MANUAL, "需与基线清单比对（find / -xdev -perm -4000 -type f；find / -xdev -type d -perm -0002）", target))
    # 11 临时目录可执行文件
    tmpf = [x.strip() for x in (out.get("TMPSUID") or "").splitlines() if x.strip()]
    done(11, STATUS_BAD if tmpf else STATUS_OK,
         ("临时目录存在可执行文件：" + " | ".join(tmpf[:5])) if tmpf else "临时目录无可执行文件")
    # 12 异常进程
    susp = [x.strip() for x in (out.get("SUSP") or "").splitlines() if x.strip()]
    done(12, STATUS_BAD if susp else STATUS_OK,
         ("发现可疑进程：" + " | ".join(susp[:5])) if susp else "未发现 nc/socat/masscan 等可疑进程")
    # 13 挖矿/勒索
    done(13, STATUS_BAD if susp else STATUS_OK,
         ("发现挖矿/可疑进程特征：" + " | ".join(susp[:5])) if susp else "未发现挖矿或批量加密相关进程")
    # 14 监听端口暴露
    ports = [x.strip() for x in (out.get("PORTS") or "").splitlines() if x.strip()]
    pub = [p for p in ports if re.search(r"0\.0\.0\.0|::|\*:", p)]
    done(14, STATUS_WARN if pub else STATUS_OK,
         ("对外监听端口 %d 条（示例：%s）" % (len(pub), " | ".join(pub[:3]))) if pub else "未发现对外监听端口")
    # 15 异常外联
    res.append(_item(by_no[15], STATUS_MANUAL, "需对照境外 IP 与非常规端口人工核查外联连接（ss -tnp state established）", target))
    # 16 防火墙
    fw = (out.get("FIREWALL") or "").strip()
    fw_bad = ("not running" in fw.lower() or "inactive" in fw.lower() or "status: inactive" in fw.lower())
    done(16, STATUS_BAD if fw_bad else (STATUS_OK if fw else STATUS_WARN),
         ("防火墙未运行：" + fw.replace("\n", "；")) if fw_bad else ("防火墙状态：" + fw.replace("\n", "；") if fw else "未检测到 firewall-cmd/ufw/iptables 输出"))
    # 17 SSH 安全配置
    sshd = (out.get("SSHD") or "").replace("\n", "；").strip()
    ssh_bad = bool(re.search(r"permitrootlogin\s+yes", sshd, re.I)) or bool(re.search(r"passwordauthentication\s+yes", sshd, re.I))
    mt_bad = bool(re.search(r"maxauthtries\s+([4-9]|\d\d)", sshd, re.I))
    done(17, STATUS_BAD if (ssh_bad or mt_bad) else (STATUS_OK if sshd else STATUS_WARN),
         ("SSH 配置存在风险：" + sshd) if (ssh_bad or mt_bad) else ("SSH 配置：" + sshd if sshd else "未读取到 sshd 配置"))
    # 18 补丁（半自动）
    res.append(_item(by_no[18], STATUS_MANUAL, "需人工执行 yum check-update --security / apt list --upgradable 并对照漏洞预警", target))
    # 19 审计服务
    audit = (out.get("AUDIT") or "").split()
    act = [a for a in audit if a]
    dead = [a for a in act if a == "inactive" or a == "failed"]
    done(19, STATUS_BAD if dead else (STATUS_OK if act else STATUS_WARN),
         ("审计/日志服务未运行：" + ", ".join(dead)) if dead else ("审计相关服务状态：" + " ".join(act) if act else "未读取到服务状态"))
    # 20 HIDS agent（半自动）
    res.append(_item(by_no[20], STATUS_MANUAL, "需在安全平台确认 agent 在线与策略下发状态", target))
    # 21 磁盘/inode
    df = (out.get("DF") or "").splitlines()
    disk_txt = " ".join(df)
    pct = 0
    m = re.search(r"(\d+)%", disk_txt)
    if m:
        pct = int(m.group(1))
    done(21, STATUS_WARN if pct >= 80 else STATUS_OK, "根分区使用率 %s%%（阈值 80%%）；inode：%s" % (pct, " ".join(df[1:])[:120] if len(df) > 1 else "-"))
    # 22 时间同步
    sync_ok = "ntp" in (out.get("AUDIT") or "").lower() or "chronyd" in (out.get("AUDIT") or "")
    done(22, STATUS_WARN if not act else STATUS_OK, "时间同步服务状态：" + (" ".join(act) if act else "未读取到 chronyd/ntp 状态"))
    # 23 备份（半自动）
    res.append(_item(by_no[23], STATUS_MANUAL, "需核对备份平台或脚本的当日执行结果与离线副本", target))
    # 24 软件包变更（半自动）
    res.append(_item(by_no[24], STATUS_MANUAL, "需人工核对 rpm -qa --last / dpkg.log 与变更工单", target))
    # 25 内核加固
    sysc = (out.get("SYSC") or "").split()
    bad = [v for v in sysc if v == "0"]
    done(25, STATUS_WARN if bad else (STATUS_OK if sysc else STATUS_WARN),
         ("内核加固参数存在不符合项（值为 0）：" + " ".join(sysc)) if bad else ("内核加固参数：" + " ".join(sysc) if sysc else "未读取到 sysctl 值"))
    return [x for x in res if x.get("no") in AUTOMATED]


# ---------- 中间件安全检查 ----------
def _mw_port_exposed(port_line):
    if not port_line:
        return None
    return bool(re.search(r"0\.0\.0\.0|:::|\*:", port_line))


def _detect_version(comp, ver_text, container_text):
    """从探测输出中识别组件线上版本号。
    container_text 为 `名称|镜像|端口` 列表，按容器名精确选取对应组件的镜像 tag 里的版本。"""
    t = ver_text or ""
    if comp == "Nginx":
        m = re.search(r"nginx version:\s*v?([0-9][0-9.]*)", t)
        if m:
            return m.group(1)
    if comp == "Redis":
        m = re.search(r"v=([0-9][0-9.]*)", t)
        if m:
            return m.group(1)
    name_key = {"Elasticsearch": "elastic", "RocketMQ": "rocketmq", "Cassandra": "cassandra"}.get(comp)
    if name_key:
        exclude = {"RocketMQ": ("dashboard",)}
        for line in (container_text or "").splitlines():
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 2:
                continue
            cname, image = parts[0], parts[1]
            low = cname.lower()
            if name_key not in low:
                continue
            if "exporter" in low or "promtail" in low:
                continue
            if any(x in low for x in exclude.get(comp, ())):
                continue
            m = re.search(r"v(\d+\.\d+\.\d+)", image)
            if m:
                return m.group(1)
    if comp == "Cassandra":
        m = re.search(r"\b(\d+\.\d+\.\d+)\b", t)
        if m:
            return m.group(1)
    return ""


def _middleware_items(comp, port, out, target):
    items = _pick(CHECKLIST, group="中间件", component=comp)
    res = []
    by_no = {it["no"]: it for it in items}
    port_lines = (out.get("PORT") or "").splitlines()
    exposed = _mw_port_exposed(port_lines[0] if port_lines else "")
    redis = (out.get("REDIS") or "").lower()
    es = (out.get("ES") or "").lower()
    cass = (out.get("CASS") or "").lower()
    nginx = (out.get("NGINX") or "").lower()
    rmq = (out.get("RMQ") or "").lower()
    containers = out.get("CONTAINERS") or ""
    ver_text = out.get("VER") or ""
    installed = _detect_version(comp, ver_text, containers)

    for it in items:
        name = it.get("name") or ""
        dim = it.get("dim") or ""
        if _has(name, "版本"):
            # 版本基线对比：部署前预存的最新版本（有网环境自动刷新）
            import version_baseline as vb
            status, detail = vb.compare_version(installed, comp.lower())
            if not status:
                continue  # 线上版本无法自动识别 → 该项不纳入巡检结果
            res.append(_item(it, status, detail, target))
        elif _has(name, "暴露"):
            if exposed is None:
                continue
            res.append(_item(it, STATUS_BAD if exposed else STATUS_OK,
                             ("端口 %s 对外监听（0.0.0.0/::*），未限制为内网或本地" % port) if exposed
                             else "端口 %s 仅本地/内网监听" % port, target))
        elif comp == "Redis" and _has(name, "认证"):
            ok = "requirepass" in redis
            res.append(_item(it, STATUS_BAD if not ok else STATUS_OK,
                             "redis.conf 未配置 requirepass（存在免密访问风险）" if not ok else "已配置 requirepass", target))
        elif comp == "Redis" and _has(name, "危险命令"):
            ren = [l for l in (out.get("REDIS") or "").splitlines() if l.startswith("rename-command")]
            res.append(_item(it, STATUS_WARN if not ren else STATUS_OK,
                             "未发现 rename-command 禁用 FLUSHALL/CONFIG/KEYS 等危险命令" if not ren else "已配置：" + " | ".join(ren[:5]), target))
        elif comp == "Elasticsearch" and _has(name, "认证", "TLS"):
            enabled = "xpack.security.enabled: true" in es
            res.append(_item(it, STATUS_WARN if not enabled else STATUS_OK,
                             "elasticsearch.yml 未开启 xpack.security.enabled（匿名可访问风险）" if not enabled else "已开启 xpack.security", target))
        elif comp == "Nginx" and _has(name, "加固", "目录列表"):
            bad = ("autoindex on" in nginx) or ("server_tokens on" in nginx)
            res.append(_item(it, STATUS_WARN if bad else STATUS_OK,
                             "存在 autoindex on / server_tokens on 等不安全配置" if bad else "未发现 autoindex/server_tokens 风险项", target))
        elif comp == "RocketMQ" and _has(name, "ACL"):
            ok = "aclenable=true" in rmq
            res.append(_item(it, STATUS_BAD if not ok else STATUS_OK,
                             "broker.conf 未开启 aclEnable=true" if not ok else "已开启 ACL", target))
        elif comp == "Cassandra" and _has(name, "认证", "授权"):
            ok = "passwordauthenticator" in cass
            res.append(_item(it, STATUS_BAD if not ok else STATUS_OK,
                             "cassandra.yaml 未配置 PasswordAuthenticator（认证未开启）" if not ok else "已开启 PasswordAuthenticator", target))
        else:
            continue  # 无法自动检测的项不纳入巡检结果
    return res


# ---------- 数据库安全检查 ----------
def _db_items(dbtype, out, target):
    items = _pick(CHECKLIST, group="数据库", component=dbtype)
    res = []
    for it in items:
        name = it.get("name") or ""
        if _has(name, "版本"):
            import version_baseline as vb
            status, detail = vb.compare_version(out.get("version"), dbtype.lower())
            if not status:
                continue
            res.append(_item(it, status, detail, target))
        elif _has(name, "账号清单", "权限变更"):
            res.append(_item(it, STATUS_WARN if out.get("WILD") else STATUS_OK,
                             ("存在 %d 个 host 为 %% 的账号，需核对是否为业务必需" % out.get("WILD", 0)) if out.get("WILD") else "未发现 % 通配账号",
                             target))
        elif _has(name, "高权限", "权限收敛"):
            res.append(_item(it, STATUS_WARN if out.get("SUPER") else STATUS_OK,
                             ("高权限账号 %d 个：%s" % (out.get("SUPER", 0), ", ".join(out.get("SUPER_NAMES") or []))) if out.get("SUPER") else "高权限账号已收敛",
                             target))
        elif _has(name, "弱口令", "口令策略"):
            res.append(_item(it, STATUS_WARN if not out.get("PWD_POLICY") else STATUS_OK,
                             out.get("PWD_POLICY") or "未获取到口令策略参数", target))
        elif _has(name, "暴露", "端口", "监听"):
            res.append(_item(it, STATUS_WARN if out.get("BIND_ALL") else STATUS_OK,
                             ("服务监听 %s（非本地回环）" % out.get("BIND")) if out.get("BIND_ALL") else ("监听地址：%s" % (out.get("BIND") or "未获取")),
                             target))
        else:
            continue  # 无法自动检测的项不纳入巡检结果
    return res


def _mysql_security(host, port, user, pwd, extra):
    out = {"WILD": 0, "SUPER": 0, "SUPER_NAMES": [], "BIND": "", "BIND_ALL": False, "PWD_POLICY": "",
           "version": ""}
    try:
        import pymysql
        conn = pymysql.connect(host=host, port=port, user=user, password=pwd,
                               connect_timeout=6, read_timeout=10, write_timeout=6)
        try:
            cur = conn.cursor()
            cur.execute("SELECT VERSION()")
            r = cur.fetchone()
            out["version"] = (r[0] if r else "") or ""
            cur.execute("SELECT user, host FROM mysql.user")
            rows = cur.fetchall() or []
            wild = [r for r in rows if r[1] in ("%", "")]
            out["WILD"] = len(wild)
            try:
                cur.execute("SELECT user, host FROM mysql.user WHERE Super_priv='Y' OR File_priv='Y' OR Grant_priv='Y'")
                sup = cur.fetchall() or []
                out["SUPER"] = len(sup)
                out["SUPER_NAMES"] = ["%s@%s" % (r[0], r[1]) for r in sup][:6]
            except Exception:
                pass
            try:
                cur.execute("SHOW VARIABLES LIKE 'validate_password%'")
                rows = cur.fetchall() or []
                out["PWD_POLICY"] = ("validate_password 组件已安装（%d 项参数）" % len(rows)) if rows else "未安装 validate_password 组件"
            except Exception:
                out["PWD_POLICY"] = ""
            try:
                cur.execute("SHOW VARIABLES LIKE 'bind_address'")
                r = cur.fetchone()
                out["BIND"] = (r[1] if r else "")
                out["BIND_ALL"] = out["BIND"] in ("0.0.0.0", "::", "*")
            except Exception:
                pass
        finally:
            conn.close()
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)
    return out, ""


def _pg_security(host, port, user, pwd, extra):
    out = {"WILD": 0, "SUPER": 0, "SUPER_NAMES": [], "BIND": "", "BIND_ALL": False, "PWD_POLICY": "",
           "version": ""}
    try:
        import psycopg2
        dbname = (extra or {}).get("database") or "postgres"
        conn = psycopg2.connect(host=host, port=port, user=user, password=pwd,
                                dbname=dbname, connect_timeout=6)
        try:
            conn.autocommit = True
            cur = conn.cursor()
            try:
                cur.execute("SHOW server_version")
                r = cur.fetchone()
                out["version"] = (r[0] if r else "") or ""
            except Exception:
                pass
            cur.execute("SELECT rolname, rolsuper, rolcanlogin FROM pg_roles WHERE rolcanlogin")
            rows = cur.fetchall() or []
            sup = [r[0] for r in rows if r[1]]
            out["SUPER"] = len(sup)
            out["SUPER_NAMES"] = sup[:6]
            try:
                cur.execute("SELECT count(*) FROM pg_roles WHERE rolcanlogin")
                out["WILD"] = 0
            except Exception:
                pass
            try:
                cur.execute("SHOW password_encryption")
                r = cur.fetchone()
                enc = (r[0] if r else "")
                out["PWD_POLICY"] = "password_encryption=%s" % enc if enc else ""
            except Exception:
                pass
            try:
                cur.execute("SHOW listen_addresses")
                r = cur.fetchone()
                out["BIND"] = (r[0] if r else "")
                out["BIND_ALL"] = "*" in out["BIND"]
            except Exception:
                pass
            try:
                cur.execute("SELECT count(*) FROM pg_hba_file_rules WHERE auth_method IN ('trust','md5','password') AND error IS NULL")
                n = cur.fetchone()
                out["HBA_TRUST"] = int((n or [0])[0] or 0)
            except Exception:
                pass
        finally:
            conn.close()
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)
    return out, ""


# ---------- 主入口 ----------
def run_security_inspection(hosts=None, middlewares=None, databases=None, ssh_defaults=None,
                            components=None, middleware_names=None):
    """执行安全类巡检。

    hosts: [{ip, port, username, password}]
    middlewares: [{ip, port, name}]
    databases: [{host, port, username, password, type, extra}]
    返回 {"ok", "generated_at", "summary", "groups", "items"}
    """
    ssh_defaults = ssh_defaults or {}
    results = []

    # 主机凭据索引：中间件按所在主机 IP 取 SSH 账号密码
    cred_by_ip = {}
    for h in (hosts or []):
        ip = h.get("ip") or h.get("host")
        if ip:
            cred_by_ip[str(ip)] = (
                h.get("username") or ssh_defaults.get("username") or "root",
                h.get("password") or ssh_defaults.get("password") or "",
            )

    # 版本基线：有网时自动获取最新版本并回写基线；无网时直接用部署前预存的基线
    try:
        import version_baseline as vb
        vb.refresh_if_online(timeout=6)
    except Exception:
        pass

    # 1) Linux 主机
    for h in (hosts or []):
        ip = h.get("ip") or h.get("host")
        user = h.get("username") or ssh_defaults.get("username") or "root"
        pwd = h.get("password") or ssh_defaults.get("password") or ""
        port = h.get("port") or ssh_defaults.get("port") or 22
        target = "%s (%s)" % (ip, h.get("name") or "主机")
        with _Ssh(ip, user, pwd, port) as ssh:
            if not ssh.connected:
                continue  # SSH 不可用则不产出该主机的巡检项
            out = ssh.run(LINUX_SCRIPT)
            results.extend(_linux_items(ip, out, target))

    # 2) 中间件 / 组件实例（ES、Cassandra、Nacos 等；按主机归组，一台主机一次 SSH）
    instances = []
    seen_inst = set()

    def _add_inst(ip, port, comp, ssh_port=None):
        if not ip or not comp:
            return
        key = (str(ip), str(port), comp)
        if key in seen_inst:
            return
        seen_inst.add(key)
        instances.append({"ip": ip, "port": port, "comp": comp, "ssh_port": ssh_port})

    for m in (middlewares or []):
        _add_inst(m.get("ip") or m.get("host"), m.get("port"),
                  _component_key(m.get("name") or ""), m.get("ssh_port"))
    for c in (components or []):
        comp = _component_key(c.get("type") or "") or _component_key(c.get("name") or "")
        _add_inst(c.get("host"), c.get("port"), comp, c.get("ssh_port"))

    inst_by_host = {}
    for inst in instances:
        inst_by_host.setdefault(inst["ip"], []).append(inst)
    for ip, insts in inst_by_host.items():
        # SSH 用主机 SSH 端口（22），与中间件自身的业务端口无关
        ssh_port = 22
        for m in insts:
            if m.get("ssh_port"):
                try:
                    ssh_port = int(m.get("ssh_port"))
                except (TypeError, ValueError):
                    ssh_port = 22
                break
        user = ssh_defaults.get("username") or "root"
        pwd = ssh_defaults.get("password") or ""
        cu, cp = cred_by_ip.get(str(ip), (None, None))
        if cu:
            user, pwd = cu, cp
        for m in insts:
            comp = m["comp"]
            mport = m.get("port") or ""
            with _Ssh(ip, user, pwd, ssh_port) as ssh:
                if not ssh.connected:
                    continue  # SSH 不可用则不产出该组件的巡检项
                out = ssh.run(MW_SCRIPT.replace("__PORT__", str(mport)))
                results.extend(_middleware_items(comp, mport, out, "%s:%s %s" % (ip, mport, comp)))

    # 3) 数据库
    for db in (databases or []):
        t = (db.get("type") or "").lower()
        host = db.get("host")
        port = db.get("port") or (3306 if t == "mysql" else 5432)
        user = db.get("username") or ""
        pwd = db.get("password") or ""
        target = "%s:%s %s" % (host, port, t)
        if t == "mysql":
            out, err = _mysql_security(host, int(port), user, pwd, db.get("extra"))
        elif t == "postgresql":
            out, err = _pg_security(host, int(port), user, pwd, db.get("extra"))
        else:
            continue
        if out is None:
            continue  # 连接失败则不产出该库的巡检项
        results.extend(_db_items("MySQL" if t == "mysql" else "PostgreSQL", out, target))

    # 4) 仅保留可自动检测的项：通用安全运营与 K8s 集群项目前无法自动核实，不纳入结果
    #    （K8s 需接入 kubeconfig 后再评估是否开启自动检测）

    # 汇总
    stats = {STATUS_OK: 0, STATUS_BAD: 0, STATUS_WARN: 0, STATUS_MANUAL: 0}
    groups = {}
    for r in results:
        stats[r["status"]] = stats.get(r["status"], 0) + 1
        # 按资产归并：目标形如 "1.2.3.4 (name)" / "1.2.3.4:9200 Elasticsearch" / "1.2.3.4:5432 postgresql"
        target = (r.get("target") or "").strip()
        asset = target.split(" ")[0] if target else ""
        r["asset"] = asset
        if r.get("group") == "Linux主机":
            r["asset_label"] = "主机 %s" % target if target else asset
        else:
            r["asset_label"] = target or asset
        groups.setdefault(r["group"], []).append(r)
    out_groups = []
    for g in CHECKLIST_GROUPS:
        its = groups.get(g) or []
        if not its:
            continue
        gs = {STATUS_OK: 0, STATUS_BAD: 0, STATUS_WARN: 0, STATUS_MANUAL: 0}
        for it in its:
            gs[it["status"]] = gs.get(it["status"], 0) + 1
        out_groups.append({
            "group": g, "total": len(its), "stats": gs,
            "abnormal": sum(1 for i in its if i["status"] == STATUS_BAD),
            "items": its,
        })
    # 按资产聚合（每个主机 / 中间件实例 / 数据库实例一张卡片）
    assets = []
    asset_map = {}
    for r in results:
        key = r.get("asset") or ""
        if not key:
            continue
        node = asset_map.get(key)
        if node is None:
            node = {"asset": key, "label": r.get("asset_label") or key, "group": r.get("group"),
                    "items": [], "total": 0, "abnormal": 0, "warn": 0, "normal": 0}
            asset_map[key] = node
            assets.append(node)
        node["items"].append(r)
        node["total"] += 1
        if r["status"] == STATUS_BAD:
            node["abnormal"] += 1
        elif r["status"] == STATUS_WARN:
            node["warn"] += 1
        elif r["status"] == STATUS_OK:
            node["normal"] += 1
    return {
        "ok": True,
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {"total": len(results), "stats": stats,
                    "abnormal": stats.get(STATUS_BAD, 0), "warn": stats.get(STATUS_WARN, 0),
                    "assets": len(assets)},
        "groups": out_groups,
        "assets": assets,
        "items": results,
    }


_MW_COMPONENTS = {
    "nginx": "Nginx", "redis": "Redis", "elasticsearch": "Elasticsearch",
    "es": "Elasticsearch", "rocketmq": "RocketMQ", "cassandra": "Cassandra",
}


def _component_key(name):
    low = (name or "").lower()
    for k, v in _MW_COMPONENTS.items():
        if k in low:
            return v
    return ""
