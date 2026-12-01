# -*- coding: utf-8 -*-
"""
巡检报告元数据存储（MySQL 8），替代 index.json。
HTML/XLSX 仍落在 storage_dir 目录。
"""
import json
import os
import threading
from contextlib import contextmanager
from datetime import datetime

import pymysql
from pymysql.cursors import DictCursor

_db_lock = threading.Lock()

SCHEMA_VERSION = 1

MYSQL_INIT_STATEMENTS = [
    """CREATE TABLE IF NOT EXISTS schema_version (
        version INT NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS patrol_source (
        id INT AUTO_INCREMENT PRIMARY KEY,
        source_system VARCHAR(255) NOT NULL,
        source_dir VARCHAR(128) NOT NULL,
        ops_project_code VARCHAR(64) NULL,
        created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL,
        UNIQUE KEY uk_source_dir (source_dir)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS patrol_report (
        id CHAR(36) PRIMARY KEY,
        source_id INT NOT NULL,
        event_id VARCHAR(128) NULL,
        inspection_time DATETIME NULL,
        received_at DATETIME NOT NULL,
        client_ip VARCHAR(64) NULL,
        filename VARCHAR(255) NOT NULL,
        stored_rel VARCHAR(512) NOT NULL,
        file_size INT NOT NULL DEFAULT 0,
        content_type VARCHAR(128) NULL,
        format VARCHAR(16) NULL,
        alert_type VARCHAR(64) NULL,
        ops_project_code VARCHAR(64) NULL,
        meta_json MEDIUMTEXT NULL,
        has_abnormal TINYINT NOT NULL DEFAULT 0,
        total_abnormal INT NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL,
        KEY idx_report_source_received (source_id, received_at),
        KEY idx_report_received (received_at),
        KEY idx_report_event (event_id),
        CONSTRAINT fk_report_source FOREIGN KEY (source_id)
            REFERENCES patrol_source(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS patrol_report_metric (
        id INT AUTO_INCREMENT PRIMARY KEY,
        report_id CHAR(36) NOT NULL,
        source_id INT NOT NULL,
        category VARCHAR(32) NOT NULL,
        label VARCHAR(32) NOT NULL,
        total_count INT NOT NULL DEFAULT 0,
        normal_count INT NOT NULL DEFAULT 0,
        abnormal_count INT NOT NULL DEFAULT 0,
        received_at DATETIME NOT NULL,
        KEY idx_metric_source_cat_time (source_id, category, received_at),
        CONSTRAINT fk_metric_report FOREIGN KEY (report_id)
            REFERENCES patrol_report(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    """CREATE TABLE IF NOT EXISTS patrol_cert_alert (
        id INT AUTO_INCREMENT PRIMARY KEY,
        report_id CHAR(36) NOT NULL,
        source_id INT NOT NULL,
        cluster VARCHAR(128) NULL,
        user_name VARCHAR(128) NULL,
        days_left INT NULL,
        not_after VARCHAR(64) NULL,
        received_at DATETIME NOT NULL,
        KEY idx_cert_report (report_id),
        CONSTRAINT fk_cert_report FOREIGN KEY (report_id)
            REFERENCES patrol_report(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
]


def _now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _db_params(cfg):
    d = cfg.get("database") if isinstance(cfg.get("database"), dict) else {}
    return {
        "host": (d.get("host") or "127.0.0.1").strip(),
        "port": int(d.get("port") or 3306),
        "user": (d.get("user") or "patrol").strip(),
        "password": d.get("password") or "",
        "database": (d.get("database") or "patrol_reports").strip(),
        "charset": (d.get("charset") or "utf8mb4").strip(),
    }


def _mysql_connect_kwargs(cfg, use_database=True, autocommit=False):
    """
    PyMySQL 1.4.x 连接参数（无 JDBC 的 allowPublicKeyRetrieval，会自动向服务端索取公钥）。
    - ssl_disabled=True：内网不用 TLS；非 SSL 下 caching_sha2 需安装 cryptography
    - server_public_key：可选，预置公钥避免二次握手
    """
    p = _db_params(cfg)
    d = cfg.get("database") if isinstance(cfg.get("database"), dict) else {}
    kwargs = {
        "host": p["host"],
        "port": p["port"],
        "user": p["user"],
        "password": p["password"],
        "charset": p["charset"],
        "cursorclass": DictCursor,
        "autocommit": autocommit,
        "connect_timeout": int(d.get("connect_timeout") or 15),
        "read_timeout": int(d.get("read_timeout") or 30),
        "write_timeout": int(d.get("write_timeout") or 30),
        "ssl_disabled": bool(d.get("ssl_disabled", True)),
    }
    spk = d.get("server_public_key")
    if spk and str(spk).strip():
        kwargs["server_public_key"] = str(spk).strip().encode() if isinstance(spk, str) else spk
    if use_database:
        kwargs["database"] = p["database"]
    if not kwargs["ssl_disabled"] and d.get("ssl"):
        kwargs["ssl"] = d["ssl"]
    return kwargs


def resolve_db_path(app_dir, cfg):
    """兼容旧调用：返回连接描述。"""
    p = _db_params(cfg)
    return f"mysql://{p['user']}@{p['host']}:{p['port']}/{p['database']}"


def _connect_server(cfg):
    """连接 MySQL 实例（不指定库），用于建库。"""
    return pymysql.connect(**_mysql_connect_kwargs(cfg, use_database=False, autocommit=True))


@contextmanager
def _connection(cfg):
    conn = pymysql.connect(**_mysql_connect_kwargs(cfg, use_database=True, autocommit=False))
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(app_dir, cfg):
    p = _db_params(cfg)
    db_name = p["database"]
    with _db_lock:
        srv = _connect_server(cfg)
        try:
            with srv.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
        finally:
            srv.close()

        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                for stmt in MYSQL_INIT_STATEMENTS:
                    cur.execute(stmt)
                cur.execute("SELECT version FROM schema_version LIMIT 1")
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO schema_version(version) VALUES (%s)",
                        (SCHEMA_VERSION,),
                    )


def _summary_stats(summary):
    if not isinstance(summary, dict):
        return 0, 0, [], []
    labels = {
        "host": "主机",
        "middleware": "中间件",
        "k8s": "K8S",
        "database": "数据库",
    }
    metrics = []
    total_ab = 0
    for key, label in labels.items():
        block = summary.get(key) or {}
        ab = int(block.get("abnormal", 0) or 0)
        metrics.append({
            "category": key,
            "label": label,
            "total_count": int(block.get("total", 0) or 0),
            "normal_count": int(block.get("normal", 0) or 0),
            "abnormal_count": ab,
        })
        total_ab += ab
    cert_items = []
    ce = summary.get("k8s_cert_expiry") or {}
    for it in ce.get("items") or []:
        if not isinstance(it, dict):
            continue
        cert_items.append({
            "cluster": str(it.get("cluster") or ""),
            "user_name": str(it.get("user") or ""),
            "days_left": int(it.get("days_left", 0) or 0),
            "not_after": str(it.get("not_after") or ""),
        })
    cert_n = len(cert_items) or int(ce.get("alert_count", 0) or 0)
    total_ab += cert_n
    if cert_n > 0:
        metrics.append({
            "category": "k8s_cert",
            "label": "K8S证书",
            "total_count": cert_n,
            "normal_count": 0,
            "abnormal_count": cert_n,
        })
    has_ab = 1 if total_ab > 0 else 0
    return has_ab, total_ab, metrics, cert_items


def _upsert_source(cur, source_system, source_dir, ops_project_code=None):
    now = _now_str()
    cur.execute(
        "SELECT id FROM patrol_source WHERE source_dir = %s",
        (source_dir,),
    )
    row = cur.fetchone()
    if row:
        cur.execute(
            """UPDATE patrol_source SET source_system=%s, ops_project_code=%s,
               updated_at=%s WHERE id=%s""",
            (source_system, ops_project_code, now, row["id"]),
        )
        return int(row["id"])
    cur.execute(
        """INSERT INTO patrol_source(source_system, source_dir, ops_project_code, created_at, updated_at)
           VALUES (%s,%s,%s,%s,%s)""",
        (source_system, source_dir, ops_project_code, now, now),
    )
    return int(cur.lastrowid)


def insert_report(app_dir, cfg, record, meta, source_system, source_dir):
    summary = (meta or {}).get("summary") or {}
    has_ab, total_ab, metrics, cert_items = _summary_stats(summary)
    ops_code = (meta or {}).get("opsProjectCode") or ""
    if not ops_code and isinstance(meta, dict):
        extra = meta.get("payload_extra")
        if isinstance(extra, dict):
            ops_code = extra.get("opsProjectCode") or ""

    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                source_id = _upsert_source(cur, source_system, source_dir, ops_code or None)
                received_at = record.get("received_at") or _now_str()
                meta_json = json.dumps(meta, ensure_ascii=False)
                cur.execute(
                    """INSERT INTO patrol_report(
                        id, source_id, event_id, inspection_time, received_at, client_ip,
                        filename, stored_rel, file_size, content_type, format, alert_type,
                        ops_project_code, meta_json, has_abnormal, total_abnormal, created_at
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        record["id"],
                        source_id,
                        (meta or {}).get("eventId"),
                        (meta or {}).get("inspectionTime"),
                        received_at,
                        record.get("client_ip"),
                        record.get("filename"),
                        record.get("stored_rel"),
                        int(record.get("size") or 0),
                        record.get("content_type"),
                        (meta or {}).get("format"),
                        (meta or {}).get("alertType"),
                        ops_code or None,
                        meta_json,
                        has_ab,
                        total_ab,
                        _now_str(),
                    ),
                )
                for m in metrics:
                    cur.execute(
                        """INSERT INTO patrol_report_metric(
                            report_id, source_id, category, label,
                            total_count, normal_count, abnormal_count, received_at
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                        (
                            record["id"],
                            source_id,
                            m["category"],
                            m["label"],
                            m["total_count"],
                            m["normal_count"],
                            m["abnormal_count"],
                            received_at,
                        ),
                    )
                for c in cert_items:
                    cur.execute(
                        """INSERT INTO patrol_cert_alert(
                            report_id, source_id, cluster, user_name, days_left, not_after, received_at
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (
                            record["id"],
                            source_id,
                            c["cluster"],
                            c["user_name"],
                            c["days_left"],
                            c["not_after"],
                            received_at,
                        ),
                    )

    out = dict(record)
    out["source_system"] = source_system
    out["source_dir"] = source_dir
    out["meta"] = meta
    return out


def _normalize_row(row):
    if not row:
        return None
    if "received_at" in row and row["received_at"] is not None:
        row = dict(row)
        ra = row["received_at"]
        if isinstance(ra, datetime):
            row["received_at"] = ra.strftime("%Y-%m-%d %H:%M:%S")
    return row


def _row_to_report(row, include_meta=True):
    row = _normalize_row(row)
    if not row:
        return None
    d = {
        "id": row["id"],
        "source_system": row["source_system"],
        "source_dir": row["source_dir"],
        "filename": row["filename"],
        "stored_rel": row["stored_rel"],
        "stored_name": os.path.basename(row["stored_rel"] or ""),
        "size": row["file_size"],
        "received_at": row["received_at"],
        "client_ip": row["client_ip"],
        "content_type": row["content_type"],
        "has_abnormal": bool(row["has_abnormal"]),
        "total_abnormal": row["total_abnormal"],
        "event_id": row["event_id"],
        "inspection_time": row.get("inspection_time"),
    }
    if include_meta and row.get("meta_json"):
        try:
            d["meta"] = json.loads(row["meta_json"])
        except Exception:
            d["meta"] = {}
    return d


def find_report_by_id(app_dir, cfg, report_id):
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT r.*, s.source_system, s.source_dir
                       FROM patrol_report r
                       JOIN patrol_source s ON s.id = r.source_id
                       WHERE r.id = %s""",
                    (report_id,),
                )
                return _row_to_report(cur.fetchone())


def list_reports(app_dir, cfg, limit=50, source_system=None):
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                sql = """SELECT r.*, s.source_system, s.source_dir
                         FROM patrol_report r
                         JOIN patrol_source s ON s.id = r.source_id"""
                params = []
                if source_system:
                    sql += " WHERE s.source_system = %s OR s.source_dir = %s"
                    params.extend([source_system, source_system])
                sql += " ORDER BY r.received_at DESC LIMIT %s"
                params.append(limit)
                cur.execute(sql, params)
                return [_row_to_report(r) for r in cur.fetchall()]


def get_source_by_dir(app_dir, cfg, source_dir):
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, source_system, source_dir FROM patrol_source WHERE source_dir = %s",
                    (source_dir,),
                )
                row = cur.fetchone()
                return dict(row) if row else None


def list_reports_by_dir(app_dir, cfg, source_dir, limit=200, day=None):
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                sql = """SELECT r.*, s.source_system, s.source_dir
                         FROM patrol_report r
                         JOIN patrol_source s ON s.id = r.source_id
                         WHERE s.source_dir = %s"""
                params = [source_dir]
                if day:
                    sql += " AND DATE(r.received_at) = %s"
                    params.append(day)
                sql += " ORDER BY r.received_at DESC LIMIT %s"
                params.append(limit)
                cur.execute(sql, tuple(params))
                return [_row_to_report(r) for r in cur.fetchall()]


def list_source_overviews(app_dir, cfg, day=None):
    """day: YYYY-MM-DD，仅统计/展示该日期的报告；无 day 时保持全量逻辑。"""
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, source_system, source_dir FROM patrol_source ORDER BY updated_at DESC"
                )
                sources = cur.fetchall()
                overviews = []
                for s in sources:
                    if day:
                        cur.execute(
                            """SELECT r.received_at, r.has_abnormal, r.total_abnormal, r.meta_json
                               FROM patrol_report r
                               WHERE r.source_id = %s AND DATE(r.received_at) = %s
                               ORDER BY r.received_at DESC LIMIT 1""",
                            (s["id"], day),
                        )
                        latest = _normalize_row(cur.fetchone())
                        cur.execute(
                            """SELECT COUNT(*) AS c FROM patrol_report
                               WHERE source_id = %s AND DATE(received_at) = %s""",
                            (s["id"], day),
                        )
                    else:
                        cur.execute(
                            """SELECT r.received_at, r.has_abnormal, r.total_abnormal, r.meta_json
                               FROM patrol_report r WHERE r.source_id = %s
                               ORDER BY r.received_at DESC LIMIT 1""",
                            (s["id"],),
                        )
                        latest = _normalize_row(cur.fetchone())
                        cur.execute(
                            "SELECT COUNT(*) AS c FROM patrol_report WHERE source_id = %s",
                            (s["id"],),
                        )
                    cnt = cur.fetchone()["c"]
                    if day and cnt == 0:
                        continue
                    summary = {}
                    if latest and latest.get("meta_json"):
                        try:
                            summary = json.loads(latest["meta_json"]).get("summary") or {}
                        except Exception:
                            pass
                    latest_at = (latest.get("received_at") if latest else None) or "-"
                    overviews.append({
                        "source_id": s["id"],
                        "dir_name": s["source_dir"],
                        "source_system": s["source_system"],
                        "report_count": cnt,
                        "latest_at": latest_at,
                        "latest_summary": summary,
                        "has_abnormal": bool(latest["has_abnormal"]) if latest else False,
                        "total_abnormal": int(latest["total_abnormal"] or 0) if latest else 0,
                    })
                overviews.sort(key=lambda x: x["latest_at"], reverse=True)
                return overviews


def get_metrics_for_report(app_dir, cfg, report_id):
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT category, label, total_count, normal_count, abnormal_count
                       FROM patrol_report_metric WHERE report_id = %s""",
                    (report_id,),
                )
                return [dict(r) for r in cur.fetchall()]


def dashboard_summary(app_dir, cfg, days=7, source_dir=None):
    days = max(min(int(days or 7), 90), 1)
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                src_filter = ""
                params = [days]
                if source_dir:
                    src_filter = " AND s.source_dir = %s"
                    params.append(source_dir)
                cur.execute(
                    f"""SELECT DATE(r.received_at) AS day,
                               COUNT(*) AS report_count,
                               SUM(r.has_abnormal) AS abnormal_reports,
                               SUM(r.total_abnormal) AS total_abnormal_items
                        FROM patrol_report r
                        JOIN patrol_source s ON s.id = r.source_id
                        WHERE r.received_at >= DATE_SUB(NOW(), INTERVAL %s DAY){src_filter}
                        GROUP BY DATE(r.received_at)
                        ORDER BY day""",
                    params,
                )
                daily = cur.fetchall()
                cur.execute(
                    f"""SELECT m.category, m.label,
                               SUM(m.abnormal_count) AS abnormal_sum,
                               COUNT(DISTINCT m.report_id) AS report_cnt
                        FROM patrol_report_metric m
                        JOIN patrol_source s ON s.id = m.source_id
                        WHERE m.received_at >= DATE_SUB(NOW(), INTERVAL %s DAY){src_filter}
                        GROUP BY m.category, m.label
                        ORDER BY abnormal_sum DESC""",
                    params,
                )
                by_cat = cur.fetchall()
                return {
                    "days": days,
                    "daily": [dict(r) for r in daily],
                    "by_category": [dict(r) for r in by_cat],
                }


def cleanup_expired(app_dir, cfg, storage_base, cutoff_dt, safe_unlink_fn, resolve_path_fn):
    cutoff = cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")
    deleted_files = 0
    deleted_records = 0
    with _db_lock:
        with _connection(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """SELECT r.id, r.stored_rel, s.source_dir
                       FROM patrol_report r
                       JOIN patrol_source s ON s.id = r.source_id
                       WHERE r.received_at < %s""",
                    (cutoff,),
                )
                rows = cur.fetchall()
                for row in rows:
                    path = resolve_path_fn(storage_base, row["source_dir"], row["stored_rel"])
                    if path and safe_unlink_fn(path):
                        deleted_files += 1
                cur.execute(
                    "DELETE FROM patrol_report WHERE received_at < %s",
                    (cutoff,),
                )
                deleted_records = cur.rowcount
    return deleted_files, deleted_records


def migrate_json_indexes(app_dir, cfg, storage_base, load_index_fn, parse_received_at_fn):
    imported = 0
    skipped = 0
    try:
        names = os.listdir(storage_base)
    except OSError:
        return {"imported": 0, "skipped": 0}
    for dir_name in names:
        system_dir = os.path.join(storage_base, dir_name)
        if os.path.isfile(system_dir) and dir_name == "index.json":
            system_dir = storage_base
            dir_name = ""
        elif not os.path.isdir(system_dir):
            continue
        items = load_index_fn(system_dir if dir_name else storage_base)
        for r in items:
            if not isinstance(r, dict) or not r.get("id"):
                continue
            if find_report_by_id(app_dir, cfg, r["id"]):
                skipped += 1
                continue
            meta = r.get("meta") if isinstance(r.get("meta"), dict) else {}
            source_system = r.get("source_system") or meta.get("sourceSystem") or dir_name or "unknown"
            sd = r.get("source_dir") or dir_name or "unknown"
            insert_report(app_dir, cfg, r, meta, source_system, sd)
            imported += 1
    return {"imported": imported, "skipped": skipped}