# -*- coding: utf-8 -*-
"""
巡检报告接收服务（公网部署请阅读 README 安全配置）。
"""
import json
import logging
import os
import re
import sys
import threading
import uuid
from datetime import datetime, timedelta
from functools import wraps

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    HAS_SCHEDULER = True
except ImportError:
    HAS_SCHEDULER = False
    BackgroundScheduler = None

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file
from urllib.parse import quote
from werkzeug.exceptions import RequestEntityTooLarge

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import db_store as db  # noqa: E402

from report_common.security import (  # noqa: E402
    RateLimiter,
    ReplayGuard,
    client_ip_from_request,
    ip_allowed,
    is_valid_uuid,
    safe_filename,
    allowed_extension,
    secure_compare,
    validate_report_content,
    verify_upload_signature,
)

CONFIG_PATH = os.path.join(APP_DIR, "config.json")

log = logging.getLogger("report_receiver")

app = Flask(__name__)
_config = None
_rate_limiter = RateLimiter()
_replay_guard = ReplayGuard(max_entries=8000)
_cleanup_scheduler = None
_cleanup_lock = threading.Lock()
_last_cleanup_result = {"at": None, "ok": None, "message": "", "deleted_files": 0, "deleted_records": 0}


def load_config():
    global _config
    if _config is not None:
        return _config
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            _config = json.load(f)
    else:
        _config = {}
    _apply_env_db_overrides(_config)
    _apply_flask_limits(_config)
    return _config


def _apply_env_db_overrides(cfg):
    """允许用环境变量覆盖 database.host 等（Docker Compose 常用）。"""
    db = cfg.get("database")
    if not isinstance(db, dict):
        db = {}
        cfg["database"] = db
    mapping = {
        "host": "PATROL_DB_HOST",
        "port": "PATROL_DB_PORT",
        "user": "PATROL_DB_USER",
        "password": "PATROL_DB_PASSWORD",
        "database": "PATROL_DB_NAME",
    }
    for key, env_key in mapping.items():
        val = os.environ.get(env_key)
        if val is not None and str(val).strip() != "":
            db[key] = int(val) if key == "port" else str(val).strip()


def reload_config():
    global _config
    _config = None
    return load_config()


def _sec(cfg):
    s = cfg.get("security")
    return s if isinstance(s, dict) else {}


def _apply_flask_limits(cfg):
    max_mb = int(cfg.get("max_upload_mb") or 50)
    app.config["MAX_CONTENT_LENGTH"] = max_mb * 1024 * 1024


def _storage_dir():
    cfg = load_config()
    rel = (cfg.get("storage_dir") or "storage/reports").strip()
    path = rel if os.path.isabs(rel) else os.path.join(APP_DIR, rel)
    os.makedirs(path, exist_ok=True)
    return os.path.realpath(path)


def _source_system_from_meta(meta):
    if not isinstance(meta, dict):
        return "unknown"
    s = (meta.get("sourceSystem") or meta.get("source_system") or "").strip()
    return s or "unknown"


def _safe_dir_name(name):
    """将 sourceSystem 转为安全目录名。"""
    name = (name or "unknown").strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = name.strip(". ") or "unknown"
    return name[:128]


def _system_storage_dir(source_system):
    """按 source_system 建目录（已存在则复用），返回 (绝对路径, 目录名)。"""
    base = _storage_dir()
    dir_name = _safe_dir_name(source_system)
    path = os.path.realpath(os.path.join(base, dir_name))
    if not path.startswith(base):
        raise ValueError("非法 source_system 目录名")
    os.makedirs(path, exist_ok=True)
    return path, dir_name


def _db_cfg():
    return load_config()


def _init_storage():
    cfg = _db_cfg()
    db.init_database(APP_DIR, cfg)
    db_cfg = cfg.get("database") or {}
    if db_cfg.get("migrate_json_on_startup", True):
        def _load_legacy_index(system_dir):
            p = os.path.join(system_dir, "index.json")
            if not os.path.exists(p):
                return []
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return data if isinstance(data, list) else []
            except Exception:
                return []

        res = db.migrate_json_indexes(
            APP_DIR, cfg, _storage_dir(), _load_legacy_index, _parse_received_at
        )
        if res.get("imported"):
            print(f"[database] 已从 index.json 导入 {res['imported']} 条记录")


def _report_path_from_record(record, base=None):
    base = base or _storage_dir()
    rel = (record.get("stored_rel") or "").strip()
    if rel and ".." not in rel and not rel.startswith("/"):
        path = os.path.realpath(os.path.join(base, rel))
        if path.startswith(base) and os.path.isfile(path):
            return path
    dir_name = record.get("source_dir") or ""
    sn = record.get("stored_name") or ""
    if sn and ".." not in sn:
        try:
            return _report_file_path(dir_name, sn)
        except ValueError:
            pass
    return None


def _find_report(report_id):
    r = db.find_report_by_id(APP_DIR, _db_cfg(), report_id)
    if not r:
        return None, None
    path = _report_path_from_record(r)
    if path:
        return r, path
    return None, None


def _report_file_path(dir_name, stored_name):
    base = _storage_dir()
    path = os.path.realpath(os.path.join(base, dir_name, stored_name))
    if not path.startswith(base):
        raise ValueError("非法存储路径")
    return path


def _cleanup_settings():
    cfg = load_config()
    c = cfg.get("cleanup") or {}
    if not isinstance(c, dict):
        c = {}
    return {
        "enabled": bool(c.get("enabled", True)),
        "retention_days": max(int(c.get("retention_days") or 7), 1),
        "run_interval_hours": max(int(c.get("run_interval_hours") or 24), 1),
        "run_on_startup": bool(c.get("run_on_startup", True)),
    }


def _parse_received_at(value):
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(str(value).strip(), fmt)
        except ValueError:
            continue
    return None


def _file_mtime_dt(path):
    try:
        return datetime.fromtimestamp(os.path.getmtime(path))
    except OSError:
        return None


def _is_expired(when, cutoff):
    if when is None:
        return False
    return when < cutoff


def _safe_unlink(path):
    try:
        if path and os.path.isfile(path):
            os.remove(path)
            return True
    except OSError:
        pass
    return False


def _is_report_filename(name):
    low = (name or "").lower()
    return low.endswith(".html") or low.endswith(".htm") or low.endswith(".xlsx")


def _resolve_path_for_cleanup(base, dir_name, stored_rel):
    rel = (stored_rel or "").strip()
    if not rel or ".." in rel:
        return None
    path = os.path.realpath(os.path.join(base, rel))
    if path.startswith(base) and os.path.isfile(path):
        return path
    return None


def _run_storage_cleanup_impl():
    """删除超过 retention_days 的数据库记录及对应报告文件。"""
    global _last_cleanup_result
    settings = _cleanup_settings()
    if not settings["enabled"]:
        result = {
            "ok": True,
            "skipped": True,
            "reason": "cleanup 未启用",
            "retention_days": settings["retention_days"],
        }
        _last_cleanup_result = {
            "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ok": True,
            "message": result["reason"],
            "deleted_files": 0,
            "deleted_records": 0,
        }
        return result

    cutoff = datetime.now() - timedelta(days=settings["retention_days"])
    base = _storage_dir()
    cfg = _db_cfg()

    try:
        deleted_files, deleted_records = db.cleanup_expired(
            APP_DIR,
            cfg,
            base,
            cutoff,
            _safe_unlink,
            _resolve_path_for_cleanup,
        )
        # 清理无 DB 记录的陈旧孤立文件
        for name in os.listdir(base):
            full = os.path.join(base, name)
            if os.path.isdir(full):
                for fn in os.listdir(full):
                    if fn == "index.json" or not _is_report_filename(fn):
                        if fn == "index.json":
                            _safe_unlink(os.path.join(full, fn))
                        continue
                    fp = os.path.join(full, fn)
                    when = _file_mtime_dt(fp)
                    if _is_expired(when, cutoff) and _safe_unlink(fp):
                        deleted_files += 1
            elif _is_report_filename(name):
                when = _file_mtime_dt(full)
                if _is_expired(when, cutoff) and _safe_unlink(full):
                    deleted_files += 1
    except OSError as e:
        result = {"ok": False, "error": str(e)}
        _last_cleanup_result = {
            "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "ok": False,
            "message": str(e),
            "deleted_files": 0,
            "deleted_records": 0,
        }
        return result

    msg = f"清理完成：删除 {deleted_files} 个文件、{deleted_records} 条库记录（保留 {settings['retention_days']} 天）"
    result = {
        "ok": True,
        "retention_days": settings["retention_days"],
        "cutoff": cutoff.strftime("%Y-%m-%d %H:%M:%S"),
        "deleted_files": deleted_files,
        "deleted_records": deleted_records,
    }
    _last_cleanup_result = {
        "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ok": True,
        "message": msg,
        "deleted_files": deleted_files,
        "deleted_records": deleted_records,
    }
    print(f"[cleanup] {msg}")
    return result


def run_storage_cleanup():
    with _cleanup_lock:
        return _run_storage_cleanup_impl()


def _scheduled_cleanup_job():
    run_storage_cleanup()


def _start_cleanup_scheduler():
    global _cleanup_scheduler
    settings = _cleanup_settings()
    if not settings["enabled"]:
        return
    if not HAS_SCHEDULER:
        print("[cleanup] 未安装 APScheduler，跳过定时清理（pip install APScheduler）")
        return
    if _cleanup_scheduler is not None:
        try:
            _cleanup_scheduler.shutdown(wait=False)
        except Exception:
            pass
    hours = settings["run_interval_hours"]
    _cleanup_scheduler = BackgroundScheduler()
    _cleanup_scheduler.add_job(
        _scheduled_cleanup_job,
        "interval",
        hours=hours,
        id="report_receiver_cleanup",
        replace_existing=True,
    )
    _cleanup_scheduler.start()
    print(f"[cleanup] 定时清理已启动：每 {hours} 小时，保留 {settings['retention_days']} 天")
    if settings["run_on_startup"]:
        _scheduled_cleanup_job()


_SUMMARY_KEYS = (
    ("host", "主机"),
    ("middleware", "中间件"),
    ("k8s", "K8S"),
    ("database", "数据库"),
)


def _parse_summary_issues(summary):
    """从 meta.summary 提取异常维度，供界面展示。"""
    if not isinstance(summary, dict):
        return [], 0
    issues = []
    total = 0
    for key, label in _SUMMARY_KEYS:
        block = summary.get(key) or {}
        ab = int(block.get("abnormal", 0) or 0)
        tot = int(block.get("total", 0) or 0)
        if ab > 0:
            issues.append({"key": key, "label": label, "abnormal": ab, "total": tot})
            total += ab
    cert = summary.get("k8s_cert_expiry") or {}
    cert_n = int(cert.get("alert_count", 0) or 0)
    if cert_n > 0:
        issues.append({"key": "k8s_cert", "label": "K8S证书", "abnormal": cert_n, "total": cert_n})
        total += cert_n
    return issues, total


def _ui_enabled():
    cfg = load_config()
    return bool(cfg.get("ui_enabled", True))


def _ui_require_auth():
    cfg = load_config()
    sec = _sec(cfg)
    if "ui_require_auth" in sec:
        return bool(sec.get("ui_require_auth"))
    return bool(sec.get("require_api_key", True))


def _ui_check_auth():
    if not _ui_require_auth():
        return True, ""
    ok, err = _check_api_key()
    return ok, err


def _ui_today_str():
    return datetime.now().strftime("%Y-%m-%d")


def _ui_parse_date(arg=None):
    """UI 日期筛选，精确到天；缺省为今天。"""
    raw = (arg if arg is not None else request.args.get("date") or "").strip()
    if not raw:
        return _ui_today_str()
    try:
        datetime.strptime(raw, "%Y-%m-%d")
        return raw
    except ValueError:
        return _ui_today_str()


def _ui_key_query():
    """保留 api_key 供页面内链接使用。"""
    key = _extract_api_key()
    return f"api_key={quote(key)}" if key else ""


def _ui_nav_query(date=None):
    """页面导航查询串：api_key + date。"""
    parts = []
    kq = _ui_key_query()
    if kq:
        parts.append(kq)
    parts.append(f"date={quote(date or _ui_parse_date())}")
    return "?" + "&".join(parts)


def _ui_today_href():
    return f"/ui/{_ui_nav_query(_ui_today_str())}"


def _list_source_overviews(day=None):
    overviews = []
    for row in db.list_source_overviews(APP_DIR, _db_cfg(), day=day):
        summary = row.get("latest_summary") or {}
        issues, total_ab = _parse_summary_issues(summary)
        if not issues and row.get("has_abnormal"):
            total_ab = row.get("total_abnormal") or 0
        overviews.append({
            "dir_name": row["dir_name"],
            "source_system": row["source_system"],
            "report_count": row["report_count"],
            "latest_at": row["latest_at"],
            "issues": issues,
            "total_abnormal": total_ab or row.get("total_abnormal", 0),
            "has_issue": bool(row.get("has_abnormal")) or total_ab > 0,
        })
    return overviews


def _resolve_system_dir(dir_name):
    base = _storage_dir()
    if not dir_name or ".." in dir_name or "/" in dir_name or "\\" in dir_name:
        return None
    path = os.path.realpath(os.path.join(base, dir_name))
    if not path.startswith(base) or not os.path.isdir(path):
        return None
    return path


def _extract_api_key():
    got = (request.args.get("api_key") or request.headers.get("X-Api-Key") or "").strip()
    if got:
        return got
    auth = (request.headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


def _check_api_key():
    cfg = load_config()
    expected = (cfg.get("api_key") or "").strip()
    sec = _sec(cfg)
    if sec.get("require_api_key", True) and not expected:
        return False, "服务未配置 api_key"
    if not expected:
        return True, ""
    if secure_compare(_extract_api_key(), expected):
        return True, ""
    return False, "未授权"


def _check_ip():
    cfg = load_config()
    sec = _sec(cfg)
    allow = sec.get("ip_allowlist") or []
    if not allow:
        return True, ""
    ip = client_ip_from_request(request)
    if ip_allowed(ip, allow):
        return True, ""
    return False, "IP 不在白名单"


def _rate_limit(kind: str = "default"):
    cfg = load_config()
    sec = _sec(cfg)
    limits = sec.get("rate_limit") or {}
    if not isinstance(limits, dict):
        limits = {}
    per_min = int(limits.get(kind) or limits.get("default") or 60)
    if per_min <= 0:
        return True, ""
    ip = client_ip_from_request(request)
    key = f"{kind}:{ip}"
    if _rate_limiter.allow(key, per_min, 60):
        return True, ""
    return False, "请求过于频繁"


def _security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    path = (request.path or "").rstrip("/") or "/"

    # 查看完整巡检 HTML：允许同源 iframe 弹窗预览
    if path.startswith("/ui/view/"):
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        resp.headers["Content-Security-Policy"] = (
            "default-src * 'unsafe-inline' 'unsafe-eval' data: blob:; "
            "frame-ancestors 'self'"
        )
        resp.headers["Cache-Control"] = "no-store"
    elif path.startswith("/ui") or path.startswith("/static"):
        resp.headers["X-Frame-Options"] = "DENY"
        # Web 界面：允许同源样式表与 ui.js（日期选择自动查询）
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "script-src 'self'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'"
        )
        resp.headers["Cache-Control"] = "no-store"
    else:
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        resp.headers["Cache-Control"] = "no-store"
    return resp


@app.after_request
def _after(resp):
    return _security_headers(resp)


def _guard(auth=True, rate_kind="default"):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            ip = client_ip_from_request(request)
            path = request.path
            ok, err = _check_ip()
            if not ok:
                log.warning("拒绝请求 path=%s ip=%s reason=%s", path, ip, err)
                return jsonify({"ok": False, "error": err}), 403
            ok, err = _rate_limit(rate_kind)
            if not ok:
                log.warning("限流 path=%s ip=%s kind=%s", path, ip, rate_kind)
                return jsonify({"ok": False, "error": err}), 429
            if auth:
                ok, err = _check_api_key()
                if not ok:
                    has_key = bool(_extract_api_key())
                    log.warning(
                        "API Key 校验失败 path=%s ip=%s has_key=%s reason=%s",
                        path, ip, has_key, err,
                    )
                    return jsonify({"ok": False, "error": err}), 401
            return fn(*args, **kwargs)
        return wrapper
    return deco


@app.errorhandler(RequestEntityTooLarge)
def _too_large(_e):
    cfg = load_config()
    max_mb = int(cfg.get("max_upload_mb") or 50)
    return jsonify({"ok": False, "error": f"请求体超过 {max_mb}MB"}), 413


@app.errorhandler(404)
def _not_found(_e):
    return jsonify({"ok": False, "error": "未找到"}), 404


@app.errorhandler(405)
def _method_not_allowed(_e):
    return jsonify({"ok": False, "error": "方法不允许"}), 405


@app.route("/health")
def health():
    """公网仅返回最小信息；不暴露版本与路径。"""
    cfg = load_config()
    sec = _sec(cfg)
    if sec.get("health_requires_auth"):
        ok, err = _check_api_key()
        if not ok:
            return jsonify({"ok": False}), 401
    ok, _ = _rate_limit("default")
    if not ok:
        return jsonify({"ok": False}), 429
    return jsonify({"ok": True})


@app.route("/api/patrol/report", methods=["POST"])
@_guard(auth=True, rate_kind="upload")
def receive_report():
    cfg = load_config()
    sec = _sec(cfg)
    client_ip = client_ip_from_request(request)
    max_mb = int(cfg.get("max_upload_mb") or 50)
    max_bytes = max_mb * 1024 * 1024
    max_meta = int(sec.get("max_meta_bytes") or 65536)

    upload = request.files.get("file")
    if not upload or not upload.filename:
        log.info("上传拒绝 ip=%s reason=缺少 file 字段", client_ip)
        return jsonify({"ok": False, "error": "缺少 file 字段"}), 400

    meta_raw = request.form.get("meta") or "{}"
    if isinstance(meta_raw, str) and len(meta_raw.encode("utf-8")) > max_meta:
        return jsonify({"ok": False, "error": "meta 过大"}), 400

    raw = upload.read(max_bytes + 1)
    if len(raw) > max_bytes:
        log.warning("上传拒绝 ip=%s reason=文件超过 %sMB", client_ip, max_mb)
        return jsonify({"ok": False, "error": f"文件超过 {max_mb}MB 限制"}), 413
    if not raw:
        log.warning("上传拒绝 ip=%s reason=文件为空", client_ip)
        return jsonify({"ok": False, "error": "文件为空"}), 400

    log.info(
        "收到上传 ip=%s filename=%s bytes=%s",
        client_ip,
        upload.filename,
        len(raw),
    )

    hmac_secret = (sec.get("hmac_secret") or cfg.get("hmac_secret") or "").strip()
    require_hmac = bool(sec.get("require_hmac", True))
    if require_hmac:
        if not hmac_secret:
            return jsonify({"ok": False, "error": "服务端未配置签名密钥"}), 503
        ok_sig, err_sig = verify_upload_signature(
            hmac_secret,
            request.headers.get("X-Timestamp", ""),
            request.headers.get("X-Signature", ""),
            raw,
            meta_raw if isinstance(meta_raw, str) else json.dumps(meta_raw, ensure_ascii=False),
            int(sec.get("timestamp_tolerance_seconds") or 300),
        )
        if not ok_sig:
            log.warning(
                "HMAC 校验失败 ip=%s reason=%s has_ts=%s has_sig=%s file_bytes=%s meta_len=%s",
                client_ip,
                err_sig,
                bool(request.headers.get("X-Timestamp")),
                bool(request.headers.get("X-Signature")),
                len(raw),
                len(meta_raw.encode("utf-8") if isinstance(meta_raw, str) else b""),
            )
            return jsonify({"ok": False, "error": err_sig}), 401

    try:
        meta = json.loads(meta_raw) if isinstance(meta_raw, str) else meta_raw
    except json.JSONDecodeError:
        return jsonify({"ok": False, "error": "meta 非合法 JSON"}), 400
    if not isinstance(meta, dict):
        meta = {}

    event_id = str(meta.get("eventId") or "").strip()
    source_system = _source_system_from_meta(meta)
    if sec.get("reject_replay", True) and event_id:
        ttl = int(sec.get("replay_ttl_seconds") or 600)
        if not _replay_guard.check_and_mark(f"evt:{event_id}", ttl):
            log.warning(
                "重复事件 ip=%s event_id=%s source=%s",
                client_ip, event_id, source_system,
            )
            return jsonify({"ok": False, "error": "重复事件"}), 409

    allowed_exts = sec.get("allowed_extensions") or [".html", ".xlsx"]
    filename = safe_filename(upload.filename or meta.get("filename") or "report.html")
    ext = os.path.splitext(filename)[1].lower()
    if not ext:
        fmt = (meta.get("format") or "html").lower()
        ext = ".xlsx" if fmt == "xlsx" else ".html"
        filename = filename + ext
    if not allowed_extension(filename, allowed_exts):
        return jsonify({"ok": False, "error": "不允许的文件扩展名"}), 400

    ok_content, err_content = validate_report_content(raw, filename)
    if not ok_content:
        return jsonify({"ok": False, "error": err_content}), 400

    system_dir, dir_name = _system_storage_dir(source_system)

    report_id = str(uuid.uuid4())
    stored_name = f"{report_id}_{filename}"
    try:
        file_path = _report_file_path(dir_name, stored_name)
    except ValueError:
        return jsonify({"ok": False, "error": "非法存储路径"}), 400

    with open(file_path, "wb") as f:
        f.write(raw)

    stored_rel = f"{dir_name}/{stored_name}"
    record = {
        "id": report_id,
        "source_system": source_system,
        "source_dir": dir_name,
        "filename": filename,
        "stored_name": stored_name,
        "stored_rel": stored_rel,
        "size": len(raw),
        "content_type": upload.content_type or meta.get("content_type") or "",
        "received_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "client_ip": client_ip_from_request(request),
        "meta": meta,
    }
    db.insert_report(APP_DIR, _db_cfg(), record, meta, source_system, dir_name)

    log.info(
        "报告已入库 ip=%s report_id=%s source=%s file=%s size=%s event_id=%s",
        client_ip, report_id, source_system, filename, len(raw), event_id or "-",
    )
    return jsonify({
        "ok": True,
        "report_id": report_id,
        "source_system": source_system,
        "source_dir": dir_name,
        "filename": filename,
        "size": len(raw),
    })


@app.route("/api/patrol/reports", methods=["GET"])
@_guard(auth=True, rate_kind="read")
def list_reports():
    limit = min(max(int(request.args.get("limit") or 50), 1), 100)
    source_filter = (request.args.get("source_system") or "").strip() or None
    items = db.list_reports(APP_DIR, _db_cfg(), limit=limit, source_system=source_filter)
    out = []
    for r in items:
        out.append({
            "id": r.get("id"),
            "source_system": r.get("source_system"),
            "source_dir": r.get("source_dir"),
            "filename": r.get("filename"),
            "size": r.get("size"),
            "received_at": r.get("received_at"),
            "meta": r.get("meta"),
        })
    return jsonify({"ok": True, "total": len(out), "reports": out})


@app.route("/api/patrol/reports/<report_id>", methods=["GET"])
@_guard(auth=True, rate_kind="read")
def download_report(report_id):
    if not is_valid_uuid(report_id):
        abort(404)
    r, path = _find_report(report_id)
    if r and path:
        return send_file(
            path,
            as_attachment=True,
            download_name=r.get("filename") or "report.html",
        )
    abort(404)


@app.route("/api/patrol/cleanup", methods=["POST"])
@_guard(auth=True, rate_kind="default")
def api_cleanup_storage():
    """手动触发存储清理（需 API Key）。"""
    result = run_storage_cleanup()
    code = 200 if result.get("ok") else 500
    return jsonify(result), code


@app.route("/api/patrol/cleanup/status", methods=["GET"])
@_guard(auth=True, rate_kind="read")
def api_cleanup_status():
    settings = _cleanup_settings()
    return jsonify({"ok": True, "settings": settings, "last": _last_cleanup_result})


@app.route("/api/patrol/dashboard/summary", methods=["GET"])
@_guard(auth=True, rate_kind="read")
def api_dashboard_summary():
    """看板数据：按日推送量、按类别异常汇总。"""
    days = request.args.get("days") or 7
    source = (request.args.get("source_system") or request.args.get("source_dir") or "").strip() or None
    data = db.dashboard_summary(APP_DIR, _db_cfg(), days=days, source_dir=source)
    return jsonify({"ok": True, **data})


@app.route("/api/patrol/reports/<report_id>/meta", methods=["GET"])
@_guard(auth=True, rate_kind="read")
def report_meta(report_id):
    if not is_valid_uuid(report_id):
        return jsonify({"ok": False, "error": "未找到"}), 404
    r, _ = _find_report(report_id)
    if r:
        return jsonify({"ok": True, "report": r})
    return jsonify({"ok": False, "error": "未找到"}), 404


# ---------- Web 查看界面 ----------
@app.route("/")
def root_redirect():
    if _ui_enabled():
        return redirect(f"/ui/{_ui_nav_query()}")
    return jsonify({"ok": True, "service": "report_receiver", "ui": False})


@app.route("/ui/")
@app.route("/ui")
def ui_index():
    if not _ui_enabled():
        abort(404)
    ok, err = _ui_check_auth()
    if not ok:
        return render_template("ui_login.html", error=err), 401
    filter_date = _ui_parse_date()
    today = _ui_today_str()
    kq = _ui_nav_query(filter_date)
    return render_template(
        "ui_index.html",
        sources=_list_source_overviews(day=filter_date),
        filter_date=filter_date,
        today=today,
        is_today=(filter_date == today),
        key_query=kq,
        api_key=_extract_api_key(),
        today_href=_ui_today_href(),
        form_action="/ui/",
    )


@app.route("/ui/source/<dir_name>")
def ui_source(dir_name):
    if not _ui_enabled():
        abort(404)
    ok, err = _ui_check_auth()
    if not ok:
        return render_template("ui_login.html", error=err), 401
    if not _resolve_system_dir(dir_name):
        abort(404)
    filter_date = _ui_parse_date()
    today = _ui_today_str()
    items = db.list_reports_by_dir(APP_DIR, _db_cfg(), dir_name, day=filter_date)
    reports = []
    for r in items:
        summary = (r.get("meta") or {}).get("summary") or {}
        issues, total_ab = _parse_summary_issues(summary)
        if not issues and r.get("has_abnormal"):
            total_ab = r.get("total_abnormal") or 0
        reports.append({
            "id": r.get("id"),
            "filename": r.get("filename"),
            "received_at": r.get("received_at"),
            "issues": issues,
            "total_abnormal": total_ab,
            "has_issue": bool(r.get("has_abnormal")) or total_ab > 0,
        })
    src = db.get_source_by_dir(APP_DIR, _db_cfg(), dir_name)
    title = (src.get("source_system") if src else None) or (
        items[0].get("source_system") if items else dir_name
    )
    kq = _ui_nav_query(filter_date)
    return render_template(
        "ui_source.html",
        dir_name=dir_name,
        source_system=title,
        reports=reports,
        filter_date=filter_date,
        today=today,
        is_today=(filter_date == today),
        key_query=kq,
        api_key=_extract_api_key(),
        today_href=_ui_today_href(),
        form_action=f"/ui/source/{quote(dir_name)}",
    )


@app.route("/ui/view/<report_id>")
def ui_view_report(report_id):
    if not _ui_enabled():
        abort(404)
    ok, err = _ui_check_auth()
    if not ok:
        return render_template("ui_login.html", error=err), 401
    if not is_valid_uuid(report_id):
        abort(404)
    r, path = _find_report(report_id)
    if not r or not path:
        abort(404)
    fn = (r.get("filename") or "").lower()
    if fn.endswith(".xlsx"):
        return jsonify({"ok": False, "error": "xlsx 请使用 API 下载", "report_id": report_id}), 400
    return send_file(path, mimetype="text/html; charset=utf-8", as_attachment=False)


def validate_startup():
    cfg = load_config()
    sec = _sec(cfg)
    public = bool(sec.get("public_mode", False))
    api_key = (cfg.get("api_key") or "").strip()
    hmac_secret = (sec.get("hmac_secret") or "").strip()

    errors = []
    if public:
        if not api_key or len(api_key) < 24:
            errors.append("公网模式(public_mode) 必须配置至少 24 位的 api_key")
        if sec.get("require_hmac", True) and (not hmac_secret or len(hmac_secret) < 32):
            errors.append("公网模式必须配置至少 32 位的 security.hmac_secret")
    if sec.get("require_api_key", True) and not api_key:
        errors.append("require_api_key 为 true 时必须配置 api_key")
    return errors


def _setup_logging(cfg):
    level_name = (os.environ.get("LOG_LEVEL") or cfg.get("log_level") or "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,
    )


if __name__ == "__main__":
    cfg = load_config()
    _setup_logging(cfg)
    errs = validate_startup()
    sec = _sec(cfg)
    if errs:
        for e in errs:
            print(f"[SECURITY WARNING] {e}")
        if sec.get("public_mode"):
            print("公网模式配置不完整，拒绝启动。请运行: python generate_secrets.py")
            raise SystemExit(1)

    host = cfg.get("host") or "0.0.0.0"
    port = int(cfg.get("port") or 5002)
    _init_storage()
    log.info("日志级别: %s", os.environ.get("LOG_LEVEL") or cfg.get("log_level") or "INFO")
    print(f"MySQL: {db.resolve_db_path(APP_DIR, cfg)}")
    if load_config().get("ui_enabled", True):
        print(f"报告查看: http://{host}:{port}/ui/?api_key=<你的api_key>")
    print("看板 API: GET /api/patrol/dashboard/summary")
    _start_cleanup_scheduler()
    app.run(host=host, port=port, debug=False, use_reloader=False)
