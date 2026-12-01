# -*- coding: utf-8 -*-
"""
巡检报告推送到 report_receiver（原 report_plugin 逻辑，内嵌主程序）。
通过 init_patrol_report() 注入 app 侧函数，避免循环 import。
"""
import hashlib
import hmac
import json
import logging
import os
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import requests

log = logging.getLogger("patrol_report")

STATE_FILE = "patrol_report_state.json"
SHARED_PUSH_STATE_FILE = "shared_push_state.json"

_load_config = None
_get_summary = None
_export_report = None
_collect_lists = None
_flask_app = None

_last_status = {
    "last_run_at": None,
    "last_ok": None,
    "last_message": "",
    "last_event_id": None,
    "last_pushed": False,
}
_run_lock = None


def init_patrol_report(load_config_fn, get_summary_fn, export_report_fn, collect_lists_fn, flask_app, run_lock):
    global _load_config, _get_summary, _export_report, _collect_lists, _flask_app, _run_lock
    _load_config = load_config_fn
    _get_summary = get_summary_fn
    _export_report = export_report_fn
    _collect_lists = collect_lists_fn
    _flask_app = flask_app
    _run_lock = run_lock


def _cfg():
    c = _load_config() if _load_config else {}
    pr = c.get("patrol_report")
    return pr if isinstance(pr, dict) else {}


def _resolve_source_system():
    """与告警 JSON 的 sourceSystem 一致，取 dashboard_title。"""
    full = _load_config() if _load_config else {}
    return (full.get("dashboard_title") or "运维巡检仪表盘").strip()


def _resolve_report_payload_extra():
    """opsProjectCode 等取自 alert_webhook.payload_extra。"""
    full = _load_config() if _load_config else {}
    aw = full.get("alert_webhook") or {}
    extra = aw.get("payload_extra")
    if not isinstance(extra, dict):
        return {}
    out = {}
    ops = extra.get("opsProjectCode")
    if ops:
        out["opsProjectCode"] = ops
    return out


def _main_schedule():
    """定时时段与每日推送上限由主程序 schedule 段统一配置。"""
    full = _load_config() if _load_config else {}
    sch = full.get("schedule")
    return sch if isinstance(sch, dict) else {}


def _sec(cfg):
    s = cfg.get("security")
    return s if isinstance(s, dict) else {}


def secure_compare(a, b):
    if a is None or b is None:
        return False
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


def file_sha256(data):
    return hashlib.sha256(data).hexdigest()


def build_upload_signature(secret, timestamp, file_hash, meta_json):
    payload = f"{timestamp}\n{file_hash}\n{meta_json}"
    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _default_state():
    return {
        "date": "",
        "push_count": 0,
        "last_pushed_fingerprint": None,
        "last_pushed_at": None,
        "last_probe_fingerprint": None,
        "last_probe_at": None,
    }


def _load_state():
    if not os.path.exists(STATE_FILE):
        return _default_state()
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            st = json.load(f)
        base = _default_state()
        base.update(st if isinstance(st, dict) else {})
        return base
    except Exception:
        return _default_state()


def _save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def _daily_push_count():
    """与钉钉/JSON 共用 shared_push_state.json 计数。"""
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        if os.path.exists(SHARED_PUSH_STATE_FILE):
            with open(SHARED_PUSH_STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            if state.get("date") == today:
                return int(state.get("count", 0) or 0)
    except Exception:
        pass
    return 0


def _inc_daily_push():
    today = datetime.now().strftime("%Y-%m-%d")
    count = _daily_push_count() + 1
    try:
        with open(SHARED_PUSH_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"date": today, "count": count}, f, ensure_ascii=False)
    except Exception:
        pass


def _now_in_hour_window(now_h, start_h, end_h):
    if start_h <= end_h:
        return start_h <= now_h <= end_h
    return now_h >= start_h or now_h <= end_h


def summary_has_abnormal(summary):
    if not isinstance(summary, dict):
        return False
    for key in ("host", "middleware", "k8s", "database", "component"):
        if int((summary.get(key) or {}).get("abnormal", 0) or 0) > 0:
            return True
    return int((summary.get("k8s_cert_expiry") or {}).get("alert_count", 0) or 0) > 0


def _push_dedup_cfg(cfg):
    d = cfg.get("push_dedup") or {}
    if not isinstance(d, dict):
        d = {}
    return {
        "enabled": bool(d.get("enabled", True)),
        "use_item_signature": bool(d.get("use_item_signature", False)),
    }


def _norm_summary_block(block):
    b = block or {}
    return {
        "total": int(b.get("total", 0) or 0),
        "normal": int(b.get("normal", 0) or 0),
        "abnormal": int(b.get("abnormal", 0) or 0),
    }


def _norm_cert_items(cert_expiry):
    ce = cert_expiry or {}
    rows = []
    for it in ce.get("items") or []:
        if not isinstance(it, dict):
            continue
        rows.append({
            "cluster": str(it.get("cluster") or ""),
            "user": str(it.get("user") or ""),
            "days_left": int(it.get("days_left", 0) or 0),
            "not_after": str(it.get("not_after") or ""),
        })
    rows.sort(key=lambda x: (x["cluster"], x["user"], x["not_after"]))
    return rows


def build_abnormal_fingerprint(summary, item_signature=None):
    if not summary_has_abnormal(summary):
        return None
    payload = {
        "host": _norm_summary_block(summary.get("host")),
        "middleware": _norm_summary_block(summary.get("middleware")),
        "k8s": _norm_summary_block(summary.get("k8s")),
        "database": _norm_summary_block(summary.get("database")),
        "component": _norm_summary_block(summary.get("component")),
        "security": _norm_summary_block(summary.get("security")),
        "k8s_cert": {
            "alert_count": int((summary.get("k8s_cert_expiry") or {}).get("alert_count", 0) or 0),
            "items": _norm_cert_items(summary.get("k8s_cert_expiry")),
        },
    }
    if item_signature is not None:
        payload["items"] = item_signature
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _collect_abnormal_item_signature():
    sig = {"host": [], "middleware": [], "k8s": [], "database": [], "component": []}
    if not _collect_lists:
        return sig
    lists = _collect_lists()

    def _build(kind, data):
        if not isinstance(data, list):
            return
        if kind == "host":
            for it in data:
                if it.get("status") != "正常":
                    sig["host"].append(f"{it.get('ip')}|{it.get('status')}")
        elif kind == "middleware":
            for it in data:
                if it.get("status") != "正常":
                    sig["middleware"].append(f"{it.get('name')}|{it.get('status')}")
        elif kind == "k8s":
            for it in data:
                bad = it.get("status") != "Running" or it.get("restarted_today", False)
                if bad:
                    sig["k8s"].append(
                        f"{it.get('cluster')}/{it.get('namespace')}/{it.get('name')}|"
                        f"{it.get('status')}|rt={bool(it.get('restarted_today'))}"
                    )
        elif kind == "database":
            for it in data:
                if it.get("status") != "正常":
                    sig["database"].append(f"{it.get('host')}:{it.get('port')}|{it.get('status')}")
        elif kind == "component":
            for it in data:
                if it.get("status") != "正常":
                    bad_items = sorted(
                        f"{x.get('name')}={x.get('status')}" for x in (it.get("items") or [])
                        if x.get("status") == "异常"
                    )
                    sig["component"].append(
                        f"{it.get('name')}|{it.get('type')}|{it.get('host')}:{it.get('port')}|"
                        f"{it.get('status')}|{';'.join(bad_items)}"
                    )

    with ThreadPoolExecutor(max_workers=5) as ex:
        fmap = {
            ex.submit(lambda: lists.get("host")): "host",
            ex.submit(lambda: lists.get("middleware")): "middleware",
            ex.submit(lambda: lists.get("k8s")): "k8s",
            ex.submit(lambda: lists.get("database")): "database",
            ex.submit(lambda: lists.get("component")): "component",
        }
        for fut in as_completed(fmap):
            _build(fmap[fut], fut.result())
    for k in sig:
        sig[k].sort()
    return sig


def _clear_push_fingerprint():
    st = _load_state()
    st["last_pushed_fingerprint"] = None
    st["last_pushed_at"] = None
    _save_state(st)


def _resolve_item_signature(cfg, summary):
    dedup = _push_dedup_cfg(cfg)
    if not dedup["use_item_signature"] or not summary_has_abnormal(summary):
        return None, None
    try:
        return _collect_abnormal_item_signature(), None
    except Exception as e:
        return None, str(e)


def _should_skip_duplicate_push(cfg, summary, force_push=False, item_sig=None):
    dedup = _push_dedup_cfg(cfg)
    if not dedup["enabled"] or force_push:
        return False, None, None
    fp = build_abnormal_fingerprint(summary, item_sig)
    st = _load_state()
    last = st.get("last_pushed_fingerprint")
    if fp and last and fp == last:
        return True, fp, "异常与上次推送相同，跳过重复推送"
    return False, fp, None


def _http_response_detail(resp):
    try:
        body = resp.json()
        if isinstance(body, dict) and body.get("error"):
            return str(body.get("error"))
    except Exception:
        pass
    text = (resp.text or "").strip()
    return text[:500] if text else f"HTTP {resp.status_code}"


def push_to_receiver(cfg, file_bytes, filename, fmt, content_type, summary, event_id):
    receiver_url = (cfg.get("receiver_url") or "").strip()
    if not receiver_url:
        raise RuntimeError("receiver_url 未配置")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    meta = {
        "eventId": event_id,
        "sourceSystem": _resolve_source_system(),
        "inspectionTime": now_str,
        "format": fmt,
        "filename": filename,
        "content_type": content_type,
        "summary": summary,
        "alertType": "SYSTEM_INSPECTION_REPORT",
    }
    extra = _resolve_report_payload_extra()
    if extra:
        meta.update(extra)

    headers = dict(cfg.get("receiver_headers") or {})
    api_key = (cfg.get("receiver_api_key") or "").strip()
    if api_key:
        headers.setdefault("X-Api-Key", api_key)

    meta_json = json.dumps(meta, ensure_ascii=False)
    sec = _sec(cfg)
    hmac_secret = (sec.get("hmac_secret") or "").strip()
    if hmac_secret:
        ts = str(int(time.time()))
        sig = build_upload_signature(hmac_secret, ts, file_sha256(file_bytes), meta_json)
        headers["X-Timestamp"] = ts
        headers["X-Signature"] = sig

    timeout = int(cfg.get("request_timeout_seconds") or 600)
    verify_ssl = bool(sec.get("verify_ssl", True))
    log.info(
        "推送报告 receiver=%s event_id=%s file=%s bytes=%s",
        receiver_url, event_id, filename, len(file_bytes),
    )
    r = requests.post(
        receiver_url,
        files={"file": (filename, file_bytes, content_type)},
        data={"meta": meta_json},
        headers=headers,
        timeout=timeout,
        verify=verify_ssl,
    )
    if not r.ok:
        detail = _http_response_detail(r)
        log.warning("推送失败 status=%s detail=%s", r.status_code, detail)
        raise RuntimeError(f"接收端返回 {r.status_code}: {detail}")
    try:
        body = r.json()
    except Exception:
        body = {"ok": True, "raw": r.text[:500]}
    log.info("推送成功 event_id=%s report_id=%s", event_id, body.get("report_id") if isinstance(body, dict) else "-")
    return body


def run_once(force=False, force_export=False, force_push=False, summary=None, skip_quota_inc=False):
    global _last_status
    cfg = _cfg()
    if not cfg.get("enabled", False) and not force:
        msg = "patrol_report.enabled 未开启"
        log.info("报告推送跳过: %s", msg)
        _last_status.update(last_run_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"), last_ok=True, last_message=msg, last_pushed=False)
        return {"ok": True, "pushed": False, "reason": msg}

    sched = _main_schedule()
    now = datetime.now()
    now_h = now.hour
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    if not force:
        if not sched.get("enabled", True):
            msg = "定时巡检未启用"
            log.info("报告推送跳过: %s", msg)
            _last_status.update(last_run_at=now_str, last_ok=True, last_message=msg, last_pushed=False)
            return {"ok": True, "pushed": False, "reason": msg}
        start_h = int(sched.get("start_hour", 0) or 0)
        end_h = int(sched.get("end_hour", 23) or 23)
        if not _now_in_hour_window(now_h, start_h, end_h):
            msg = f"当前不在推送时段 {start_h}:00-{end_h}:00"
            log.info("报告推送跳过: %s", msg)
            _last_status.update(last_run_at=now_str, last_ok=True, last_message=msg, last_pushed=False)
            return {"ok": True, "pushed": False, "reason": msg}
        max_day = int(sched.get("max_pushes_per_day") or 0)
        if max_day > 0 and _daily_push_count() >= max_day:
            msg = f"今日推送已达上限（{max_day} 次）"
            log.info("报告推送跳过: %s", msg)
            _last_status.update(last_run_at=now_str, last_ok=True, last_message=msg, last_pushed=False)
            return {"ok": True, "pushed": False, "reason": msg}

    event_id = f"{_resolve_source_system() or 'ioc'}_{now.strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}"
    log.info("报告推送开始 event_id=%s", event_id)

    try:
        if not _get_summary or not _export_report:
            raise RuntimeError("patrol_report 模块未初始化")
        if summary is None:
            summary = _get_summary()
        probe_fp = build_abnormal_fingerprint(summary)
        st = _load_state()
        st["last_probe_fingerprint"] = probe_fp
        st["last_probe_at"] = now_str
        _save_state(st)

        only_abnormal = cfg.get("only_on_abnormal", True) and not force_export
        if only_abnormal and not summary_has_abnormal(summary):
            _clear_push_fingerprint()
            msg = "巡检无异常，未生成报告"
            log.info("报告推送跳过: %s", msg)
            _last_status.update(last_run_at=now_str, last_ok=True, last_message=msg, last_event_id=event_id, last_pushed=False)
            return {"ok": True, "pushed": False, "reason": msg, "summary": summary}

        item_sig, item_err = _resolve_item_signature(cfg, summary)
        skip, fp, skip_reason = _should_skip_duplicate_push(cfg, summary, force_push=force_push, item_sig=item_sig)
        if skip:
            log.info("报告推送跳过(去重): %s fingerprint=%s", skip_reason, fp)
            _last_status.update(last_run_at=now_str, last_ok=True, last_message=skip_reason, last_event_id=event_id, last_pushed=False)
            return {"ok": True, "pushed": False, "reason": skip_reason, "fingerprint": fp, "summary": summary}

        fmt = (cfg.get("report_format") or "html").strip().lower()
        lang = (cfg.get("report_lang") or "zh").strip().lower()
        file_bytes, filename, fmt, content_type = _export_report(fmt, lang)
        recv_resp = push_to_receiver(cfg, file_bytes, filename, fmt, content_type, summary, event_id)
        if not skip_quota_inc:
            _inc_daily_push()
        if fp is None:
            fp = build_abnormal_fingerprint(summary, item_sig)
        if item_err:
            log.warning("push_dedup item_signature: %s", item_err)
        st = _load_state()
        st["last_pushed_fingerprint"] = fp
        st["last_pushed_at"] = now_str
        _save_state(st)

        report_id = ""
        if isinstance(recv_resp, dict):
            report_id = str(recv_resp.get("report_id") or recv_resp.get("id") or "").strip()
        msg = f"已推送报告 {filename}"
        _last_status.update(last_run_at=now_str, last_ok=True, last_message=msg,
                            last_event_id=event_id, last_pushed=True, last_report_id=report_id)
        return {"ok": True, "pushed": True, "event_id": event_id, "filename": filename,
                "report_id": report_id, "receiver": recv_resp, "summary": summary}
    except Exception as e:
        msg = str(e)
        log.exception("报告推送失败: %s", msg)
        _last_status.update(last_run_at=now_str, last_ok=False, last_message=msg, last_event_id=event_id, last_pushed=False)
        return {"ok": False, "pushed": False, "error": msg, "event_id": event_id}


def scheduled_job():
    if _run_lock is None or _flask_app is None:
        return
    with _run_lock:
        with _flask_app.app_context():
            run_once(force=False)


def register_scheduler_jobs(scheduler):
    """调度由 app.py 统一注册，此处保留兼容。"""
    return False


def get_status():
    cfg = _cfg()
    sched = _main_schedule()
    st = _load_state()
    return {
        "ok": True,
        "last": get_last_status(),
        "daily_push_count": _daily_push_count(),
        "push_dedup": _push_dedup_cfg(cfg),
        "last_pushed_fingerprint": st.get("last_pushed_fingerprint"),
        "last_pushed_at": st.get("last_pushed_at"),
        "last_probe_fingerprint": st.get("last_probe_fingerprint"),
        "last_probe_at": st.get("last_probe_at"),
        "schedule": sched,
        "receiver_url": cfg.get("receiver_url"),
        "enabled": bool(cfg.get("enabled", False)),
        "source_system": _resolve_source_system(),
        "opsProjectCode": _resolve_report_payload_extra().get("opsProjectCode"),
        "max_pushes_per_day": int(sched.get("max_pushes_per_day") or 0),
    }


def get_last_status():
    return dict(_last_status)


def mask_config(cfg):
    out = json.loads(json.dumps(cfg))
    if out.get("receiver_api_key"):
        out["receiver_api_key"] = "***"
    sec = out.get("security")
    if isinstance(sec, dict):
        for key in ("hmac_secret", "admin_token"):
            if sec.get(key):
                sec[key] = "***"
    return out


def check_admin_token(got_token):
    cfg = _cfg()
    token = (_sec(cfg).get("admin_token") or "").strip()
    if not token:
        return True, ""
    if secure_compare(got_token or "", token):
        return True, ""
    return False, "未授权"


def run_push_once(manual=False, force=False, force_export=False, force_push=False, summary=None, skip_quota_inc=False):
    if _run_lock is None or _flask_app is None:
        return {"ok": False, "error": "patrol_report 模块未初始化"}
    effective_force = force or manual
    with _run_lock:
        with _flask_app.app_context():
            return run_once(
                force=effective_force,
                force_export=force_export,
                force_push=force_push,
                summary=summary,
                skip_quota_inc=skip_quota_inc,
            )
