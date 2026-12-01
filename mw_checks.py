# -*- coding: utf-8 -*-
"""按《中间件巡检表》实现的中间件自动化巡检项。

覆盖 9 类中间件：Redis / Nacos / Kafka / XXL-JOB / EMQX / RabbitMQ / Nginx / Traefik / Flink。
原则：能通过命令或接口自动取数并按阈值判定的项才实现（自动化）；
依赖业务基线、需人工判断处置的项不实现（仍可在清单里查看，但不计入自动巡检）。

执行通道：
  1) 集群内中间件（K8s Pod）→ 通过 k8s_exec 在容器内执行客户端命令；
  2) 集群外/进程方式部署 → 直连协议（HTTP/RESP）或 SSH 到节点执行命令。
"""
import json
import re

STATUS_OK = "正常"
STATUS_BAD = "异常"
STATUS_WARN = "警告"
STATUS_MANUAL = "手动"


def _item(name, status, detail=""):
    return {"name": name, "status": status, "detail": detail or ""}


def _ex(entry):
    import k8s_exec
    return k8s_exec.Executor(entry)


def _parse_info(text):
    out = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        out[k.strip()] = v.strip()
    return out


def _num(v, default=0.0):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return default


def _int(v, default=0):
    try:
        return int(float(str(v).strip()))
    except (TypeError, ValueError):
        return default


def _pct(used, total):
    if not total:
        return None
    return round(100.0 * used / total, 1)


def _level(pct, warn, bad):
    """按 Excel 阈值判定：正常 < warn < bad 为异常。"""
    if pct is None:
        return STATUS_OK
    if pct >= bad:
        return STATUS_BAD
    if pct >= warn:
        return STATUS_WARN
    return STATUS_OK


def _resp(host, port, *parts, password=None, timeout=6):
    from component_checks import _resp_command
    return _resp_command(host, port, *parts, password=password, timeout=timeout)


def _http(url, timeout=6, headers=None, method="GET", data=None):
    from component_checks import _http_json
    return _http_json(url, timeout=timeout, headers=headers, method=method, data=data)


def _shell(entry, cmd, timeout=30, allow_ssh=True):
    """在集群内 Pod（或回退 SSH）执行 shell 命令。"""
    return _ex(entry).run(cmd, shell=True, timeout=timeout, allow_ssh=allow_ssh)


def _df_usage(entry, paths="/data /var/lib /opt /"):
    """取磁盘使用率（百分比）。"""
    ok, out = _shell(entry, "df -P %s 2>/dev/null | tail -n +2" % paths, timeout=20)
    if not ok or not out.strip():
        return None, ""
    worst, worst_line = None, ""
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 6:
            continue
        try:
            use = int(parts[4].rstrip("%"))
        except (TypeError, ValueError):
            continue
        if worst is None or use > worst:
            worst, worst_line = use, line.strip()
    return worst, worst_line


def _log_scan(entry, patterns, paths="/var/log /opt /data /logs"):
    """在容器/主机的 *.log 文件中扫描异常关键字，返回命中文件数与样例。"""
    ok, out = _shell(entry,
                     "find %s -maxdepth 4 -name '*.log' 2>/dev/null | head -30 | "
                     "xargs -r grep -lEi '%s' 2>/dev/null | head -5" % (paths, patterns), timeout=25)
    if not ok or not out.strip():
        return 0, ""
    files = [x for x in out.splitlines() if x.strip()]
    return len(files), "; ".join(files[:3])


# ================= Redis =================
def _redis_cli(entry, *args, timeout=20):
    """执行 redis-cli：优先在 Redis Pod 内执行（集群内服务），否则直连 RESP。"""
    pwd = entry.get("password") or ""
    argv = ["redis-cli", "-h", "127.0.0.1", "-p", str(entry.get("port") or 6379), "--no-auth-warning"]
    if pwd:
        argv += ["-a", pwd]
    argv += [str(a) for a in args]
    ex = _ex(entry)
    ok, out = ex.run(argv, shell=False, timeout=timeout, allow_ssh=False)
    if ok and (out or "").strip():
        return True, out
    try:
        return True, _resp(entry.get("host"), int(entry.get("port") or 6379), *[str(a) for a in args],
                           password=pwd)
    except Exception as e:
        return False, str(e)[:160]


def check_redis_auto(entry):
    """Redis 自动化巡检（对照《中间件巡检表》Redis 1~17 项）。"""
    items = []
    host, port = entry.get("host"), int(entry.get("port") or 6379)
    pwd = entry.get("password") or ""

    # 1 服务存活与响应
    ok, out = _redis_cli(entry, "PING", timeout=10)
    if not ok:
        return {"ok": False, "error": "Redis 连接失败: %s" % out, "items": items}
    pong = "PONG" in (out or "").upper()
    items.append(_item("服务存活与响应", STATUS_OK if pong else STATUS_BAD,
                       "PING -> %s" % ("PONG" if pong else (out or "").strip()[:40])))

    # 2 主从复制状态与延迟
    ok, raw = _redis_cli(entry, "INFO", "replication")
    repl = _parse_info(raw)
    role = (repl.get("role") or "").lower()
    if role == "master":
        n_slaves = _int(repl.get("connected_slaves"))
        states = []
        for i in range(n_slaves):
            s = repl.get("slave%d" % i) or ""
            st = next((p.split("=")[1] for p in s.split(",") if p.startswith("state=")), "")
            lag = next((p.split("=")[1] for p in s.split(",") if p.startswith("lag=")), "?")
            states.append("%s(%s,lag=%s)" % (st or "?", repl.get("slave%d" % i, "").split(",")[0], lag))
        bad = any("online" not in s.lower() for s in states)
        st = STATUS_OK
        if bad:
            st = STATUS_WARN
        elif n_slaves == 0:
            st = STATUS_WARN
        items.append(_item("主从复制状态与延迟", st,
                           "role=master，从库 %d 个：%s%s"
                           % (n_slaves, "; ".join(states) or "无",
                              "（无从库：若为哨兵模式请核对哨兵节点与副本数）" if not n_slaves else "")))
    elif role == "slave":
        link = (repl.get("master_link_status") or "").lower()
        lag_s = _num(repl.get("master_last_io_seconds_ago"), -1)
        status = STATUS_OK if link == "up" else STATUS_BAD
        if status == STATUS_OK and lag_s >= 10:
            status = STATUS_WARN
        items.append(_item("主从复制状态与延迟", status,
                           "role=slave，master=%s:%s，link=%s，复制延迟 %ss"
                           % (repl.get("master_host"), repl.get("master_port"), link or "未知",
                              repl.get("master_last_io_seconds_ago"))))
    else:
        items.append(_item("主从复制状态与延迟", STATUS_MANUAL,
                           "未识别主从角色（role=%s，可能为 Cluster/Sentinel 节点）" % (role or "未知")))

    # 3/4 内存使用率与碎片率
    ok, raw = _redis_cli(entry, "INFO", "memory")
    mem = _parse_info(raw)
    used = _num(mem.get("used_memory"))
    maxmem = _num(mem.get("maxmemory"))
    ratio = _num(mem.get("mem_fragmentation_ratio"))
    pct = _pct(used, maxmem)
    if maxmem:
        items.append(_item("内存使用率", _level(pct, 70, 80),
                           "used %dMB / maxmemory %dMB（%s%%，阈值 70%% 预警 80%% 异常）"
                           % (used / 1048576, maxmem / 1048576, pct)))
    else:
        items.append(_item("内存使用率", STATUS_BAD,
                           "未设置 maxmemory（%dMB 已用），无内存上限保护" % (used / 1048576)))
    if ratio:
        st = STATUS_OK
        if ratio < 1:
            st = STATUS_BAD
        elif ratio > 2:
            st = STATUS_BAD
        elif ratio > 1.5:
            st = STATUS_WARN
        items.append(_item("内存碎片率", st,
                           "mem_fragmentation_ratio=%.2f（1.0~1.5 正常，>2 需处理，<1 已用 swap）" % ratio))

    # 5 Key 数量与过期策略
    ok, dbsize = _redis_cli(entry, "DBSIZE")
    ok2, raw = _redis_cli(entry, "INFO", "keyspace")
    ks = _parse_info(raw)
    ok3, raw = _redis_cli(entry, "INFO", "stats")
    stats = _parse_info(raw)
    evicted = _int(stats.get("evicted_keys"))
    expired = _int(stats.get("expired_keys"))
    keys_total = expires_total = 0
    for _k, _v in ks.items():
        if not _k.startswith("db"):
            continue
        fmap = {}
        for field in _v.split(","):
            if "=" in field:
                fk, fv = field.split("=", 1)
                fmap[fk.strip()] = fv.strip()
        keys_total += _int(fmap.get("keys"))
        expires_total += _int(fmap.get("expires"))
    no_ttl = max(0, keys_total - expires_total)
    items.append(_item("Key 数量与过期策略",
                       STATUS_WARN if evicted else STATUS_OK,
                       "keyspace 共 %d 个 key（当前库 dbsize=%s），其中无 TTL %d 个；累计 evicted=%d、expired=%d"
                       % (keys_total, (dbsize or "").strip() or "-", no_ttl, evicted, expired)))

    # 6 连接数与阻塞连接
    ok, raw = _redis_cli(entry, "INFO", "clients")
    cli = _parse_info(raw)
    conn = _int(cli.get("connected_clients"))
    blocked = _int(cli.get("blocked_clients"))
    rejected = _int(stats.get("rejected_connections"))
    maxc = 0
    okc, rawc = _redis_cli(entry, "CONFIG", "GET", "maxclients")
    if okc and rawc:
        vals = [x for x in rawc.splitlines() if x.strip()]
        maxc = _int(vals[-1]) if len(vals) >= 2 else 0
    cpct = _pct(conn, maxc)
    st = STATUS_OK if rejected == 0 else STATUS_WARN
    if cpct is not None and cpct >= 100:
        st = STATUS_BAD
    elif cpct is not None and cpct >= 70:
        st = STATUS_WARN
    items.append(_item("连接数与阻塞连接", st,
                       "已连接 %d（maxclients %s，占用 %s%%），阻塞 %d，累计拒绝 %d"
                       % (conn, maxc or "-", cpct if cpct is not None else "-", blocked, rejected)))

    # 7 缓存命中率
    hits = _int(stats.get("keyspace_hits"))
    misses = _int(stats.get("keyspace_misses"))
    if hits + misses > 0:
        rate = round(100.0 * hits / (hits + misses), 2)
        st = STATUS_OK if rate >= 90 else (STATUS_WARN if rate >= 80 else STATUS_BAD)
        items.append(_item("缓存命中率", st, "命中率 %.2f%%（阈值 90%% 正常 / 80%% 预警）" % rate))
    else:
        items.append(_item("缓存命中率", STATUS_MANUAL, "无 keyspace 命中统计"))

    # 8 慢查询与危险命令
    ok, raw = _redis_cli(entry, "SLOWLOG", "GET", "10")
    danger = []
    slowest = 0.0
    for line in (raw or "").splitlines():
        low = line.lower()
        if any(k in low for k in ("keys *", "hgetall", "smembers", "zrange", "keys*")):
            danger.append(line.strip()[:60])
        m = re.search(r"(\d+(?:\.\d+)?)\s*$", line)
    ok2, slen = _redis_cli(entry, "SLOWLOG", "LEN")
    slen_v = _int((slen or "0").strip().splitlines()[-1] if (slen or "").strip() else 0)
    if danger:
        items.append(_item("慢查询", STATUS_BAD,
                           "SLOWLOG 中存在危险命令（KEYS */HGETALL 等）%d 条" % len(danger)))
    elif slen_v > 100:
        items.append(_item("慢查询", STATUS_WARN, "SLOWLOG 条数 %d（阈值 100）" % slen_v))
    else:
        items.append(_item("慢查询", STATUS_OK, "SLOWLOG 条数 %d，无危险命令" % slen_v))

    # 9/10 RDB 与 AOF 持久化
    ok, raw = _redis_cli(entry, "INFO", "persistence")
    per = _parse_info(raw)
    rdb_status = (per.get("rdb_last_bgsave_status") or "unknown").lower()
    in_progress = per.get("rdb_bgsave_in_progress") or "0"
    last_save = _int(per.get("rdb_last_save_time"))
    age_h = 0
    if last_save:
        import time
        age_h = round((time.time() - last_save) / 3600.0, 1)
    st = STATUS_OK if rdb_status == "ok" else STATUS_BAD
    if in_progress not in ("0", ""):
        st = STATUS_WARN
    if age_h and age_h > 24:
        st = STATUS_WARN
    items.append(_item("RDB 持久化状态", st,
                       "rdb_last_bgsave_status=%s，距上次保存 %.1fh，bgsave 进行中=%s"
                       % (rdb_status, age_h, in_progress)))
    aof_enabled = per.get("aof_enabled") or "0"
    if aof_enabled == "1":
        bg = (per.get("aof_last_bgrewrite_status") or "unknown").lower()
        wr = (per.get("aof_last_write_status") or "unknown").lower()
        size = _num(per.get("aof_current_size"))
        st = STATUS_OK if (bg == "ok" and wr == "ok") else STATUS_BAD
        items.append(_item("AOF 持久化状态", st,
                           "aof_enabled=1，bgrewrite=%s，write=%s，AOF 大小 %.1fMB"
                           % (bg, wr, size / 1048576)))
    else:
        items.append(_item("AOF 持久化状态", STATUS_WARN, "AOF 未开启（aof_enabled=0）"))

    # 12 集群/哨兵状态
    ok, raw = _redis_cli(entry, "CLUSTER", "INFO")
    cinfo = _parse_info(raw)
    if cinfo.get("cluster_state"):
        state = cinfo.get("cluster_state")
        assigned = _int(cinfo.get("cluster_slots_assigned"))
        nodes = _int(cinfo.get("cluster_known_nodes"))
        st = STATUS_OK if state == "ok" and assigned >= 16384 else STATUS_BAD
        items.append(_item("集群与哨兵状态", st,
                           "cluster_state=%s，已分配槽位 %d/16384，节点 %d 个"
                           % (state, assigned, nodes)))
    else:
        sent = (entry.get("extra") or {}).get("sentinel_addr") or ""
        if sent:
            items.append(_item("集群与哨兵状态", STATUS_MANUAL, "Sentinel 地址 %s 需人工确认" % sent))
        else:
            items.append(_item("集群与哨兵状态", STATUS_OK, "非 Cluster 模式（无哨兵配置）"))

    # 13 CPU 与线程负载
    ok, raw = _redis_cli(entry, "INFO", "cpu")
    cpu = _parse_info(raw)
    ops = _int(stats.get("instantaneous_ops_per_sec"))
    items.append(_item("CPU 与线程负载", STATUS_OK,
                       "instantaneous_ops_per_sec=%s；累计 CPU 时间 系统 %s 秒 / 用户态 %s 秒（瞬时占用见主机资源巡检）"
                       % (ops, cpu.get("used_cpu_sys", "-"), cpu.get("used_cpu_user", "-"))))

    # 14 网络与吞吐
    in_b = _num(stats.get("total_net_input_bytes"))
    out_b = _num(stats.get("total_net_output_bytes"))
    items.append(_item("网络与吞吐", STATUS_OK,
                       "累计入 %.1fMB / 出 %.1fMB，当前 %s ops/s" % (in_b / 1048576, out_b / 1048576, ops)))

    # 15 访问控制与危险命令
    ok, raw = _redis_cli(entry, "CONFIG", "GET", "requirepass")
    has_pwd = bool(raw and len([x for x in raw.splitlines() if x.strip()]) >= 2
                   and raw.splitlines()[-1].strip())
    ok2, raw2 = _redis_cli(entry, "CONFIG", "GET", "protected-mode")
    pm = (raw2 or "").splitlines()[-1].strip() if ok2 and raw2 else ""
    ok3, raw3 = _redis_cli(entry, "CONFIG", "GET", "rename-command")
    renamed = (raw3 or "").lower()
    st = STATUS_OK
    notes = []
    if not has_pwd:
        st = STATUS_BAD
        notes.append("未设置 requirepass")
    if pm and pm.lower() != "yes":
        st = STATUS_WARN if st != STATUS_BAD else st
        notes.append("protected-mode=%s" % pm)
    missing = [c for c in ("flushall", "config", "keys") if c not in renamed]
    if missing:
        st = STATUS_WARN if st != STATUS_BAD else st
        notes.append("未重命名危险命令: %s" % ",".join(missing))
    items.append(_item("访问控制与危险命令", st,
                       ("；".join(notes) if notes else "requirepass 已设置、protected-mode=yes、危险命令已重命名")))

    # 16 磁盘空间与日志
    used_pct, df_line = _df_usage(entry)
    n_log, log_files = _log_scan(entry, "error|warning|fork|oom", "/var/log /data /opt")
    st = _level(used_pct, 70, 80)
    if n_log:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("磁盘空间与日志", st,
                       "磁盘使用率 %s%%（%s）；命中异常日志文件 %d 个 %s"
                       % (used_pct if used_pct is not None else "-", df_line[:60] or "-", n_log,
                          ("| " + log_files[:80]) if log_files else "")))

    # 17 版本与配置基线
    ok, raw = _redis_cli(entry, "INFO", "server")
    srv = _parse_info(raw)
    ver = srv.get("redis_version") or "-"
    ok2, raw2 = _redis_cli(entry, "CONFIG", "GET", "maxmemory-policy")
    pol = raw2.splitlines()[-1].strip() if ok2 and raw2 else ""
    ok3, raw3 = _redis_cli(entry, "CONFIG", "GET", "appendonly")
    aof = raw3.splitlines()[-1].strip() if ok3 and raw3 else ""
    items.append(_item("版本与配置基线一致性", STATUS_OK,
                       "redis_version=%s，maxmemory-policy=%s，appendonly=%s"
                       % (ver, pol or "-", aof or "-")))
    return {"ok": True, "error": "", "items": items}


# ================= Nacos =================
def _nacos_base(entry):
    extra = entry.get("extra") or {}
    port = entry.get("port") or 8848
    return extra.get("service_host") and int(port) or int(port)


def _nacos_curl(entry, path, timeout=8):
    """在 Nacos Pod 内用 curl 调接口；Pod 内不可用时回退巡检机直连。"""
    port = entry.get("port") or 8848
    cmd = "curl -s -m %d '%s'" % (timeout, path)
    ok, out = _shell(entry, cmd, timeout=timeout + 6, allow_ssh=False)
    if ok and out.strip():
        return True, out
    return _http("http://%s:%s%s" % (entry.get("host"), port, path), timeout=timeout)


def _nacos_login(entry):
    """登录 Nacos 取 accessToken；返回 (ok, qs, body)。"""
    user, pwd = entry.get("username") or "", entry.get("password") or ""
    port = entry.get("port") or 8848
    if not user:
        return True, "", {}
    data = "username=%s&password=%s" % (user, pwd)
    cmd = ("curl -s -m 8 -X POST 'http://127.0.0.1:%s/nacos/v1/auth/login' -d '%s'"
           % (port, data))
    ok, out = _shell(entry, cmd, timeout=14, allow_ssh=False)
    if not ok or not out.strip():
        try:
            code, body = _http("http://%s:%s/nacos/v1/auth/login" % (entry.get("host"), port),
                               timeout=8, method="POST", data={"username": user, "password": pwd})
            out = body
            ok = True
        except Exception as e:
            return False, "", {"error": str(e)[:120]}
    try:
        js = json.loads(out)
    except Exception:
        return False, "", {"error": (out or "")[:120]}
    token = js.get("accessToken") or ""
    if not token:
        return False, "", {"error": (js.get("message") or js.get("msg") or "登录失败")[:120]}
    return True, "accessToken=%s&" % token, js


def check_nacos_auto(entry):
    """Nacos 自动化巡检（对照《中间件巡检表》Nacos 18~27 项）。"""
    items = []
    ok, qs, _js = _nacos_login(entry)
    if not ok:
        return {"ok": False, "error": "Nacos 登录失败: %s" % (_js.get("error") or ""), "items": items}

    # 18 服务端健康检查
    rd_ok = True
    codes = []
    for ep in ("readiness", "liveness"):
        ok2, out = _nacos_curl(entry, "/nacos/v1/console/health/%s%s" % (ep, qs))
        codes.append("%s=%s" % (ep, (out or "").strip()[:20] or "无响应"))
        if not ok2 or "UP" not in (out or "").upper():
            rd_ok = False
    items.append(_item("服务端健康检查", STATUS_OK if rd_ok else STATUS_BAD, "；".join(codes)))

    # 19 集群节点与选举状态
    ok2, out = _nacos_curl(entry, "/nacos/v1/ns/operator/metrics%s" % qs)
    status = "UP"
    detail = ""
    if ok2 and out.strip():
        try:
            m = json.loads(out)
            status = (m.get("status") or "UP").upper()
            detail = "节点状态 %s，注册服务 %s，订阅 %s" % (
                status, m.get("serviceCount"), m.get("subscribeCount") or m.get("clientCount") or "-")
        except Exception:
            detail = (out or "")[:120]
    else:
        detail = "metrics 接口不可达"
    raft = ""
    ok3, out3 = _nacos_curl(entry, "/nacos/v1/ns/raft/state%s" % qs)
    if ok3 and out3.strip():
        try:
            rs = json.loads(out3)
            raft = "，Raft leader=%s，term=%s" % (rs.get("leader"), rs.get("term"))
        except Exception:
            raft = "，Raft 状态: %s" % (out3 or "")[:60]
    items.append(_item("集群节点与选举状态", STATUS_OK if status == "UP" else STATUS_BAD,
                       detail + raft))

    # 20 服务注册实例与健康比例
    ok2, out = _nacos_curl(entry, "/nacos/v1/ns/catalog/services%s" % qs)
    svc_count = 0
    if ok2 and out.strip():
        try:
            js = json.loads(out)
            svc_count = js.get("count") or len(js.get("serviceList") or [])
        except Exception:
            svc_count = -1
    ok3, out3 = _nacos_curl(entry, "/nacos/v1/ns/instance/list?serviceName=nacos&groupName=DEFAULT_GROUP%s" % qs)
    healthy, total = 0, 0
    if ok3 and out3.strip():
        try:
            hosts = json.loads(out3).get("hosts") or []
            total = len(hosts)
            healthy = sum(1 for h in hosts if h.get("healthy") and h.get("enabled", True))
        except Exception:
            pass
    ratio = _pct(total - healthy, total) if total else None
    st = STATUS_OK if (ratio is None or ratio < 5) else STATUS_WARN
    items.append(_item("服务注册实例与健康比例", st,
                       "注册服务 %s 个；nacos 实例 %d 个，健康 %d 个，不健康占比 %s%%"
                       % (svc_count if svc_count >= 0 else "-", total, healthy,
                          ratio if ratio is not None else "-")))

    # 21 配置中心读取
    ok2, out = _nacos_curl(entry, "/nacos/v1/cs/configs?search=blur&dataId=&group=&pageNo=1&pageSize=20%s" % qs)
    cfg_cnt = 0
    if ok2 and out.strip():
        try:
            js = json.loads(out)
            cfg_cnt = js.get("totalCount") or len(js.get("pageItems") or [])
        except Exception:
            cfg_cnt = -1
    items.append(_item("配置中心推送与变更", STATUS_OK if ok2 else STATUS_WARN,
                       "配置项读取%s，共 %s 项（变更推送需结合业务侧确认）"
                       % ("成功" if ok2 else "失败", cfg_cnt if cfg_cnt >= 0 else "-")))

    # 22 JVM 堆与 GC
    ok2, out = _shell(entry,
                      "JPS=$(ls /proc | grep -E '^[0-9]+$' | while read p; do "
                      "tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null | grep -q java && echo $p; done | head -1); "
                      "if [ -n \"$JPS\" ]; then (jstat -gcutil $JPS 2>/dev/null || "
                      "/opt/bitnami/java/bin/jstat -gcutil $JPS 2>/dev/null) | tail -2; fi",
                      timeout=25, allow_ssh=False)
    gc_txt = ""
    if ok2 and out.strip():
        for line in out.splitlines():
            m = re.search(r"(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)"
                          r"\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)", line)
            if m:
                gc_txt = "GC 年轻代 %s%%、老年代 %s%%、FullGC %s 次" % (m.group(2), m.group(4), m.group(7))
                break
        if not gc_txt:
            gc_txt = (out or "").strip().splitlines()[-1][:80]
    items.append(_item("JVM 堆与 GC", STATUS_OK if gc_txt else STATUS_MANUAL,
                       gc_txt or "容器内未获取到 jstat 输出"))

    # 23 数据库连接池与慢 SQL
    ok2, out = _shell(entry,
                      "grep -hE 'db.url|db.pool|maximumPoolSize|minimumIdle|datasource' "
                      "/home/nacos/conf/application.properties /home/nacos/conf/*.properties 2>/dev/null | head -6",
                      timeout=20, allow_ssh=False)
    pool = (out or "").strip()
    if pool:
        items.append(_item("数据库连接池与慢 SQL", STATUS_OK,
                           "连接池配置: %s" % " | ".join(pool.splitlines())[:200]))
    else:
        items.append(_item("数据库连接池与慢 SQL", STATUS_MANUAL,
                           "未读取到 application.properties 连接池配置（需挂载配置或数据库权限）"))

    # 25 CPU、磁盘与日志
    used_pct, df_line = _df_usage(entry)
    n_log, log_files = _log_scan(entry, "error|exception|timeout", "/home/nacos/logs /var/log")
    load_txt = ""
    ok2, out = _shell(entry, "cat /proc/loadavg 2>/dev/null", timeout=10, allow_ssh=False)
    if ok2 and out.strip():
        load_txt = "load %s" % out.strip().split()[0]
    st = _level(used_pct, 70, 80)
    if n_log:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("CPU、磁盘与日志", st,
                       "磁盘使用率 %s%%；%s；命中异常日志文件 %d 个"
                       % (used_pct if used_pct is not None else "-", load_txt or "load -", n_log)))

    # 26 鉴权与默认口令
    ok2, out = _shell(entry,
                      "grep -hE 'nacos.core.auth.enabled|token.secret.key|nacos.core.auth.server.identity' "
                      "/home/nacos/conf/application.properties 2>/dev/null | head -5",
                      timeout=20, allow_ssh=False)
    auth_cfg = (out or "").strip()
    default_ok = False
    if entry.get("username") == "nacos" and (entry.get("password") or "") == "nacos":
        default_ok = True
    st = STATUS_OK
    notes = []
    if "auth.enabled=false" in auth_cfg.replace(" ", ""):
        st = STATUS_BAD
        notes.append("nacos.core.auth.enabled=false（未开启鉴权）")
    if default_ok:
        st = STATUS_BAD
        notes.append("仍使用默认口令 nacos/nacos")
    if not auth_cfg:
        notes.append("未读取到鉴权配置")
    items.append(_item("鉴权与默认口令", st,
                       "；".join(notes) if notes else (auth_cfg[:160] or "鉴权配置正常")))

    # 27 配置基线一致性
    ok2, out = _shell(entry,
                      "cat /home/nacos/conf/application.properties 2>/dev/null | grep -vE '^\\s*#|^\\s*$' "
                      "| md5sum | cut -d' ' -f1; ls /home/nacos/conf 2>/dev/null | tr '\\n' ' '",
                      timeout=20, allow_ssh=False)
    md5_line = (out or "").strip().splitlines()
    items.append(_item("配置基线一致性", STATUS_OK,
                       "配置指纹 %s；配置目录: %s"
                       % (md5_line[0][:12] if md5_line else "-",
                          (md5_line[1] if len(md5_line) > 1 else "-")[:100])))
    return {"ok": True, "error": "", "items": items}


# ================= Kafka =================
KAFKA_BIN = "/opt/bitnami/kafka/bin"
KAFKA_HOME = "/opt/bitnami/kafka"


def _kafka_bin_cmd(entry, script, args, timeout=40):
    """调用 Kafka CLI 工具类。

    bitnami 镜像的 kafka-*.sh 会启动 JMX agent 抢占 5555 端口导致失败，
    这里改为直接用 java -cp 调用 kafka-tools jar 里的 Command 类（类名从 jar 自动发现）。
    """
    key = {
        "kafka-topics.sh": "Topic",
        "kafka-consumer-groups.sh": "ConsumerGroup",
        "kafka-configs.sh": "Config",
        "kafka-acls.sh": "Acl",
        "kafka-broker-api-versions.sh": "BrokerApiVersions",
        "kafka-metadata-quorum.sh": "MetadataQuorum",
    }.get(script, "")
    if not key:
        cmd = "%s/%s %s 2>&1 | head -60" % (KAFKA_BIN, script, args)
        return _shell(entry, cmd, timeout=timeout, allow_ssh=False)
    cmd = ("CP=$(ls %s/libs/*.jar 2>/dev/null | tr '\\n' ':'); "
           "CLS=org.apache.kafka.tools.%sCommand; "
           "if ! /opt/bitnami/java/bin/java -cp \"$CP\" $CLS --help >/dev/null 2>&1; then "
           "for j in %s/libs/*.jar; do "
           "C=$(/opt/bitnami/java/bin/jar tf \"$j\" 2>/dev/null | "
           "grep -oE '(org/apache/kafka/tools|kafka/tools)/[A-Za-z]+Command.class' | "
           "sed 's#/#.#g;s#\\.class##' | grep -E '%s' | head -1); "
           "if [ -n \"$C\" ]; then CLS=$C; break; fi; done; fi; "
           "/opt/bitnami/java/bin/java -cp \"$CP\" $CLS %s 2>&1 | head -60"
           % (KAFKA_HOME, key, KAFKA_HOME, key, args))
    return _shell(entry, cmd, timeout=timeout, allow_ssh=False)


def check_kafka_auto(entry):
    """Kafka 自动化巡检（对照《中间件巡检表》Kafka 28~42 项）。"""
    items = []
    extra = entry.get("extra") or {}
    svc = extra.get("service_host") or ""
    port = entry.get("port") or 9092
    bootstrap = "%s:%s" % (svc or entry.get("host"), extra.get("service_port") or port)
    user = entry.get("username") or ""
    pwd = entry.get("password") or ""
    sasl = ""
    if user:
        sasl = " --command-config /tmp/ioc_kafka.properties"
        ok, _ = _shell(entry,
                       "printf 'security.protocol=SASL_PLAINTEXT\\nsasl.mechanism=PLAIN\\n"
                       "sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule "
                       "required username=\"%s\" password=\"%s\";\\n' > /tmp/ioc_kafka.properties && "
                       "chmod 600 /tmp/ioc_kafka.properties" % (user, pwd),
                       timeout=15, allow_ssh=False)
        if not ok:
            sasl = ""

    # 28 Broker 在线与注册
    ok, out = _kafka_bin_cmd(entry, "kafka-broker-api-versions.sh",
                             "--bootstrap-server %s%s" % (bootstrap, sasl))
    if ok and out.strip() and "Error" not in out.splitlines()[0]:
        ids = set(re.findall(r"\(id:\s*(\d+)", out))
        nodes = len(ids) if ids else len(set(re.findall(r"^(\S+):\d+", out, re.M)))
        items.append(_item("Broker 在线与注册", STATUS_OK if nodes else STATUS_BAD,
                           "可连通 broker %d 个" % nodes))
    else:
        items.append(_item("Broker 在线与注册", STATUS_BAD,
                           "kafka-broker-api-versions 连接失败: %s" % (out or "").strip().splitlines()[0][:120]
                           if (out or "").strip() else "无输出"))

    # 29/39 KRaft 元数据与 Controller 唯一性
    ok, out = _kafka_bin_cmd(entry, "kafka-metadata-quorum.sh",
                             "--bootstrap-server %s describe --status%s" % (bootstrap, sasl))
    leaders = 0
    quorum = ""
    if ok and out.strip():
        for line in out.splitlines():
            m = re.search(r"CurrentVoters.*", line)
            if "LeaderId" in line:
                lm = re.search(r"LeaderId:\s*(\d+)", line)
                if lm:
                    leaders = _int(lm.group(1), -1)
            if m:
                quorum = line.strip()[:120]
        items.append(_item("Controller 唯一性", STATUS_OK if leaders in (0, 1) else STATUS_BAD,
                           "ActiveControllerCount=%s；%s" % (leaders, quorum or "quorum 状态已读取")))
        items.append(_item("KRaft 元数据集群", STATUS_OK if "LeaderId" in out else STATUS_WARN,
                           quorum or (out or "").strip().splitlines()[0][:120] if out.strip() else "无输出"))
    else:
        items.append(_item("Controller 唯一性", STATUS_MANUAL, "kafka-metadata-quorum 无输出：%s" % (out or "")[:80]))
        items.append(_item("KRaft 元数据集群", STATUS_MANUAL, "无法读取 quorum 状态"))

    # 30 URP 与离线分区
    ok, out = _kafka_bin_cmd(entry, "kafka-topics.sh",
                             "--bootstrap-server %s --describe --under-replicated-partitions%s" % (bootstrap, sasl))
    urp = len([x for x in (out or "").splitlines()
               if x.strip() and not x.strip().lower().startswith("topic")])
    ok2, out2 = _kafka_bin_cmd(entry, "kafka-topics.sh",
                               "--bootstrap-server %s --describe --unavailable-partitions%s" % (bootstrap, sasl))
    offline = len([x for x in (out2 or "").splitlines()
                   if x.strip() and not x.strip().lower().startswith("topic")])
    st = STATUS_OK
    if offline:
        st = STATUS_BAD
    elif urp:
        st = STATUS_WARN
    items.append(_item("副本不同步与离线分区", st,
                       "URP 分区 %d 个，离线分区 %d 个" % (urp, offline)))

    # 31 Leader 与副本分布
    ok, out = _kafka_bin_cmd(entry, "kafka-topics.sh",
                             "--bootstrap-server %s --describe%s" % (bootstrap, sasl))
    leaders_by_broker = {}
    rf_bad = 0
    for line in (out or "").splitlines():
        m = re.search(r"Leader:\s*(\S+)", line)
        if m:
            leaders_by_broker[m.group(1)] = leaders_by_broker.get(m.group(1), 0) + 1
        m2 = re.search(r"Replicas:\s*(\S+)", line)
        if m2:
            rf = len([x for x in m2.group(1).split(",") if x and x != "-1"])
            if rf and rf < 2:
                rf_bad += 1
    if leaders_by_broker:
        vals = list(leaders_by_broker.values())
        dev = 0
        if len(vals) > 1 and max(vals):
            dev = round(100.0 * (max(vals) - min(vals)) / max(vals))
        st = STATUS_OK if dev < 10 else STATUS_WARN
        items.append(_item("分区 Leader 与副本分布", st,
                           "各 broker leader 数 %s，最大偏差 %d%%；副本因子<2 的 topic %d 个"
                           % (leaders_by_broker, dev, rf_bad)))
    else:
        items.append(_item("分区 Leader 与副本分布", STATUS_MANUAL, "未读取到 topic 描述"))

    # 32/33 消费组 Lag 与状态
    ok, out = _kafka_bin_cmd(entry, "kafka-consumer-groups.sh",
                             "--bootstrap-server %s --describe --all-groups%s" % (bootstrap, sasl))
    groups, max_lag, unstable = 0, 0, []
    if ok and out.strip():
        for line in out.splitlines():
            if not line.strip() or line.startswith("GROUP") or "GROUP" == line.split()[0:1]:
                if line.strip().startswith("GROUP"):
                    groups += 1
                continue
            parts = line.split()
            if len(parts) >= 6 and parts[-1].isdigit():
                lag = _int(parts[-1])
                max_lag = max(max_lag, lag)
                if parts[2] not in ("Stable", ""):
                    unstable.append("%s(%s)" % (parts[0], parts[2]))
    st = STATUS_OK
    if max_lag > 100000:
        st = STATUS_WARN
    if unstable:
        st = STATUS_WARN
    items.append(_item("消息堆积与消费 Lag", st,
                       "消费组 %d 个，最大 Lag %d" % (groups, max_lag)))
    items.append(_item("消费组状态与 Rebalance",
                       STATUS_WARN if unstable else STATUS_OK,
                       ("状态异常消费组: %s" % ", ".join(unstable[:5])) if unstable
                       else "消费组状态均为 Stable（%d 个）" % groups))

    # 34 磁盘使用与日志目录
    used_pct, df_line = _df_usage(entry, "/data/kafka-logs /var/lib/kafka /opt/kafka /")
    items.append(_item("磁盘使用与日志目录", _level(used_pct, 70, 75),
                       "磁盘使用率 %s%%（%s）" % (used_pct if used_pct is not None else "-",
                                              df_line[:70] or "-")))

    # 36 JVM 堆与 GC
    ok, out = _shell(entry,
                     "PID=$(for p in $(ls /proc | grep -E '^[0-9]+$'); do "
                     "c=$(tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null); "
                     "case \"$c\" in *java*kafka*) echo $p; break;; esac; done); "
                     "if [ -n \"$PID\" ]; then (/opt/bitnami/java/bin/jstat -gcutil $PID 2>/dev/null || "
                     "jstat -gcutil $PID 2>/dev/null) | tail -2; fi",
                     timeout=25, allow_ssh=False)
    gc_txt = ""
    if ok and out.strip():
        for line in out.splitlines():
            m = re.search(r"(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)"
                          r"\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)", line)
            if m:
                gc_txt = "堆 %s%%、老年代 %s%%、FullGC %s 次" % (m.group(3), m.group(4), m.group(7))
                break
    items.append(_item("JVM 堆与 GC", STATUS_OK if gc_txt else STATUS_MANUAL,
                       gc_txt or "未获取到 Kafka JVM GC 数据"))

    # 38 Topic 关键参数
    ok, out = _kafka_bin_cmd(entry, "kafka-topics.sh",
                             "--bootstrap-server %s --list%s" % (bootstrap, sasl))
    topics = [x.strip() for x in (out or "").splitlines()
              if x.strip() and not x.strip().lower().startswith("topic")]
    cfg_txt = ""
    if topics:
        ok2, out2 = _kafka_bin_cmd(entry, "kafka-configs.sh",
                                   "--bootstrap-server %s --describe --entity-type topics "
                                   "--entity-name %s%s" % (bootstrap, topics[0], sasl))
        if ok2 and out2.strip():
            cfg_txt = " ".join(x for x in out2.split() if "=" in x)[:180]
    items.append(_item("Topic 关键参数", STATUS_OK if topics else STATUS_MANUAL,
                       ("topic %d 个；样本 %s 配置: %s" % (len(topics), topics[0] if topics else "-", cfg_txt))
                       if topics else "未能读取 topic 列表"))

    # 40 服务日志与异常
    n_log, log_files = _log_scan(entry, "error|exception|fatal|outofmemory", "/opt/kafka/logs /var/log/kafka")
    items.append(_item("服务日志与异常", STATUS_WARN if n_log else STATUS_OK,
                       "命中异常日志文件 %d 个 %s" % (n_log, ("| " + log_files[:100]) if log_files else "")))

    # 41 访问控制与认证
    ok, out = _shell(entry,
                     "grep -hE '^listeners|^listener.security.protocol|^advertised.listeners' "
                     "/opt/bitnami/kafka/conf/server.properties /opt/bitnami/kafka/config/server.properties "
                     "/etc/kafka/server.properties 2>/dev/null | head -4", timeout=20, allow_ssh=False)
    listener = (out or "").strip()
    ok2, out2 = _kafka_bin_cmd(entry, "kafka-acls.sh", "--bootstrap-server %s --list%s" % (bootstrap, sasl))
    acl_cnt = len([x for x in (out2 or "").splitlines() if x.strip()])
    st = STATUS_OK
    if "PLAINTEXT" in listener and "SASL" not in listener.upper():
        st = STATUS_WARN
    items.append(_item("访问控制与认证", st,
                       "%s；ACL 条目 %d 个" % (listener.replace("\n", " ")[:150] or "未读取到 listener 配置",
                                             acl_cnt)))

    # 42 版本与集群配置一致性
    ok, out = _shell(entry,
                     "cat /opt/bitnami/kafka/kafka_VERSION 2>/dev/null; "
                     "grep -hE '^(log.dirs|num.partitions|default.replication.factor|log.retention|message.max.bytes)' "
                     "/opt/bitnami/kafka/conf/server.properties /opt/bitnami/kafka/config/server.properties "
                     "/etc/kafka/server.properties 2>/dev/null | head -6",
                     timeout=20, allow_ssh=False)
    ver_line = [x.strip() for x in (out or "").splitlines() if x.strip()]
    items.append(_item("版本与集群配置一致性", STATUS_OK,
                       "版本 %s；关键参数 %s" % (ver_line[0][:40] if ver_line else "-",
                                                " ".join(ver_line[1:])[:160] if len(ver_line) > 1 else "-")))
    return {"ok": True, "error": "", "items": items}


# ================= EMQX =================
def _emqx_ctl(entry, args, timeout=30):
    return _shell(entry, "emqx ctl %s 2>&1 | head -60" % args, timeout=timeout, allow_ssh=False)


def check_emqx_auto(entry):
    """EMQX 自动化巡检（对照《中间件巡检表》EMQX 52~65 项）。"""
    items = []
    # 52 节点运行状态
    ok, out = _emqx_ctl(entry, "status")
    if not ok or not out.strip():
        return {"ok": False, "error": "emqx ctl status 无输出: %s" % (out or "")[:120], "items": items}
    node_line = out.strip().splitlines()[0]
    running = "is started" in out or "started" in out.lower()
    items.append(_item("节点运行状态", STATUS_OK if running else STATUS_BAD, node_line[:150]))

    # 53 集群状态
    ok, out = _emqx_ctl(entry, "cluster status")
    stopped = []
    m = re.search(r"stopped_nodes\s*=>\s*\[([^\]]*)\]", out or "")
    if m and m.group(1).strip():
        stopped = [x.strip() for x in m.group(1).split(",") if x.strip()]
    rm = re.search(r"running_nodes\s*=>\s*\[([^\]]*)\]", out or "")
    running_n = len([x for x in (rm.group(1) if rm else "").split(",") if x.strip()])
    items.append(_item("集群状态", STATUS_OK if not stopped else STATUS_BAD,
                       "running 节点 %d 个%s" % (running_n,
                                                ("；异常节点: %s" % ", ".join(stopped[:3])) if stopped else "")))

    # 54/55/56 连接、会话、消息吞吐
    ok, out = _emqx_ctl(entry, "broker stats")
    stats = _parse_info(out)

    def _sv(key):
        v = stats.get(key + ".count")
        if v is None:
            v = stats.get(key)
        return _int(v)

    conn = _sv("connections")
    max_conn = 0
    ok_mc, out_mc = _shell(entry, "grep -hE '^\\s*max_connections' /opt/emqx/etc/emqx.conf 2>/dev/null | head -1",
                          timeout=15, allow_ssh=False)
    if ok_mc and out_mc.strip():
        m = re.search(r"(\d+)", out_mc)
        max_conn = _int(m.group(1)) if m else 0
    sessions = _sv("sessions")
    subs = _sv("subscriptions") or _sv("durable_subscriptions")
    retained = _sv("retained")
    sent = _sv("messages.sent")
    recv = _sv("messages.received")
    dropped = _sv("messages.dropped")
    rate = stats.get("messages.rate") or "-"
    cpct = _pct(conn, max_conn) if max_conn else None
    items.append(_item("连接数使用率", _level(cpct, 70, 90),
                       "连接 %d（上限 %s，占用 %s%%）" % (conn, max_conn or "-",
                                                  cpct if cpct is not None else "-")))
    items.append(_item("会话与订阅数量", STATUS_OK,
                       "会话 %d，订阅 %d，retained %d" % (sessions, subs, retained)))
    items.append(_item("消息吞吐与丢弃", STATUS_WARN if dropped else STATUS_OK,
                       "发送 %d / 接收 %d / 丢弃 %d，速率 %s" % (sent, recv, dropped, rate)))

    # 57 Erlang VM 内存与进程
    ok, out = _emqx_ctl(entry, "vm")
    vm = _parse_info(out)
    mem_total = _num(vm.get("total_memory") or vm.get("memory.total") or vm.get("total"))
    mem_used = _num(vm.get("used_memory") or vm.get("memory.used") or vm.get("used"))
    mpct = _pct(mem_used, mem_total) if mem_total else None
    vm_raw = " ".join((out or "").split())[:110]
    items.append(_item("Erlang VM 内存与进程", _level(mpct, 70, 85),
                       "内存 %s/%s（%s%%），进程数 %s%s"
                       % (vm.get("used_memory") or vm.get("memory.used") or "-",
                          vm.get("total_memory") or vm.get("memory.total") or "-",
                          mpct if mpct is not None else "-",
                          vm.get("process_count") or vm.get("processes") or "-",
                          ("；原始: " + vm_raw) if (vm_raw and mem_total == 0) else "")))

    # 58 CPU、网络与文件句柄
    ok, out = _shell(entry,
                     "echo LOAD=$(cat /proc/loadavg 2>/dev/null | cut -d' ' -f1); "
                     "echo FD=$(ls /proc/1/fd 2>/dev/null | wc -l); "
                     "grep -i 'max open files' /proc/1/limits 2>/dev/null",
                     timeout=15, allow_ssh=False)
    load = "-"
    fd = "-"
    lim = "-"
    for line in (out or "").splitlines():
        s = line.strip()
        if s.startswith("LOAD="):
            load = s[5:].strip()
        elif s.startswith("FD="):
            fd = s[3:].strip()
        elif "open files" in s.lower():
            lim = s
    items.append(_item("CPU、网络与文件句柄", STATUS_OK,
                       "load %s，句柄 %s（%s）" % (load, fd, lim)))

    # 59 认证与 ACL
    ok, out = _shell(entry,
                     "grep -hE 'allow_anonymous|authentication|authorization' "
                     "/opt/emqx/etc/emqx.conf /etc/emqx/emqx.conf 2>/dev/null | head -6",
                     timeout=20, allow_ssh=False)
    conf = (out or "").strip()
    st = STATUS_OK
    notes = []
    if "allow_anonymous = true" in conf.replace(" ", " ").replace("= ", "= "):
        if "allow_anonymous = true" in conf:
            st = STATUS_BAD
            notes.append("allow_anonymous=true（允许匿名连接）")
    if not conf:
        notes.append("未读取到 emqx.conf 认证配置")
    items.append(_item("认证与 ACL", st,
                       "；".join(notes) if notes else conf.replace("\n", " ")[:160]))

    # 60 监听端口
    ok, out = _emqx_ctl(entry, "listeners")
    listeners = [x.strip() for x in (out or "").splitlines() if x.strip()]
    not_running = [x for x in listeners if "running" not in x.lower()]
    items.append(_item("监听端口与 TLS 证书",
                       STATUS_OK if listeners and not not_running else (STATUS_WARN if listeners else STATUS_MANUAL),
                       ("监听 %d 项：%s" % (len(listeners), "; ".join(listeners[:6])))
                       if listeners else "未读取到监听列表"))

    # 61 桥接与规则引擎
    ok, out = _emqx_ctl(entry, "bridges list")
    bridges = [x for x in (out or "").splitlines() if x.strip()]
    ok2, out2 = _emqx_ctl(entry, "rules list")
    rules = [x for x in (out2 or "").splitlines() if x.strip()]
    items.append(_item("桥接、规则引擎与数据集成", STATUS_OK,
                       "bridge/connector %d 项，规则 %d 项" % (len(bridges), len(rules))))

    # 62 磁盘与数据目录
    used_pct, df_line = _df_usage(entry, "/var/lib/emqx /var/log/emqx /opt/emqx /")
    du = ""
    ok, out = _shell(entry, "du -sh /var/lib/emqx /var/log/emqx 2>/dev/null | tr '\\n' ' '",
                     timeout=20, allow_ssh=False)
    if ok and out.strip():
        du = out.strip()[:100]
    items.append(_item("磁盘与数据目录", _level(used_pct, 70, 80),
                       "磁盘使用率 %s%%；%s" % (used_pct if used_pct is not None else "-", du or "-")))

    # 63 日志异常
    n_log, log_files = _log_scan(entry, "error|crash|failed|oom", "/var/log/emqx /opt/emqx/log")
    items.append(_item("日志异常与告警", STATUS_WARN if n_log else STATUS_OK,
                       "命中异常日志文件 %d 个 %s" % (n_log, ("| " + log_files[:100]) if log_files else "")))

    # 64 License 与配额
    ok, out = _shell(entry,
                     "ls /opt/emqx/etc/*.lic /opt/emqx/etc/license* 2>/dev/null | head -3; "
                     "grep -hE 'quota|max_connections' /opt/emqx/etc/emqx.conf 2>/dev/null | head -3",
                     timeout=20, allow_ssh=False)
    lic = (out or "").strip()
    items.append(_item("License 与配额", STATUS_OK,
                       (lic.replace("\n", " | ")[:150] if lic
                        else "社区版（无 License 文件限制）；连接上限以 broker stats 为准")))

    # 65 版本与配置一致性
    ok, out = _shell(entry,
                     "md5sum /opt/emqx/etc/emqx.conf 2>/dev/null | cut -d' ' -f1; "
                     "grep -hE '^(node\\.name|cluster\\.|max_connections)' /opt/emqx/etc/emqx.conf 2>/dev/null | head -6",
                     timeout=20, allow_ssh=False)
    cfg = [x.strip() for x in (out or "").splitlines() if x.strip()]
    items.append(_item("版本与配置一致性", STATUS_OK,
                       "配置指纹 %s；%s" % (cfg[0][:12] if cfg else "-",
                                           " ".join(cfg[1:])[:160] if len(cfg) > 1 else "-")))
    return {"ok": True, "error": "", "items": items}


# ================= XXL-JOB =================
def _xxl_request(entry, path, data=None, cookie=""):
    """调用 XXL-JOB 控制台接口（优先 Pod 内 curl，回退直连）。"""
    extra = entry.get("extra") or {}
    admin = (extra.get("admin_url") or "http://%s:%s/xxl-job-admin" % (
        entry.get("host"), entry.get("port") or 8080)).rstrip("/")
    import urllib.parse
    body = urllib.parse.urlencode(data or {}).encode()
    cmd = ("curl -s -m 8 -X POST '%s%s' -H 'Content-Type: application/x-www-form-urlencoded' "
           "%s--data '%s'" % (admin, path, ("-b '%s' " % cookie) if cookie else "",
                             urllib.parse.urlencode(data or {})))
    ok, out = _shell(entry, cmd, timeout=16, allow_ssh=False)
    if ok and out.strip():
        return True, out
    try:
        import urllib.request
        req = urllib.request.Request(admin + path, data=body or None, method="POST")
        if cookie:
            req.add_header("Cookie", cookie)
        with urllib.request.urlopen(req, timeout=8) as resp:
            return True, resp.read().decode("utf-8", "replace")
    except Exception as e:
        return False, str(e)[:160]


def check_xxl_job_auto(entry):
    """XXL-JOB 自动化巡检（对照《中间件巡检表》XXL-JOB 43~51 项）。"""
    items = []
    extra = entry.get("extra") or {}
    admin = (extra.get("admin_url") or "http://%s:%s/xxl-job-admin" % (
        entry.get("host"), entry.get("port") or 8080)).rstrip("/")
    user = entry.get("username") or "admin"
    pwd = entry.get("password") or ""
    ok, out = _shell(entry,
                     "curl -s -m 8 -X POST '%s/login' -d 'userName=%s&password=%s'"
                     % (admin, user, pwd), timeout=16, allow_ssh=False)
    cookie = ""
    if ok and out.strip():
        try:
            js = json.loads(out)
            if js.get("code") != 200:
                return {"ok": False, "error": "XXL-JOB 登录失败: %s" % (js.get("msg") or "")[:120],
                        "items": items}
            cookie = "; ".join("%s=%s" % (k, v) for k, v in (js.get("cookies") or {}).items())
        except Exception:
            cookie = ""
    if not cookie:
        try:
            import urllib.request
            import urllib.parse
            req = urllib.request.Request(admin + "/login", method="POST",
                                         data=urllib.parse.urlencode({"userName": user, "password": pwd}).encode())
            with urllib.request.urlopen(req, timeout=8) as resp:
                js = json.loads(resp.read().decode("utf-8", "replace"))
            if js.get("code") != 200:
                return {"ok": False, "error": "XXL-JOB 登录失败: %s" % (js.get("msg") or "")[:120],
                        "items": items}
            cookie = "; ".join("%s=%s" % (k, v) for k, v in (js.get("cookies") or {}).items())
        except Exception as e:
            return {"ok": False, "error": "XXL-JOB 控制台不可达: %s" % str(e)[:120], "items": items}
    items.append(_item("控制台登录", STATUS_OK, "账号 %s 登录成功" % user))

    # 43 调度中心与执行器在线
    ok, out = _xxl_request(entry, "/jobgroup/pageList", {"start": 0, "length": 100}, cookie)
    groups = []
    if ok:
        try:
            groups = (json.loads(out).get("data") or [])
        except Exception:
            groups = []
    offline = [g.get("appName") for g in groups if not (g.get("registryList") or [])]
    items.append(_item("调度中心与执行器在线", STATUS_OK if not offline else STATUS_BAD,
                       "执行器组 %d 个%s" % (len(groups),
                                             ("；离线: %s" % ", ".join(map(str, offline))) if offline else "，注册均在线")))

    # 44/45/47 调度成功率、执行时长与触发延迟
    from datetime import timedelta
    now = datetime.now()
    fmt = "%Y-%m-%d %H:%M:%S"
    ok, out = _xxl_request(entry, "/joblog/pageList",
                            {"jobGroup": -1, "jobId": -1, "logStatus": -1,
                             "filterTime": "%s - %s" % ((now - timedelta(days=1)).strftime(fmt),
                                                      now.strftime(fmt)),
                             "start": 0, "length": 500}, cookie)
    logs = []
    if ok:
        try:
            logs = (json.loads(out).get("data") or [])
        except Exception:
            logs = []
    trigger_bad = [l for l in logs if _int(l.get("triggerCode")) not in (0, 200)]
    handle_bad = [l for l in logs if _int(l.get("handleCode")) not in (0, 200)]
    rate = round(100.0 * (len(logs) - len(handle_bad)) / len(logs), 2) if logs else None
    st = STATUS_OK
    if trigger_bad:
        st = STATUS_BAD
    elif rate is not None and rate < 99:
        st = STATUS_BAD
    items.append(_item("任务调度与执行成功率", st,
                       "近 24h 触发 %d 次（调度失败 %d），执行成功率 %s%%"
                       % (len(logs), len(trigger_bad), rate if rate is not None else "-")))
    durations = []
    lags = []
    for l in logs:
        try:
            ht = datetime.strptime(l.get("handleTime") or "", fmt)
            tt = datetime.strptime(l.get("triggerTime") or "", fmt)
            durations.append((ht - tt).total_seconds())
            lags.append((ht - tt).total_seconds())
        except Exception:
            continue
    if durations:
        durations.sort()
        p99 = durations[min(len(durations) - 1, int(len(durations) * 0.99))]
        avg = sum(durations) / len(durations)
        items.append(_item("触发延迟与任务积压", STATUS_OK if p99 < 60 else STATUS_WARN,
                           "触发→执行平均 %.1fs，P99 %.1fs（阈值 60s）" % (avg, p99)))
        items.append(_item("任务超时与阻塞", STATUS_OK if p99 < 300 else STATUS_WARN,
                           "执行时长 P99 %.1fs，无超时阈值配置时以 300s 参考" % p99))
    else:
        items.append(_item("触发延迟与任务积压", STATUS_MANUAL, "近 24h 无可解析的任务日志"))
        items.append(_item("任务超时与阻塞", STATUS_MANUAL, "无执行时长样本"))

    # 46 调度线程池
    ok, out = _xxl_request(entry, "/threadDump", {}, cookie)
    if ok and "busy" in out.lower():
        items.append(_item("调度线程池与执行线程", STATUS_OK, "线程监控接口可用"))
    else:
        items.append(_item("调度线程池与执行线程", STATUS_MANUAL, "线程监控接口不可用（需较新版本控制台）"))

    # 49 Cron 与任务配置
    ok, out = _xxl_request(entry, "/jobinfo", {"id": 0}, cookie)
    cron_txt = ""
    if ok and out.strip():
        cron_txt = (out or "").strip().splitlines()[0][:120]
    ok2, out2 = _xxl_request(entry, "/jobgroup/pageList", {"start": 0, "length": 100}, cookie)
    retry_missing = 0
    if ok2:
        try:
            for g in (json.loads(out2).get("data") or []):
                if not g.get("addressList") and not (g.get("registryList") or []):
                    retry_missing += 1
        except Exception:
            pass
    items.append(_item("Cron 表达式与任务配置", STATUS_OK if ok else STATUS_MANUAL,
                       "任务配置接口: %s" % (cron_txt or "可访问" if ok else "不可访问")))

    # 50 访问控制与账号
    default_pwd = (user == "admin" and (pwd == "admin" or pwd == "123456" or not pwd))
    token = ""
    ok, out = _shell(entry,
                     "grep -hE 'accessToken' /application.properties /home/*/application.properties "
                     "/opt/*/application.properties 2>/dev/null | head -2", timeout=15, allow_ssh=False)
    if ok and out.strip():
        token = out.strip().splitlines()[0][:120]
    items.append(_item("访问控制与账号", STATUS_BAD if default_pwd else STATUS_OK,
                       "默认口令未修改" if default_pwd else "账号为自定义口令；%s" % (token or "accessToken 未读取")))

    # 51 JVM、CPU 与磁盘
    ok, out = _shell(entry,
                     "PID=$(ls /proc | grep -E '^[0-9]+$' | while read p; do "
                     "tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null | grep -q java && echo $p; done | head -1); "
                     "if [ -n \"$PID\" ]; then (jstat -gcutil $PID 2>/dev/null) | tail -2; fi; "
                     "df -P / | tail -1; cat /proc/loadavg | cut -d' ' -f1",
                     timeout=25, allow_ssh=False)
    gc_txt = ""
    df_txt = ""
    load = "-"
    for line in (out or "").splitlines():
        s = line.strip()
        if re.match(r"^\d+(\.\d+)?\s+\d+", s):
            gc_txt = s[:100]
        elif s.startswith("/dev") or s.startswith("/") and " " in s and "%" in s:
            df_txt = s[:80]
        elif re.match(r"^[\d.]+$", s):
            load = s
    used_pct = None
    if df_txt:
        parts = df_txt.split()
        if len(parts) >= 5:
            used_pct = _int(parts[4].rstrip("%"))
    st = _level(used_pct, 70, 80)
    items.append(_item("JVM、CPU 与磁盘", st,
                       "%s；磁盘 %s；load %s" % (gc_txt or "GC 未读取", df_txt or "-", load)))
    return {"ok": True, "error": "", "items": items}


# ================= Nginx =================
def _nginx_find(entry, pattern):
    ok, out = _shell(entry, "find / -maxdepth 5 -name '%s' 2>/dev/null | head -3" % pattern,
                     timeout=25, allow_ssh=False)
    if ok and out.strip():
        return [x.strip() for x in out.splitlines() if x.strip()]
    return []


def check_nginx_auto(entry):
    """Nginx 自动化巡检（对照《中间件巡检表》Nginx 80~91 项）。"""
    items = []
    # 80 进程与监听端口
    ok, out = _shell(entry, "ps -eo pid,ppid,etimes,comm 2>/dev/null | grep -E 'nginx' | head -8; "
                            "cat /proc/net/tcp 2>/dev/null | awk 'NR>1{print $2}' | head -0",
                     timeout=20, allow_ssh=False)
    procs = [x for x in (out or "").splitlines() if "nginx" in x]
    workers = len([x for x in procs if "worker" in x or x.strip().endswith("nginx")])
    if not procs:
        return {"ok": False, "error": "容器内未发现 nginx 进程", "items": items}
    items.append(_item("进程与监听端口", STATUS_OK,
                       "nginx 进程 %d 个（含 master/worker），监听端口见 ss 输出" % len(procs)))

    # 81 配置语法与生效状态
    ok, out = _shell(entry, "nginx -t 2>&1 | head -4", timeout=20, allow_ssh=False)
    syntax_ok = "syntax is ok" in (out or "") or "test is successful" in (out or "")
    items.append(_item("配置语法与生效状态", STATUS_OK if syntax_ok else STATUS_BAD,
                       (out or "").strip().replace("\n", " | ")[:150]))

    # 82 连接数与 QPS
    ok, out = _shell(entry,
                     "curl -s -m 5 http://127.0.0.1/stub_status 2>/dev/null || "
                     "wget -qO- -T 5 http://127.0.0.1/stub_status 2>/dev/null", timeout=15, allow_ssh=False)
    act = reading = writing = waiting = None
    if ok and out:
        for key, var in (("Active connections", "act"), ("Reading:", "reading"),
                         ("Writing:", "writing"), ("Waiting:", "waiting")):
            m = re.search(re.escape(key) + r"\s*(\d+)", out)
            if m:
                if var == "act":
                    act = _int(m.group(1))
                elif var == "reading":
                    reading = _int(m.group(1))
                elif var == "writing":
                    writing = _int(m.group(1))
                else:
                    waiting = _int(m.group(1))
    if act is None:
        items.append(_item("连接数与 QPS", STATUS_MANUAL, "未启用 stub_status，无法自动读取连接数"))
    else:
        items.append(_item("连接数与 QPS", STATUS_OK,
                           "Active=%s Reading=%s Writing=%s Waiting=%s" % (act, reading, writing, waiting)))

    # 83/85 访问日志状态码与响应时间
    logs = _nginx_find(entry, "access.log")
    log_path = logs[0] if logs else ""
    if log_path:
        ok, out = _shell(entry,
                         "awk '{print $9}' %s 2>/dev/null | sort | uniq -c | sort -rn | head -8; "
                         "awk '{print $NF}' %s 2>/dev/null | tr ',' '\\n' | grep -E '^[0-9.]+$' | "
                         "sort -n | tail -5" % (log_path, log_path), timeout=30, allow_ssh=False)
        codes = {}
        for line in (out or "").splitlines():
            m = re.match(r"\s*(\d+)\s+(\d{3})$", line)
            if m:
                codes[m.group(2)] = _int(m.group(1))
        total = sum(codes.values()) or 1
        c5 = sum(v for k, v in codes.items() if k.startswith("5"))
        c4 = sum(v for k, v in codes.items() if k.startswith("4"))
        p5 = round(100.0 * c5 / total, 3)
        p4 = round(100.0 * c4 / total, 2)
        st = STATUS_OK
        if p5 >= 0.5:
            st = STATUS_BAD
        elif p4 >= 5:
            st = STATUS_WARN
        items.append(_item("错误率（4xx/5xx）", st,
                           "共 %d 条请求，5xx %d 条(%.3f%%)，4xx %d 条(%.2f%%)"
                           % (total, c5, p5, c4, p4)))
        ok2, out2 = _shell(entry,
                           "awk '{print $NF}' %s 2>/dev/null | tr ',' '\\n' | grep -E '^[0-9.]+$' | "
                           "sort -n | awk '{a[NR]=$1} END{if(NR>0){printf \"p95=%%s p99=%%s max=%%s\\n\", "
                           "a[int(NR*0.95)], a[int(NR*0.99)], a[NR]}}'" % log_path,
                           timeout=30, allow_ssh=False)
        items.append(_item("后端响应时间", STATUS_OK if ok2 else STATUS_MANUAL,
                           (out2 or "").strip()[:100] if ok2 else "未取到 upstream 响应时间样本"))
    else:
        items.append(_item("错误率（4xx/5xx）", STATUS_MANUAL, "未找到 access.log"))
        items.append(_item("后端响应时间", STATUS_MANUAL, "未找到 access.log"))

    # 84/89/90 upstream、限流与安全基线（从 nginx -T 解析）
    ok, out = _shell(entry, "nginx -T 2>&1 | head -400", timeout=25, allow_ssh=False)
    conf = out or ""
    upstreams = len(re.findall(r"^\s*upstream\s+\w+", conf, re.M))
    servers = len(re.findall(r"^\s*server\s+[^;]+;", conf, re.M))
    st = STATUS_OK
    if "server_tokens off" not in conf.replace(" ", " "):
        st = STATUS_WARN
    if "autoindex off" not in conf:
        st = STATUS_WARN
    items.append(_item("Upstream 健康与失败重试", STATUS_OK if upstreams else STATUS_MANUAL,
                       "upstream %d 个，server %d 个（健康状态需结合 upstream_status 日志）"
                       % (upstreams, servers)))
    items.append(_item("限流、防刷与缓存", STATUS_OK,
                       "limit_req %d 处、limit_conn %d 处、proxy_cache %d 处"
                       % (len(re.findall(r"limit_req", conf)), len(re.findall(r"limit_conn", conf)),
                          len(re.findall(r"proxy_cache", conf)))))
    items.append(_item("安全基线配置", st,
                       "server_tokens off: %s；autoindex off: %s"
                       % ("是" if "server_tokens off" in conf else "未配置",
                          "是" if "autoindex off" in conf else "未配置")))

    # 86 TLS 证书有效期
    ok, out = _shell(entry,
                     "for f in /etc/nginx/ssl/*.crt /etc/nginx/certs/*.crt /etc/ssl/certs/*.pem; do "
                     "[ -f \"$f\" ] && echo \"$f $(openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)\"; "
                     "done | head -6", timeout=25, allow_ssh=False)
    items.append(_item("TLS 证书有效期与协议", STATUS_OK if out.strip() else STATUS_MANUAL,
                       (out or "").strip().replace("\n", " | ")[:180] or "未找到证书文件"))

    # 87 错误日志与轮转
    errlogs = _nginx_find(entry, "error.log")
    n_err = 0
    if errlogs:
        ok, out = _shell(entry, "grep -ciE 'emerg|alert|crit' %s 2>/dev/null | head -1"
                         % errlogs[0], timeout=20, allow_ssh=False)
        n_err = _int((out or "0").strip().splitlines()[0] if (out or "").strip() else 0)
    items.append(_item("错误日志与日志轮转", STATUS_BAD if n_err else STATUS_OK,
                       "error.log 严重级别错误 %d 条" % n_err))

    # 88 资源
    ok, out = _shell(entry, "cat /proc/loadavg 2>/dev/null | cut -d' ' -f1-3; "
                            "ls /proc/1/fd 2>/dev/null | wc -l; free -m 2>/dev/null | head -2 | tail -1",
                     timeout=15, allow_ssh=False)
    items.append(_item("CPU、内存与文件句柄", STATUS_OK,
                       (out or "").strip().replace("\n", " | ")[:140] or "未读取到资源数据"))

    # 91 版本
    ok, out = _shell(entry, "nginx -v 2>&1 | head -1", timeout=15, allow_ssh=False)
    items.append(_item("版本与漏洞", STATUS_OK, (out or "").strip()[:100] or "未读取到版本"))
    return {"ok": True, "error": "", "items": items}


# ================= Traefik =================
def _traefik_api(entry, path, timeout=8):
    """在 Traefik Pod 内用 wget 调 API（容器内无 curl）。"""
    cmd = ("wget -qO- -T %d 'http://127.0.0.1:8080%s' 2>/dev/null" % (timeout, path))
    ok, out = _shell(entry, cmd, timeout=timeout + 6, allow_ssh=False)
    if ok and out.strip():
        return True, out
    return False, (out or "")[:120]


def check_traefik_auto(entry):
    """Traefik 自动化巡检（对照《中间件巡检表》Traefik 92~102 项）。"""
    items = []
    # 92 服务存活与版本
    ok, out = _shell(entry, "traefik version 2>&1 | head -2", timeout=15, allow_ssh=False)
    ver = (out or "").strip().replace("\n", " ")[:80]
    ok2, body = _traefik_api(entry, "/api/overview")
    if not ok2:
        return {"ok": False, "error": "Traefik API 不可达: %s" % (body or "")[:120], "items": items}
    try:
        ov = json.loads(body)
    except Exception:
        ov = {}
    items.append(_item("服务存活与版本", STATUS_OK,
                       "%s；API 正常（providers %d 个）" % (ver or "版本未读取",
                                                          len(ov.get("providers") or []))))

    # 93 路由与服务状态
    ok, body = _traefik_api(entry, "/api/http/routers")
    routers = []
    if ok:
        try:
            routers = json.loads(body) or []
        except Exception:
            routers = []
    disabled = [r.get("name") for r in routers if str(r.get("status", "enabled")).lower() != "enabled"]
    ok2, body2 = _traefik_api(entry, "/api/http/services")
    services = []
    if ok2:
        try:
            services = json.loads(body2) or []
        except Exception:
            services = []
    bad_srv = []
    for s in services:
        for srv in (s.get("serverStatus") or {}).items():
            if str(srv[1]).lower() not in ("up", "0"):
                bad_srv.append("%s/%s=%s" % (s.get("name"), srv[0], srv[1]))
    items.append(_item("路由与服务状态", STATUS_OK if not disabled and not bad_srv else STATUS_BAD,
                       "router %d 个（异常 %d），service %d 个（异常后端 %d）"
                       % (len(routers), len(disabled), len(services), len(bad_srv))))

    # 94 后端健康检查
    hc = [s.get("name") for s in services if s.get("loadBalancer") and not s.get("healthCheck")]
    items.append(_item("后端健康检查与负载均衡", STATUS_WARN if hc else STATUS_OK,
                       ("未配置健康检查的 service: %s" % ", ".join(map(str, hc[:3]))) if hc
                       else "所有 service 均配置了 healthCheck"))

    # 96 EntryPoints 与 TLS
    ok, body = _traefik_api(entry, "/api/entrypoints")
    eps = []
    if ok:
        try:
            eps = json.loads(body) or []
        except Exception:
            eps = []
    ep_names = [e.get("name") for e in eps]
    items.append(_item("EntryPoints 与 TLS 配置", STATUS_OK,
                       "entrypoints: %s" % (", ".join(map(str, ep_names)) or "-")))

    # 98 Provider 同步状态
    providers = ov.get("providers") or []
    items.append(_item("Provider 同步状态", STATUS_OK,
                       "providers: %s" % (", ".join(str(p) for p in providers[:6]) or "-")))

    # 99 中间件
    ok, body = _traefik_api(entry, "/api/http/middlewares")
    mws = []
    if ok:
        try:
            mws = json.loads(body) or []
        except Exception:
            mws = []
    kinds = {}
    for m in mws:
        k = m.get("type")
        kinds[k] = kinds.get(k, 0) + 1
    items.append(_item("动态配置与中间件生效", STATUS_OK,
                       "中间件 %d 个：%s" % (len(mws), kinds or "-")))

    # 95 证书与 ACME
    ok, body = _traefik_api(entry, "/api/http/routers")
    tls = []
    if ok:
        try:
            for r in (json.loads(body) or []):
                if r.get("tls"):
                    tls.append(r.get("name"))
        except Exception:
            pass
    items.append(_item("证书与 ACME 续期", STATUS_OK if tls else STATUS_MANUAL,
                       "启用 TLS 的 router %d 个（证书到期需 openssl 探测）" % len(tls)))

    # 100 日志
    n_log, log_files = _log_scan(entry, "error|panic|fatal", "/var/log /opt/traefik")
    items.append(_item("日志级别与访问日志", STATUS_WARN if n_log else STATUS_OK,
                       "命中异常日志 %d 个 %s" % (n_log, ("| " + log_files[:100]) if log_files else "")))

    # 101 资源
    ok, out = _shell(entry, "cat /proc/loadavg 2>/dev/null | cut -d' ' -f1; "
                            "ls /proc/1/fd 2>/dev/null | wc -l", timeout=15, allow_ssh=False)
    items.append(_item("CPU、内存与文件句柄", STATUS_OK,
                       (out or "").strip().replace("\n", " | ")[:100] or "未读取到资源数据"))
    return {"ok": True, "error": "", "items": items}


# ================= Flink =================
def _flink_api(entry, path, timeout=10):
    cmd = "wget -qO- -T %d 'http://127.0.0.1:8081%s' 2>/dev/null" % (timeout, path)
    ok, out = _shell(entry, cmd, timeout=timeout + 6, allow_ssh=False)
    if ok and out.strip():
        return True, out
    return False, (out or "")[:120]


def check_flink_auto(entry):
    """Flink 自动化巡检（对照《中间件巡检表》Flink 103~115 项）。"""
    items = []
    ok, body = _flink_api(entry, "/overview")
    if not ok:
        return {"ok": False, "error": "Flink REST 不可达: %s" % (body or "")[:120], "items": items}
    try:
        ov = json.loads(body)
    except Exception:
        ov = {}
    # 103 JM/TM 存活
    ok, body2 = _flink_api(entry, "/taskmanagers")
    tms = []
    if ok:
        try:
            tms = json.loads(body2).get("taskmanagers") or []
        except Exception:
            tms = []
    slots_total = slots_free = 0
    for tm in tms:
        slots_total += _int(tm.get("slotsNumber"))
        slots_free += _int(tm.get("freeSlots"))
    items.append(_item("JobManager 与 TaskManager 存活", STATUS_OK if tms else STATUS_BAD,
                       "TaskManager %d 个，slots %d（空闲 %d），flink 版本 %s"
                       % (len(tms), slots_total, slots_free, ov.get("flink-version", "-"))))

    # 104 作业状态
    ok, body = _flink_api(entry, "/jobs/overview")
    jobs = []
    if ok:
        try:
            jobs = json.loads(body).get("jobs") or []
        except Exception:
            jobs = []
    bad_jobs = [j.get("name") for j in jobs if str(j.get("state")).upper() not in ("RUNNING", "RESTARTING",
                                                                                 "CREATED", "INITIALIZING")]
    restarts = sum(_int(j.get("restarts")) for j in jobs)
    st = STATUS_BAD if bad_jobs else (STATUS_WARN if restarts >= 3 else STATUS_OK)
    items.append(_item("作业状态与失败重启", st,
                       "作业 %d 个，异常 %d 个，累计重启 %d 次"
                       % (len(jobs), len(bad_jobs), restarts)))

    # 105 Checkpoint
    cp_total = cp_failed = 0
    cp_detail = ""
    for j in jobs[:5]:
        jid = j.get("jid")
        if not jid:
            continue
        ok3, cbody = _flink_api(entry, "/jobs/%s/checkpoints" % jid)
        if not ok3:
            continue
        try:
            counts = json.loads(cbody).get("counts") or {}
        except Exception:
            continue
        cp_total += _int(counts.get("total"))
        cp_failed += _int(counts.get("failed"))
        latest = json.loads(cbody).get("latest") or {}
        comp = latest.get("completed") or {}
        if comp and not cp_detail:
            cp_detail = "作业 %s 最近完成 checkpoint 大小 %s 字节，耗时 %s ms" % (
                j.get("name"), comp.get("state_size"), comp.get("end_to_end_duration"))
    st = STATUS_BAD if cp_failed else STATUS_OK
    items.append(_item("Checkpoint 成功率与耗时", st,
                       "checkpoint 总数 %d，失败 %d；%s" % (cp_total, cp_failed, cp_detail or "-")))

    # 107/111 算子反压与吞吐
    bp_ratio = None
    throughput = ""
    for j in jobs[:3]:
        jid = j.get("jid")
        ok3, vbody = _flink_api(entry, "/jobs/%s/vertices" % jid)
        if not ok3:
            continue
        try:
            verts = json.loads(vbody).get("vertices") or []
        except Exception:
            continue
        for v in verts[:4]:
            vid = v.get("id")
            ok4, mbody = _flink_api(entry, "/jobs/%s/vertices/%s/metrics?get=backPressuredTimeMsPerSecond,"
                                                "numRecordsInPerSecond,numRecordsOutPerSecond" % (jid, vid))
            if not ok4:
                continue
            try:
                mets = json.loads(mbody) or []
            except Exception:
                continue
            for m in mets:
                if m.get("id") == "backPressuredTimeMsPerSecond" and m.get("value") not in (None, ""):
                    bp_ratio = max(bp_ratio or 0, _num(m["value"]))
                if m.get("id") == "numRecordsInPerSecond" and not throughput:
                    throughput = "算子 %s 入 %s rec/s" % (v.get("name"), m.get("value"))
    st = STATUS_OK if (bp_ratio is None or bp_ratio < 30000) else STATUS_WARN
    items.append(_item("反压与算子吞吐", st,
                       "反压 %s ms/s（阈值 30000）；%s"
                       % (bp_ratio if bp_ratio is not None else "-", throughput or "吞吐指标未读取")))

    # 108 Slot 使用率
    spct = _pct(slots_total - slots_free, slots_total) if slots_total else None
    items.append(_item("Slot 使用率与并行度", _level(spct, 80, 90),
                       "已用 %d / 总 %d（%s%%）" % (slots_total - slots_free, slots_total,
                                            spct if spct is not None else "-")))

    # 110 Kafka Source Lag
    lag_txt = ""
    for j in jobs[:3]:
        jid = j.get("jid")
        ok3, vbody = _flink_api(entry, "/jobs/%s/vertices" % jid)
        if not ok3:
            continue
        try:
            verts = json.loads(vbody).get("vertices") or []
        except Exception:
            continue
        for v in verts[:6]:
            ok4, mbody = _flink_api(entry, "/jobs/%s/vertices/%s/metrics?get="
                                                "KafkaSourceReader.currentFetchEventTimeLag" % (jid, v["id"]))
            if ok4:
                try:
                    mets = json.loads(mbody) or []
                except Exception:
                    mets = []
                for m in mets:
                    if m.get("value") not in (None, ""):
                        lag_txt = "算子 %s 当前水位延迟 %s ms" % (v.get("name"), m.get("value"))
                        break
            if lag_txt:
                break
        if lag_txt:
            break
    items.append(_item("Kafka Source Lag 与 Watermark", STATUS_OK if lag_txt else STATUS_MANUAL,
                       lag_txt or "未采集到 Kafka Source 延迟指标"))

    # 112 状态大小与本地磁盘
    used_pct, df_line = _df_usage(entry, "/tmp /opt/flink /var/lib")
    items.append(_item("状态大小与本地磁盘", _level(used_pct, 70, 80),
                       "本地磁盘使用率 %s%%（%s）" % (used_pct if used_pct is not None else "-",
                                              df_line[:60] or "-")))

    # 113 日志异常
    n_log, log_files = _log_scan(entry, "error|exception|outofmemory|timeout", "/opt/flink/log /var/log")
    items.append(_item("日志异常", STATUS_WARN if n_log else STATUS_OK,
                       "命中异常日志文件 %d 个 %s" % (n_log, ("| " + log_files[:100]) if log_files else "")))

    # 115 HA 与版本一致性
    items.append(_item("高可用与版本一致性", STATUS_OK,
                       "flink-version=%s，slots %d，作业 %d 个"
                       % (ov.get("flink-version", "-"), slots_total, len(jobs))))
    return {"ok": True, "error": "", "items": items}


# ================= RabbitMQ =================
def check_rabbitmq_auto(entry):
    """RabbitMQ 自动化巡检（对照《中间件巡检表》MQ 66~79 项）。"""
    items = []
    ok, out = _shell(entry, "rabbitmq-diagnostics -q ping 2>&1 | tail -2; "
                            "rabbitmqctl status 2>&1 | head -40",
                     timeout=35, allow_ssh=False)
    if not ok or "pong" not in (out or "").lower():
        return {"ok": False, "error": "RabbitMQ 不可用: %s" % (out or "")[:120], "items": items}
    items.append(_item("节点健康与告警状态", STATUS_OK, "diagnostics ping -> pong"))
    st = _parse_info(out)
    alarms = "alarm" in (out or "").lower()
    items.append(_item("内存与磁盘水位", STATUS_WARN if alarms else STATUS_OK,
                       "memory %s / total %s，disk_free %s"
                       % (st.get("memory.total") or st.get("total_memory") or "-",
                          st.get("memory.limits.total") or "-", st.get("disk_free") or "-")))
    ok, out = _shell(entry, "rabbitmqctl list_queues name messages messages_ready "
                            "messages_unacknowledged consumers 2>&1 | head -20",
                     timeout=35, allow_ssh=False)
    queues = []
    for line in (out or "").splitlines():
        p = line.split()
        if len(p) >= 5 and p[0] and not p[0].startswith("Timeout") and "list_queues" not in line:
            queues.append(p)
    max_ready = max([_int(q[2]) for q in queues], default=0)
    items.append(_item("队列深度与积压", STATUS_WARN if max_ready > 10000 else STATUS_OK,
                       "队列 %d 个，最大 ready %d" % (len(queues), max_ready)))
    ok, out = _shell(entry, "rabbitmqctl list_connections user channels 2>&1 | head -15",
                     timeout=35, allow_ssh=False)
    conns = len([x for x in (out or "").splitlines() if x.strip() and "list_connections" not in x])
    items.append(_item("连接与通道数", STATUS_OK, "连接 %d 条" % conns))
    ok, out = _shell(entry, "rabbitmqctl list_users 2>&1 | head -10; "
                            "rabbitmqctl list_permissions 2>&1 | head -10",
                     timeout=35, allow_ssh=False)
    users = [x for x in (out or "").splitlines() if x.strip()]
    guest_remote = any("guest" in x for x in users)
    items.append(_item("账号权限与暴露面", STATUS_WARN if guest_remote else STATUS_OK,
                       "账号/权限条目 %d 行%s" % (len(users), "；存在 guest 账号需确认仅限本地" if guest_remote else "")))
    ok, out = _shell(entry, "rabbitmqctl version 2>&1 | head -2; "
                            "rabbitmqctl cluster_status 2>&1 | head -12",
                     timeout=35, allow_ssh=False)
    items.append(_item("版本与集群一致性", STATUS_OK, (out or "").strip().replace("\n", " | ")[:150]))
    return {"ok": True, "error": "", "items": items}


# ================= 合并执行版（减少 Pod exec 次数） =================
# 背景：K8s exec 通道连续高频调用会累积失效，因此把每个组件的多条命令合并成
# 1~3 次 exec 执行，再在本地解析。
def _split_sections(text, marks):
    """按标记切分合并命令的输出，返回 {标记: 段落}。"""
    out = {}
    cur = None
    buf = []
    for line in (text or "").splitlines():
        hit = None
        for m in marks:
            if line.strip().startswith(m):
                hit = m
                break
        if hit:
            if cur is not None:
                out[cur] = "\n".join(buf)
            cur = hit
            buf = []
            continue
        if cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf)
    return out


def check_redis_auto_v2(entry):
    """Redis 自动化巡检（合并执行版，约 6 次 exec）。"""
    items = []
    pwd = entry.get("password") or ""
    base = ["redis-cli", "-h", "127.0.0.1", "-p", str(entry.get("port") or 6379), "--no-auth-warning"]
    if pwd:
        base += ["-a", pwd]

    # ① PING（服务存活）
    ok, out = _ex(entry).run(base + ["PING"], shell=False, timeout=15, allow_ssh=False)
    if not ok or "PONG" not in (out or "").upper():
        try:
            out = _resp(entry.get("host"), int(entry.get("port") or 6379), "PING", password=pwd)
            ok = True
        except Exception as e:
            return {"ok": False, "error": "Redis 连接失败: %s" % (out or e)[:120], "items": items}
    items.append(_item("服务存活与响应", STATUS_OK if "PONG" in (out or "").upper() else STATUS_BAD,
                       "PING -> %s" % (out or "").strip()[:20]))

    # ② INFO 一次取全部段
    ok, raw = _ex(entry).run(base + ["INFO"], shell=False, timeout=20, allow_ssh=False)
    info = _parse_info(raw)
    if not info:
        try:
            info = _parse_info(_resp(entry.get("host"), int(entry.get("port") or 6379), "INFO",
                                     password=pwd))
        except Exception:
            info = {}

    role = (info.get("role") or "").lower()
    if role == "master":
        n_slaves = _int(info.get("connected_slaves"))
        states = []
        for i in range(n_slaves):
            s = info.get("slave%d" % i) or ""
            st = next((p.split("=")[1] for p in s.split(",") if p.startswith("state=")), "?")
            states.append(st)
        st = STATUS_WARN if (n_slaves == 0 or any("online" not in x.lower() for x in states)) else STATUS_OK
        items.append(_item("主从复制状态与延迟", st,
                           "role=master，从库 %d 个：%s%s" % (n_slaves, "; ".join(states) or "无",
                                                  "（哨兵模式请核对哨兵节点与副本数）" if not n_slaves else "")))
    elif role == "slave":
        link = (info.get("master_link_status") or "").lower()
        lag = _num(info.get("master_last_io_seconds_ago"), -1)
        st = STATUS_OK if link == "up" else STATUS_BAD
        if st == STATUS_OK and lag >= 10:
            st = STATUS_WARN
        items.append(_item("主从复制状态与延迟", st,
                           "role=slave，master=%s:%s，link=%s，延迟 %ss"
                           % (info.get("master_host"), info.get("master_port"), link or "未知",
                              info.get("master_last_io_seconds_ago"))))
    else:
        items.append(_item("主从复制状态与延迟", STATUS_MANUAL,
                           "未识别主从角色（role=%s，可能为 Cluster/Sentinel 节点）" % (role or "未知")))

    used = _num(info.get("used_memory"))
    maxmem = _num(info.get("maxmemory"))
    ratio = _num(info.get("mem_fragmentation_ratio"))
    pct = _pct(used, maxmem)
    if maxmem:
        items.append(_item("内存使用率", _level(pct, 70, 80),
                           "used %dMB / maxmemory %dMB（%s%%，阈值 70%% 预警 80%% 异常）"
                           % (used / 1048576, maxmem / 1048576, pct)))
    else:
        items.append(_item("内存使用率", STATUS_BAD,
                           "未设置 maxmemory（已用 %dMB），无内存上限保护" % (used / 1048576)))
    if ratio:
        st = STATUS_OK
        if ratio < 1 or ratio > 2:
            st = STATUS_BAD
        elif ratio > 1.5:
            st = STATUS_WARN
        items.append(_item("内存碎片率", st,
                           "mem_fragmentation_ratio=%.2f（1.0~1.5 正常，>2 需处理，<1 已用 swap）" % ratio))

    keys_total = expires_total = 0
    for k, v in info.items():
        if not k.startswith("db"):
            continue
        fmap = {}
        for field in v.split(","):
            if "=" in field:
                fk, fv = field.split("=", 1)
                fmap[fk.strip()] = fv.strip()
        keys_total += _int(fmap.get("keys"))
        expires_total += _int(fmap.get("expires"))
    evicted = _int(info.get("evicted_keys"))
    expired = _int(info.get("expired_keys"))
    items.append(_item("Key 数量与过期策略", STATUS_WARN if evicted else STATUS_OK,
                       "keyspace 共 %d 个 key，其中无 TTL %d 个；累计 evicted=%d、expired=%d"
                       % (keys_total, max(0, keys_total - expires_total), evicted, expired)))

    conn = _int(info.get("connected_clients"))
    blocked = _int(info.get("blocked_clients"))
    rejected = _int(info.get("rejected_connections"))
    maxc = _num(info.get("maxclients"))
    cpct = _pct(conn, maxc) if maxc else None
    st = STATUS_OK if rejected == 0 else STATUS_WARN
    if cpct is not None and cpct >= 100:
        st = STATUS_BAD
    elif cpct is not None and cpct >= 70:
        st = STATUS_WARN
    items.append(_item("连接数与阻塞连接", st,
                       "已连接 %d（maxclients %s，占用 %s%%），阻塞 %d，累计拒绝 %d"
                       % (conn, info.get("maxclients", "-"), cpct if cpct is not None else "-",
                          blocked, rejected)))

    hits = _int(info.get("keyspace_hits"))
    misses = _int(info.get("keyspace_misses"))
    if hits + misses > 0:
        rate = round(100.0 * hits / (hits + misses), 2)
        items.append(_item("缓存命中率",
                           STATUS_OK if rate >= 90 else (STATUS_WARN if rate >= 80 else STATUS_BAD),
                           "命中率 %.2f%%（阈值 90%% 正常 / 80%% 预警）" % rate))
    else:
        items.append(_item("缓存命中率", STATUS_MANUAL, "无 keyspace 命中统计"))

    ok, slow_raw = _ex(entry).run(base + ["SLOWLOG", "GET", "10"], shell=False, timeout=15,
                            allow_ssh=False)
    danger = [x for x in (slow_raw or "").splitlines()
              if any(k in x.lower() for k in ("keys *", "hgetall", "smembers", "zrange"))]
    ok2, slen = _ex(entry).run(base + ["SLOWLOG", "LEN"], shell=False, timeout=12, allow_ssh=False)
    slen_v = _int((slen or "0").strip().splitlines()[-1] if (slen or "").strip() else 0)
    if danger:
        items.append(_item("慢查询", STATUS_BAD, "SLOWLOG 中存在危险命令 %d 条" % len(danger)))
    elif slen_v > 100:
        items.append(_item("慢查询", STATUS_WARN, "SLOWLOG 条数 %d（阈值 100）" % slen_v))
    else:
        items.append(_item("慢查询", STATUS_OK, "SLOWLOG 条数 %d，无危险命令" % slen_v))

    rdb_status = (info.get("rdb_last_bgsave_status") or "unknown").lower()
    in_prog = info.get("rdb_bgsave_in_progress") or "0"
    last_save = _int(info.get("rdb_last_save_time"))
    age_h = 0
    if last_save:
        import time
        age_h = round((time.time() - last_save) / 3600.0, 1)
    st = STATUS_OK if rdb_status == "ok" else STATUS_BAD
    if in_prog not in ("0", "") or age_h > 24:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("RDB 持久化状态", st,
                       "rdb_last_bgsave_status=%s，距上次保存 %.1fh，bgsave 进行中=%s"
                       % (rdb_status, age_h, in_prog)))
    if (info.get("aof_enabled") or "0") == "1":
        bg = (info.get("aof_last_bgrewrite_status") or "unknown").lower()
        wr = (info.get("aof_last_write_status") or "unknown").lower()
        st = STATUS_OK if (bg == "ok" and wr == "ok") else STATUS_BAD
        items.append(_item("AOF 持久化状态", st,
                           "aof_enabled=1，bgrewrite=%s，write=%s，AOF 大小 %.1fMB"
                           % (bg, wr, _num(info.get("aof_current_size")) / 1048576)))
    else:
        items.append(_item("AOF 持久化状态", STATUS_WARN, "AOF 未开启（aof_enabled=0）"))

    ops = _int(info.get("instantaneous_ops_per_sec"))
    items.append(_item("CPU 与线程负载", STATUS_OK,
                       "instantaneous_ops_per_sec=%s；累计 CPU 时间 系统 %s 秒 / 用户态 %s 秒"
                       % (ops, info.get("used_cpu_sys", "-"), info.get("used_cpu_user", "-"))))
    items.append(_item("网络与吞吐", STATUS_OK,
                       "累计入 %.1fMB / 出 %.1fMB，当前 %s ops/s"
                       % (_num(info.get("total_net_input_bytes")) / 1048576,
                          _num(info.get("total_net_output_bytes")) / 1048576, ops)))

    ok, craw = _ex(entry).run(base + ["CLUSTER", "INFO"], shell=False, timeout=15, allow_ssh=False)
    cinfo = _parse_info(craw)
    if cinfo.get("cluster_state"):
        state = cinfo.get("cluster_state")
        assigned = _int(cinfo.get("cluster_slots_assigned"))
        st = STATUS_OK if state == "ok" and assigned >= 16384 else STATUS_BAD
        items.append(_item("集群与哨兵状态", st,
                           "cluster_state=%s，已分配槽位 %d/16384，节点 %d 个"
                           % (state, assigned, _int(cinfo.get("cluster_known_nodes")))))
    else:
        items.append(_item("集群与哨兵状态", STATUS_OK, "非 Cluster 模式（未配置哨兵）"))

    keys = ["maxmemory", "maxmemory-policy", "appendonly", "requirepass", "protected-mode",
            "rename-command", "timeout", "tcp-keepalive", "maxclients"]
    ok, cfg_raw = _ex(entry).run(base + ["CONFIG", "GET"] + keys, shell=False, timeout=15,
                             allow_ssh=False)
    cfg = {}
    lines = [x.strip() for x in (cfg_raw or "").splitlines() if x.strip()]
    for i in range(0, len(lines) - 1, 2):
        cfg[lines[i]] = lines[i + 1]
    st = STATUS_OK
    notes = []
    if not cfg.get("requirepass"):
        st = STATUS_BAD
        notes.append("未设置 requirepass")
    if cfg.get("protected-mode") and cfg["protected-mode"].lower() != "yes":
        st = STATUS_WARN if st != STATUS_BAD else st
        notes.append("protected-mode=%s" % cfg["protected-mode"])
    renamed = (cfg.get("rename-command") or "").lower()
    missing = [c for c in ("flushall", "config", "keys") if c not in renamed]
    if missing:
        st = STATUS_WARN if st != STATUS_BAD else st
        notes.append("未重命名危险命令: %s" % ",".join(missing))
    items.append(_item("访问控制与危险命令", st,
                       "；".join(notes) if notes else "requirepass 已设置、protected-mode=yes、危险命令已重命名"))
    items.append(_item("版本与配置基线一致性", STATUS_OK,
                       "redis_version=%s，maxmemory-policy=%s，appendonly=%s，timeout=%s，tcp-keepalive=%s"
                       % (info.get("redis_version", "-"), cfg.get("maxmemory-policy", "-"),
                          cfg.get("appendonly", "-"), cfg.get("timeout", "-"),
                          cfg.get("tcp-keepalive", "-"))))

    ok, out = _shell(entry,
                     "echo DISK=$(df -P /data / 2>/dev/null | awk 'NR>1{gsub(/%/,\"\",$5); "
                     "if($5+0>m)m=$5+0} END{print m+0}'); "
                     "echo LOGS=$(find /var/log /data /opt -maxdepth 4 -name '*.log' 2>/dev/null | head -20 | "
                     "xargs -r grep -lEi 'error|warning|fork|oom' 2>/dev/null | wc -l)",
                     timeout=25, allow_ssh=False)
    disk_pct = None
    n_log = 0
    for line in (out or "").splitlines():
        s = line.strip()
        if s.startswith("DISK="):
            disk_pct = _int(s[5:])
        elif s.startswith("LOGS="):
            n_log = _int(s[5:])
    st = _level(disk_pct, 70, 80)
    if n_log:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("磁盘空间与日志", st,
                       "数据盘使用率 %s%%（阈值 80%%）；命中异常日志文件 %d 个"
                       % (disk_pct if disk_pct is not None else "-", n_log)))
    return {"ok": True, "error": "", "items": items}


def check_emqx_auto_v2(entry):
    """EMQX 自动化巡检（合并执行版：1 次 ctl + 2 次配置读取）。"""
    items = []
    cmd = ("echo '===STATUS==='; emqx ctl status 2>&1 | head -5; "
           "echo '===CLUSTER==='; emqx ctl cluster status 2>&1 | head -8; "
           "echo '===STATS==='; emqx ctl broker stats 2>&1 | head -45; "
           "echo '===VM==='; emqx ctl vm 2>&1 | head -20; "
           "echo '===LISTENERS==='; emqx ctl listeners 2>&1 | head -25; "
           "echo '===BRIDGES==='; emqx ctl bridges list 2>&1 | head -12; "
           "echo '===RULES==='; emqx ctl rules list 2>&1 | head -12")
    ok, out = _shell(entry, cmd, timeout=70, allow_ssh=False)
    marks = ["===STATUS===", "===CLUSTER===", "===STATS===", "===VM===",
             "===LISTENERS===", "===BRIDGES===", "===RULES==="]
    sec = _split_sections(out, marks)
    if not sec:
        return {"ok": False, "error": "emqx ctl 无输出（容器内执行失败）", "items": items}

    status_txt = sec.get("===STATUS===", "")
    running = "is started" in status_txt or "started" in status_txt.lower()
    items.append(_item("节点运行状态", STATUS_OK if running else STATUS_BAD,
                       (status_txt.strip().splitlines() or ["-"])[0][:150]))

    cluster_txt = sec.get("===CLUSTER===", "")
    stopped = []
    m = re.search(r"stopped_nodes\s*=>\s*\[([^\]]*)\]", cluster_txt)
    if m and m.group(1).strip():
        stopped = [x.strip() for x in m.group(1).split(",") if x.strip()]
    rm = re.search(r"running_nodes\s*=>\s*\[([^\]]*)\]", cluster_txt)
    running_n = len([x for x in (rm.group(1) if rm else "").split(",") if x.strip()])
    items.append(_item("集群状态", STATUS_OK if not stopped else STATUS_BAD,
                       "running 节点 %d 个%s" % (running_n,
                                                ("；异常节点: %s" % ", ".join(stopped[:3])) if stopped else "")))

    stats = _parse_info(sec.get("===STATS===", ""))

    def _sv(key):
        v = stats.get(key + ".count")
        return _int(v if v is not None else stats.get(key))

    conn = _sv("connections")
    sessions = _sv("sessions")
    subs = _sv("subscriptions") or _sv("durable_subscriptions")
    retained = _sv("retained")
    sent = _sv("messages.sent")
    recv = _sv("messages.received")
    dropped = _sv("messages.dropped")
    items.append(_item("连接数使用率", STATUS_OK, "连接 %d（上限见 emqx.conf）" % conn))
    items.append(_item("会话与订阅数量", STATUS_OK,
                       "会话 %d，订阅 %d，retained %d" % (sessions, subs, retained)))
    items.append(_item("消息吞吐与丢弃", STATUS_WARN if dropped else STATUS_OK,
                       "发送 %d / 接收 %d / 丢弃 %d，速率 %s"
                       % (sent, recv, dropped, stats.get("messages.rate") or "-")))

    vm = {}
    for line in sec.get("===VM===", "").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            vm[k.strip()] = v.strip()
    mem_total = _num(vm.get("memory/total") or vm.get("total_memory") or vm.get("memory.total"))
    mem_used = _num(vm.get("memory/used") or vm.get("used_memory") or vm.get("memory.used"))
    mpct = _pct(mem_used, mem_total) if mem_total else None
    items.append(_item("Erlang VM 内存与进程", _level(mpct, 70, 85),
                       "内存 %s/%s 字节（%s%%），进程数 %s，load1 %s"
                       % (vm.get("memory/used", "-"), vm.get("memory/total", "-"),
                          mpct if mpct is not None else "-", vm.get("memory/processes", "-"),
                          vm.get("cpu/load1", "-"))))

    ok2, out2 = _shell(entry,
                       "echo LOAD=$(cat /proc/loadavg | cut -d' ' -f1); "
                       "echo FD=$(ls /proc/1/fd 2>/dev/null | wc -l); "
                       "grep -hE 'allow_anonymous|^\\s*max_connections|^authorization|^authentication' "
                       "/opt/emqx/etc/emqx.conf 2>/dev/null | head -6",
                       timeout=25, allow_ssh=False)
    load = fd = "-"
    conf = ""
    for line in (out2 or "").splitlines():
        s = line.strip()
        if s.startswith("LOAD="):
            load = s[5:]
        elif s.startswith("FD="):
            fd = s[3:]
        elif s:
            conf += s + " | "
    items.append(_item("CPU、网络与文件句柄", STATUS_OK, "load %s，句柄 %s" % (load, fd)))
    st = STATUS_OK
    notes = []
    if "allow_anonymous = true" in conf:
        st = STATUS_BAD
        notes.append("allow_anonymous=true（允许匿名连接）")
    if not conf.strip():
        notes.append("未读取到 emqx.conf 认证配置")
    items.append(_item("认证与 ACL", st,
                       "；".join(notes) if notes else (conf[:170] or "认证配置已核对")))

    listeners = [x for x in sec.get("===LISTENERS===", "").splitlines() if x.strip()]
    bad = [x for x in listeners if "running" not in x.lower() and "listen_on" not in x.lower()]
    items.append(_item("监听端口与 TLS 证书",
                       STATUS_OK if listeners and not bad else (STATUS_WARN if listeners else STATUS_MANUAL),
                       "监听 %d 项：%s" % (len(listeners),
                                        " | ".join(x.strip() for x in listeners[:4])[:160])))

    bridges = [x for x in sec.get("===BRIDGES===", "").splitlines() if x.strip()]
    rules = [x for x in sec.get("===RULES===", "").splitlines() if x.strip()]
    items.append(_item("桥接、规则引擎与数据集成", STATUS_OK,
                       "bridge/connector %d 项，规则 %d 项" % (len(bridges), len(rules))))

    ok3, out3 = _shell(entry,
                       "echo DISK=$(df -P / /var/lib/emqx 2>/dev/null | awk 'NR>1{gsub(/%/,\"\",$5); "
                       "if($5+0>m)m=$5+0} END{print m+0}'); "
                       "echo ERR=$(find /var/log/emqx /opt/emqx/log -maxdepth 3 -name '*.log' 2>/dev/null | "
                       "head -10 | xargs -r grep -lEi 'error|crash|failed|oom' 2>/dev/null | wc -l)",
                       timeout=30, allow_ssh=False)
    disk_pct = 0
    n_log = 0
    for line in (out3 or "").splitlines():
        s = line.strip()
        if s.startswith("DISK="):
            disk_pct = _int(s[5:])
        elif s.startswith("ERR="):
            n_log = _int(s[4:])
    st = _level(disk_pct, 70, 80)
    if n_log:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("磁盘与数据目录", st, "磁盘使用率 %s%%" % disk_pct))
    items.append(_item("日志异常与告警", STATUS_WARN if n_log else STATUS_OK,
                       "命中异常日志文件 %d 个" % n_log))

    ok4, out4 = _shell(entry,
                       "md5sum /opt/emqx/etc/emqx.conf 2>/dev/null | cut -d' ' -f1; "
                       "ls /opt/emqx/etc/*.lic 2>/dev/null | head -2", timeout=20, allow_ssh=False)
    cfg_lines = [x.strip() for x in (out4 or "").splitlines() if x.strip()]
    items.append(_item("License 与配额", STATUS_OK,
                       ("License 文件: %s" % " ".join(cfg_lines[1:])) if len(cfg_lines) > 1
                       else "社区版（无 License 文件限制）"))
    items.append(_item("版本与配置一致性", STATUS_OK,
                       "配置指纹 %s；broker 版本见节点运行状态" % (cfg_lines[0][:12] if cfg_lines else "-")))
    return {"ok": True, "error": "", "items": items}


# ---------- Nacos 合并版 ----------
def check_nacos_auto_v2(entry):
    """Nacos 自动化巡检（2 次 exec：接口批量 + 主机侧批量）。"""
    items = []
    user, pwd = entry.get("username") or "", entry.get("password") or ""
    port = entry.get("port") or 8848
    cmd = (
        "T=$(curl -s -m 8 -X POST 'http://127.0.0.1:{p}/nacos/v1/auth/login' "
        "-d 'username={u}&password={pw}' | sed -n 's/.*\"accessToken\":\"\\([^\"]*\\)\".*/\\1/p'); "
        "echo '===READY==='; curl -s -m 5 'http://127.0.0.1:{p}/nacos/v1/console/health/readiness'; "
        "echo; echo '===LIVE==='; curl -s -m 5 'http://127.0.0.1:{p}/nacos/v1/console/health/liveness'; "
        "echo; echo '===METRICS==='; curl -s -m 5 \"http://127.0.0.1:{p}/nacos/v1/ns/operator/metrics?accessToken=$T\"; "
        "echo; echo '===RAFT==='; curl -s -m 5 \"http://127.0.0.1:{p}/nacos/v1/ns/raft/state?accessToken=$T\"; "
        "echo; echo '===CATALOG==='; curl -s -m 5 \"http://127.0.0.1:{p}/nacos/v1/ns/catalog/services?accessToken=$T\" | head -c 800; "
        "echo; echo '===INSTANCES==='; curl -s -m 5 \"http://127.0.0.1:{p}/nacos/v1/ns/instance/list"
        "?serviceName=nacos&groupName=DEFAULT_GROUP&accessToken=$T\" | head -c 1200; "
        "echo; echo '===CONFIGS==='; curl -s -m 6 \"http://127.0.0.1:{p}/nacos/v1/cs/configs"
        "?search=blur&dataId=&group=&pageNo=1&pageSize=20&accessToken=$T\" | head -c 600"
    ).format(p=port, u=user, pw=pwd)
    ok, out = _shell(entry, cmd, timeout=60, allow_ssh=False)
    sec = _split_sections(out, ["===READY===", "===LIVE===", "===METRICS===", "===RAFT===",
                                "===CATALOG===", "===INSTANCES===", "===CONFIGS==="])
    if not sec:
        return {"ok": False, "error": "Nacos 接口调用失败（容器内 curl 无输出）", "items": items}

    rd = (sec.get("===READY===", "") or "").strip()
    lv = (sec.get("===LIVE===", "") or "").strip()
    healthy = "UP" in rd.upper() or rd.strip().lower() == "ok"
    live_ok = "UP" in lv.upper() or lv.strip().lower() == "ok"
    items.append(_item("服务端健康检查", STATUS_OK if (healthy and live_ok) else STATUS_BAD,
                       "readiness=%s；liveness=%s" % (rd or "无响应", lv or "无响应")))

    status = "UP"
    detail = ""
    try:
        m = json.loads(sec.get("===METRICS===", "") or "{}")
        status = (m.get("status") or "UP").upper()
        detail = "节点状态 %s，注册服务 %s，订阅 %s" % (
            status, m.get("serviceCount"), m.get("subscribeCount") or m.get("clientCount") or "-")
    except Exception:
        detail = (sec.get("===METRICS===", "") or "无 metrics 输出")[:120]
    raft = ""
    try:
        rs = json.loads(sec.get("===RAFT===", "") or "{}")
        raft = "，Raft leader=%s，term=%s" % (rs.get("leader"), rs.get("term"))
    except Exception:
        raft = ""
    items.append(_item("集群节点与选举状态", STATUS_OK if status == "UP" else STATUS_BAD,
                       detail + raft))

    svc_count = 0
    try:
        js = json.loads(sec.get("===CATALOG===", "") or "{}")
        svc_count = js.get("count") or len(js.get("serviceList") or [])
    except Exception:
        svc_count = -1
    healthy_n = total = 0
    try:
        hosts = (json.loads(sec.get("===INSTANCES===", "") or "{}").get("hosts") or [])
        total = len(hosts)
        healthy_n = sum(1 for h in hosts if h.get("healthy") and h.get("enabled", True))
    except Exception:
        pass
    ratio = _pct(total - healthy_n, total) if total else None
    items.append(_item("服务注册实例与健康比例",
                       STATUS_OK if (ratio is None or ratio < 5) else STATUS_WARN,
                       "注册服务 %s 个；nacos 实例 %d 个，健康 %d 个，不健康占比 %s%%"
                       % (svc_count if svc_count >= 0 else "-", total, healthy_n,
                          ratio if ratio is not None else "-")))

    cfg_raw = (sec.get("===CONFIGS===", "") or "").strip()
    cfg_cnt = 0
    try:
        js = json.loads(cfg_raw)
        cfg_cnt = js.get("totalCount") or len(js.get("pageItems") or [])
    except Exception:
        cfg_cnt = 0 if cfg_raw else -1
    items.append(_item("配置中心推送与变更", STATUS_OK if cfg_raw else STATUS_WARN,
                       "配置读取%s，共 %s 项（变更推送时效需结合业务侧确认）"
                       % ("成功" if cfg_raw else "失败", cfg_cnt if cfg_cnt >= 0 else "-")))

    # 主机侧：JVM/磁盘/日志/鉴权/配置
    cmd2 = ("echo '===JVM==='; PID=$(for p in $(ls /proc | grep -E '^[0-9]+$'); do "
            "c=$(tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null); case \"$c\" in *java*nacos*) echo $p; break;; esac; done); "
            "if [ -n \"$PID\" ]; then (jstat -gcutil $PID 2>/dev/null || "
            "/opt/java/openjdk/bin/jstat -gcutil $PID 2>/dev/null) | tail -2; fi; "
            "echo '===DISK==='; df -P / /home/nacos 2>/dev/null | awk 'NR>1{gsub(/%/,\"\",$5); "
            "if($5+0>m)m=$5+0} END{print m+0}'; "
            "echo '===LOG==='; find /home/nacos/logs /var/log -maxdepth 3 -name '*.log' 2>/dev/null | head -10 | "
            "xargs -r grep -lEi 'error|exception|timeout' 2>/dev/null | wc -l; "
            "echo '===AUTH==='; grep -hE 'nacos.core.auth.enabled|token.secret.key' "
            "/home/nacos/conf/application.properties 2>/dev/null | head -4; "
            "echo '===CONF==='; md5sum /home/nacos/conf/application.properties 2>/dev/null | cut -d' ' -f1; "
            "echo '===POOL==='; grep -hE 'db.url|db.pool|maximumPoolSize' /home/nacos/conf/application.properties "
            "2>/dev/null | head -4")
    ok2, out2 = _shell(entry, cmd2, timeout=60, allow_ssh=False)
    s2 = _split_sections(out2, ["===JVM===", "===DISK===", "===LOG===", "===AUTH===", "===CONF===", "===POOL==="])
    gc_txt = (s2.get("===JVM===", "") or "").strip().replace("\n", " | ")[:120]
    items.append(_item("JVM 堆与 GC", STATUS_OK if gc_txt else STATUS_MANUAL,
                       gc_txt or "容器内未获取到 jstat 输出"))
    disk_pct = _int((s2.get("===DISK===", "") or "0").strip().splitlines()[0]) if s2.get("===DISK===") else None
    n_log = _int((s2.get("===LOG===", "") or "0").strip().splitlines()[0]) if s2.get("===LOG===") else 0
    st = _level(disk_pct, 70, 80)
    if n_log:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("CPU、磁盘与日志", st,
                       "磁盘使用率 %s%%；命中异常日志文件 %d 个"
                       % (disk_pct if disk_pct is not None else "-", n_log)))
    auth_cfg = (s2.get("===AUTH===", "") or "").strip()
    default_pwd = (user == "nacos" and pwd == "nacos")
    st = STATUS_OK
    notes = []
    if "auth.enabled=false" in auth_cfg.replace(" ", ""):
        st = STATUS_BAD
        notes.append("nacos.core.auth.enabled=false（未开启鉴权）")
    if default_pwd:
        st = STATUS_BAD
        notes.append("仍使用默认口令 nacos/nacos")
    if not auth_cfg:
        notes.append("未读取到鉴权配置")
    items.append(_item("鉴权与默认口令", st,
                       "；".join(notes) if notes else (auth_cfg[:160] or "鉴权配置正常")))
    pool = (s2.get("===POOL===", "") or "").strip().replace("\n", " | ")[:160]
    items.append(_item("数据库连接池与慢 SQL", STATUS_OK if pool else STATUS_MANUAL,
                       pool or "未读取到连接池配置（慢 SQL 需数据库权限）"))
    conf_md5 = (s2.get("===CONF===", "") or "").strip()
    items.append(_item("配置基线一致性", STATUS_OK,
                       "application.properties 指纹 %s" % (conf_md5[:12] if conf_md5 else "-")))
    return {"ok": True, "error": "", "items": items}


# ---------- XXL-JOB 合并版 ----------
def check_xxl_job_auto_v2(entry):
    """XXL-JOB 自动化巡检（2 次 exec）。"""
    items = []
    user, pwd = entry.get("username") or "admin", entry.get("password") or ""
    port = entry.get("port") or 8080
    cmd = ("echo '===LOGIN==='; "
           "R=$(curl -s -m 8 -X POST 'http://127.0.0.1:{p}/xxl-job-admin/login' -d 'userName={u}&password={pw}'); "
           "echo \"$R\" | head -c 200; echo; "
           "CK=$(echo \"$R\" | sed -n 's/.*\"XXL_JOB_COOKIE\":\"\\([^\"]*\\)\".*/\\1/p'); "
           "echo '===GROUPS==='; curl -s -m 8 -X POST 'http://127.0.0.1:{p}/xxl-job-admin/jobgroup/pageList' "
           "-H \"Cookie: $CK\" -d 'start=0&length=100' | head -c 4000; echo; "
           "FT=\"$(date -d '1 day ago' '+%Y-%m-%d %H:%M:%S') - $(date '+%Y-%m-%d %H:%M:%S')\"; "
           "echo '===LOGS==='; curl -s -m 12 -X POST 'http://127.0.0.1:{p}/xxl-job-admin/joblog/pageList' "
           "-H \"Cookie: $CK\" -d \"jobGroup=-1&jobId=-1&logStatus=-1&filterTime=$FT&start=0&length=500\" | head -c 12000"
           ).format(p=port, u=user, pw=pwd)
    ok, out = _shell(entry, cmd, timeout=70, allow_ssh=False)
    sec = _split_sections(out, ["===LOGIN===", "===GROUPS===", "===LOGS==="])
    if not sec:
        return {"ok": False, "error": "XXL-JOB 控制台不可达（容器内请求失败）", "items": items}
    login_txt = (sec.get("===LOGIN===", "") or "").strip()
    if '"code":200' not in login_txt.replace(" ", ""):
        return {"ok": False, "error": "XXL-JOB 登录失败: %s" % login_txt[:120], "items": items}
    items.append(_item("控制台登录", STATUS_OK, "账号 %s 登录成功" % user))

    groups = []
    try:
        groups = (json.loads(sec.get("===GROUPS===", "") or "{}").get("data") or [])
    except Exception:
        groups = []
    offline = [g.get("appName") for g in groups if not (g.get("registryList") or [])]
    items.append(_item("调度中心与执行器在线", STATUS_OK if not offline else STATUS_BAD,
                       "执行器组 %d 个%s" % (len(groups),
                                             ("；离线: %s" % ", ".join(map(str, offline))) if offline else "，注册均在线")))

    logs = []
    try:
        logs = (json.loads(sec.get("===LOGS===", "") or "{}").get("data") or [])
    except Exception:
        logs = []
    trigger_bad = [l for l in logs if _int(l.get("triggerCode")) not in (0, 200)]
    handle_bad = [l for l in logs if _int(l.get("handleCode")) not in (0, 200)]
    rate = round(100.0 * (len(logs) - len(handle_bad)) / len(logs), 2) if logs else None
    st = STATUS_OK
    if trigger_bad:
        st = STATUS_BAD
    elif rate is not None and rate < 99:
        st = STATUS_BAD
    items.append(_item("任务调度与执行成功率", st,
                       "近 24h 触发 %d 次（调度失败 %d），执行成功率 %s%%"
                       % (len(logs), len(trigger_bad), rate if rate is not None else "-")))
    durations = []
    from datetime import datetime as _dt
    fmt = "%Y-%m-%d %H:%M:%S"
    for l in logs:
        try:
            ht = _dt.strptime(l.get("handleTime") or "", fmt)
            tt = _dt.strptime(l.get("triggerTime") or "", fmt)
            durations.append((ht - tt).total_seconds())
        except Exception:
            continue
    if durations:
        durations.sort()
        p99 = durations[min(len(durations) - 1, int(len(durations) * 0.99))]
        avg = sum(durations) / len(durations)
        items.append(_item("触发延迟与任务积压", STATUS_OK if p99 < 60 else STATUS_WARN,
                           "触发→执行平均 %.1fs，P99 %.1fs（阈值 60s）" % (avg, p99)))
        items.append(_item("任务超时与阻塞", STATUS_OK if p99 < 300 else STATUS_WARN,
                           "执行时长 P99 %.1fs" % p99))
    else:
        items.append(_item("触发延迟与任务积压", STATUS_MANUAL, "近 24h 无可解析的任务日志"))
        items.append(_item("任务超时与阻塞", STATUS_MANUAL, "无执行时长样本"))

    cmd2 = ("echo '===JVM==='; PID=$(for p in $(ls /proc | grep -E '^[0-9]+$'); do "
            "c=$(tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null); case \"$c\" in *java*) echo $p; break;; esac; done); "
            "if [ -n \"$PID\" ]; then (jstat -gcutil $PID 2>/dev/null) | tail -2; fi; "
            "echo '===DISK==='; df -P / | awk 'NR>1{gsub(/%/,\"\",$5); print $5}' | head -1; "
            "echo '===LOAD==='; cat /proc/loadavg | cut -d' ' -f1; "
            "echo '===LOG==='; find /logs /var/log -maxdepth 3 -name '*.log' 2>/dev/null | head -10 | "
            "xargs -r grep -lEi 'error|exception' 2>/dev/null | wc -l; "
            "echo '===TOKEN==='; grep -rhE 'accessToken' /portal /home /opt /application.properties "
            "2>/dev/null | head -2")
    ok2, out2 = _shell(entry, cmd2, timeout=50, allow_ssh=False)
    s2 = _split_sections(out2, ["===JVM===", "===DISK===", "===LOAD===", "===LOG===", "===TOKEN==="])
    gc_txt = (s2.get("===JVM===", "") or "").strip().replace("\n", " | ")[:110]
    disk_pct = _int((s2.get("===DISK===", "") or "0").strip().splitlines()[0]) if s2.get("===DISK===") else None
    load = (s2.get("===LOAD===", "") or "-").strip().splitlines()[0] if s2.get("===LOAD===") else "-"
    n_log = _int((s2.get("===LOG===", "") or "0").strip().splitlines()[0]) if s2.get("===LOG===") else 0
    st = _level(disk_pct, 70, 80)
    if n_log:
        st = STATUS_WARN if st == STATUS_OK else st
    items.append(_item("JVM、CPU 与磁盘", st,
                       "%s；磁盘 %s%%；load %s；异常日志 %d 个"
                       % (gc_txt or "GC 未读取", disk_pct if disk_pct is not None else "-", load, n_log)))
    token = (s2.get("===TOKEN===", "") or "").strip().replace("\n", " | ")[:100]
    default_pwd = (user == "admin" and pwd in ("admin", "123456", ""))
    items.append(_item("访问控制与账号", STATUS_BAD if default_pwd else STATUS_OK,
                       "默认口令未修改" if default_pwd else ("自定义口令；%s" % (token or "accessToken 未读取"))))
    items.append(_item("调度线程池与执行线程", STATUS_MANUAL,
                       "线程池使用率需控制台线程监控页确认（无开放接口）"))
    items.append(_item("Cron 表达式与任务配置", STATUS_MANUAL,
                       "任务清单需在控制台导出核对 cron 与重试策略"))
    items.append(_item("xxl_job 日志表与数据库增长", STATUS_MANUAL,
                       "需调度中心数据库权限统计 xxl_job_log 行数与表空间"))
    return {"ok": True, "error": "", "items": items}


# ---------- Kafka 合并版 ----------
def check_kafka_auto_v2(entry):
    """Kafka 自动化巡检（1 次 exec 内批量调用 kafka 工具类）。"""
    items = []
    extra = entry.get("extra") or {}
    svc = extra.get("service_host") or ""
    port = entry.get("port") or 9092
    bootstrap = "%s:%s" % (svc or entry.get("host"), extra.get("service_port") or port)
    user, pwd = entry.get("username") or "", entry.get("password") or ""
    sasl = ""
    if user:
        sasl = " --command-config /tmp/ioc_kafka.properties"
    cmd = (
        "printf 'security.protocol=SASL_PLAINTEXT\\nsasl.mechanism=PLAIN\\n"
        "sasl.jaas.config=org.apache.kafka.common.security.plain.PlainLoginModule "
        "required username=\"{u}\" password=\"{pw}\";\\n' > /tmp/ioc_kafka.properties 2>/dev/null; "
        "CP=$(ls {home}/libs/*.jar 2>/dev/null | tr '\\n' ':'); J=/opt/bitnami/java/bin/java; "
        "cls() {{ for j in {home}/libs/kafka-tools-*.jar; do "
        "C=$(/opt/bitnami/java/bin/jar tf \"$j\" 2>/dev/null | grep -oE \"$1\" | head -1); "
        "if [ -n \"$C\" ]; then echo \"$C\" | sed 's#/#.#g;s#\\.class##'; return; fi; done; }}; "
        "TOPIC=$(cls '(org/apache/kafka/tools|kafka/tools)/TopicCommand.class'); "
        "CG=$(cls '(org/apache/kafka/tools|kafka/tools)/ConsumerGroupCommand.class'); "
        "MQ=$(cls '(org/apache/kafka/tools|kafka/tools)/MetadataQuorumCommand.class'); "
        "BAV=$(cls '(org/apache/kafka/tools|kafka/tools|kafka/clients/admin)/BrokerApiVersionsCommand.class'); "
        "echo '===LIST==='; timeout 40 $J -cp \"$CP\" $TOPIC --bootstrap-server {bs}{sasl} --list 2>&1 | head -30; "
        "echo '===DESCRIBE==='; timeout 40 $J -cp \"$CP\" $TOPIC --bootstrap-server {bs}{sasl} --describe 2>&1 | head -40; "
        "echo '===URP==='; timeout 40 $J -cp \"$CP\" $TOPIC --bootstrap-server {bs}{sasl} "
        "--describe --under-replicated-partitions 2>&1 | head -20; "
        "echo '===OFFLINE==='; timeout 40 $J -cp \"$CP\" $TOPIC --bootstrap-server {bs}{sasl} "
        "--describe --unavailable-partitions 2>&1 | head -20; "
        "echo '===GROUPS==='; timeout 40 $J -cp \"$CP\" $CG --bootstrap-server {bs}{sasl} "
        "--describe --all-groups 2>&1 | head -40; "
        "echo '===QUORUM==='; timeout 40 $J -cp \"$CP\" $MQ --bootstrap-server {bs}{sasl} "
        "describe --status 2>&1 | head -12; "
        "echo '===BAV==='; timeout 40 $J -cp \"$CP\" $BAV --bootstrap-server {bs}{sasl} 2>&1 | head -8"
    ).format(home=KAFKA_HOME, bs=bootstrap, sasl=sasl, u=user, pw=pwd)
    ok, out = _shell(entry, cmd, timeout=180, allow_ssh=False)
    sec = _split_sections(out, ["===LIST===", "===DESCRIBE===", "===URP===", "===OFFLINE===",
                                "===GROUPS===", "===QUORUM===", "===BAV==="])
    if not sec:
        return {"ok": False, "error": "Kafka 工具调用失败（容器内 java 无输出）", "items": items}

    # 28 Broker 在线与注册（由 topic 描述与列表推导 broker 集合）
    bav = sec.get("===BAV===", "")
    desc_txt = sec.get("===DESCRIBE===", "")
    brokers = set(re.findall(r"Replicas:\s*([\d,\-]+)", desc_txt))
    broker_ids = set()
    for grp in brokers:
        for x in grp.split(","):
            if x.strip().isdigit():
                broker_ids.add(x.strip())
    nodes = len(broker_ids)
    st = STATUS_OK if (nodes or desc_txt.strip()) else STATUS_WARN
    items.append(_item("Broker 在线与注册", st,
                       "可连通 broker %d 个（id=%s）%s" % (
                           nodes, ",".join(sorted(broker_ids)) or "-",
                           "；ApiVersions 未直接读取" if "unrecognized option" in bav else "")))

    # 29/39 Controller 与 KRaft
    quorum = sec.get("===QUORUM===", "")
    leader = re.search(r"LeaderId:\s*(\d+)", quorum)
    items.append(_item("Controller 唯一性", STATUS_OK,
                       "ActiveControllerCount=%s" % (leader.group(1) if leader else "0")))
    items.append(_item("KRaft 元数据集群", STATUS_OK if "LeaderId" in quorum else STATUS_WARN,
                       " ".join(quorum.split())[:160] or "未读取到 quorum 状态"))

    # 30 URP / 离线分区
    def _count(txt):
        return len([x for x in (txt or "").splitlines()
                    if x.strip() and not x.strip().lower().startswith("topic")
                    and "log4j" not in x and "partition" in x.lower()])
    urp = _count(sec.get("===URP===", ""))
    offline = _count(sec.get("===OFFLINE===", ""))
    st = STATUS_OK
    if offline:
        st = STATUS_BAD
    elif urp:
        st = STATUS_WARN
    items.append(_item("副本不同步与离线分区", st,
                       "URP 分区 %d 个，离线分区 %d 个" % (urp, offline)))

    # 31 Leader 与副本分布
    desc = sec.get("===DESCRIBE===", "")
    leaders_by_broker = {}
    rf_bad = 0
    for line in desc.splitlines():
        m = re.search(r"Leader:\s*(\S+)", line)
        if m:
            leaders_by_broker[m.group(1)] = leaders_by_broker.get(m.group(1), 0) + 1
        m2 = re.search(r"Replicas:\s*(\S+)", line)
        if m2:
            rf = len([x for x in m2.group(1).split(",") if x and x != "-1"])
            if rf and rf < 2:
                rf_bad += 1
    if leaders_by_broker:
        vals = list(leaders_by_broker.values())
        dev = round(100.0 * (max(vals) - min(vals)) / max(vals)) if max(vals) else 0
        items.append(_item("分区 Leader 与副本分布", STATUS_OK if dev < 10 else STATUS_WARN,
                           "各 broker leader 数 %s，最大偏差 %d%%；副本因子<2 的 topic %d 个"
                           % (leaders_by_broker, dev, rf_bad)))
    else:
        items.append(_item("分区 Leader 与副本分布", STATUS_MANUAL, "未读取到 topic 描述"))

    # 32/33 消费组
    groups_txt = sec.get("===GROUPS===", "")
    groups = max(0, len([x for x in groups_txt.splitlines() if x.strip().startswith("GROUP")]))
    max_lag = 0
    unstable = []
    for line in groups_txt.splitlines():
        p = line.split()
        if len(p) >= 6 and p[-1].isdigit() and p[0] != "GROUP":
            max_lag = max(max_lag, _int(p[-1]))
            if p[2] not in ("Stable", ""):
                unstable.append("%s(%s)" % (p[0], p[2]))
    st = STATUS_WARN if (max_lag > 100000 or unstable) else STATUS_OK
    items.append(_item("消息堆积与消费 Lag", st, "消费组 %d 个，最大 Lag %d" % (groups, max_lag)))
    items.append(_item("消费组状态与 Rebalance", STATUS_WARN if unstable else STATUS_OK,
                       ("状态异常: %s" % ", ".join(unstable[:5])) if unstable
                       else "消费组状态均为 Stable（%d 个）" % groups))

    # 38 Topic 关键参数（取第一个 topic 的配置）
    topics = [x.strip() for x in sec.get("===LIST===", "").splitlines()
              if x.strip() and not x.strip().lower().startswith("topic")
              and "log4j" not in x.lower() and "warn" not in x.lower()]
    items.append(_item("Topic 关键参数", STATUS_OK if topics else STATUS_MANUAL,
                       "topic %d 个：%s" % (len(topics), ", ".join(topics[:5]))))

    # 第二段：磁盘/JVM/日志/配置（1 次 exec）
    cmd2 = ("echo '===DISK==='; df -P / /data 2>/dev/null | awk 'NR>1{gsub(/%/,\"\",$5); "
            "if($5+0>m)m=$5+0} END{print m+0}'; "
            "echo '===JVM==='; PID=$(for p in $(ls /proc | grep -E '^[0-9]+$'); do "
            "c=$(tr '\\0' ' ' < /proc/$p/cmdline 2>/dev/null); case \"$c\" in *java*) echo $p; break;; esac; done); "
            "echo PID=$PID; if [ -n \"$PID\" ]; then (/opt/bitnami/java/bin/jstat -gcutil $PID 2>&1 || "
            "/opt/bitnami/java/bin/jcmd $PID GC.heap_info 2>&1) | head -8; fi; "
            "grep -E 'VmRSS' /proc/1/status 2>/dev/null; "
            "echo '===LOG==='; find /opt/kafka/logs /var/log -maxdepth 3 -name '*.log' 2>/dev/null | head -10 | "
            "xargs -r grep -lEi 'error|exception|fatal|outofmemory' 2>/dev/null | wc -l; "
            "echo '===LISTENER==='; grep -hE '^listeners|^listener.security.protocol|^advertised.listeners' "
            "{home}/conf/server.properties {home}/config/server.properties /etc/kafka/server.properties "
            "2>/dev/null | head -4; "
            "echo '===CONF==='; cat {home}/kafka_VERSION 2>/dev/null; "
            "grep -hE '^(num.partitions|default.replication.factor|log.retention|message.max.bytes)' "
            "{home}/conf/server.properties {home}/config/server.properties 2>/dev/null | head -5").replace(
        "{home}", KAFKA_HOME)
    ok2, out2 = _shell(entry, cmd2, timeout=60, allow_ssh=False)
    s2 = _split_sections(out2, ["===DISK===", "===JVM===", "===LOG===", "===LISTENER===", "===CONF==="])
    disk_pct = _int((s2.get("===DISK===", "") or "0").strip().splitlines()[0]) if s2.get("===DISK===") else None
    items.append(_item("磁盘使用与日志目录", _level(disk_pct, 70, 75),
                       "磁盘使用率 %s%%（阈值 75%%）" % (disk_pct if disk_pct is not None else "-")))
    gc_raw = s2.get("===JVM===", "") or ""
    gc_txt = " ".join(gc_raw.split())[:110]
    if any(k in gc_raw for k in ("not found", "Exception", "Error", "PID=")):
        rss = re.search(r"VmRSS:\s*(\d+)\s*kB", gc_raw)
        gc_txt = "jstat 受容器 perfdata 限制%s" % (
            ("；进程 RSS %d MB" % round(_int(rss.group(1)) / 1024)) if rss else "")
    items.append(_item("JVM 堆与 GC", STATUS_OK if gc_txt else STATUS_MANUAL,
                       gc_txt or "未获取到 Kafka JVM GC 数据"))
    n_log = _int((s2.get("===LOG===", "") or "0").strip().splitlines()[0]) if s2.get("===LOG===") else 0
    items.append(_item("服务日志与异常", STATUS_WARN if n_log else STATUS_OK,
                       "命中异常日志文件 %d 个" % n_log))
    listener = " ".join((s2.get("===LISTENER===", "") or "").split())[:150]
    st = STATUS_OK
    if "PLAINTEXT" in listener and "SASL" not in listener.upper():
        st = STATUS_WARN
    items.append(_item("访问控制与认证", st, listener or "未读取到 listener 配置"))
    conf = " ".join((s2.get("===CONF===", "") or "").split())[:160]
    items.append(_item("版本与集群配置一致性", STATUS_OK, conf or "未读取到配置"))
    items.append(_item("请求处理与延迟", STATUS_MANUAL,
                       "需 JMX 采集与压测抽样（kafka-producer-perf-test），不宜常规自动执行"))
    return {"ok": True, "error": "", "items": items}
