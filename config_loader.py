# -*- coding: utf-8 -*-
"""config.json 加载：与 config.template.json 深度合并，缺项补默认；需写回时先备份至 BAK/。"""
import copy
import json
import os
import re
import shutil
import sys
from datetime import datetime

CONFIG_FILE = "config.json"
TEMPLATE_FILE = "config.template.json"

BACKUP_SKIP_NAMES = frozenset({
    "BAK",
    "logs",
    "__pycache__",
    ".venv",
    "venv",
    "build",
    "dist",
    "node_modules",
})

# 升级时整段以模板为准（固定部署配置），不从旧 config 保留
FIXED_FROM_TEMPLATE_SECTIONS = ("dingtalk", "schedule", "patrol_report")

_config_cache = None


def get_work_dir():
    """运行目录：二进制为 exe 所在目录，开发环境为当前工作目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.getcwd()


def _template_search_paths():
    """模板文件查找顺序：工作目录 → 源码目录（开发）→ PyInstaller 解压目录。"""
    paths = [get_work_dir()]
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in paths:
        paths.append(here)
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass and meipass not in paths:
        paths.append(meipass)
    return paths


def config_path():
    return os.path.join(get_work_dir(), CONFIG_FILE)


def _embedded_default_template():
    """无 config.template.json 时的内置默认（与清单模板结构一致）。"""
    for base in _template_search_paths():
        p = os.path.join(base, TEMPLATE_FILE)
        if os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
    return {
        "logging": {"level": "INFO", "dir": "logs"},
        "dashboard_title": "运维巡检仪表盘",
        "thresholds": {
            "cpu": 80,
            "memory": 80,
            "disk": 85,
            "disk_watch_mounts": ["/", "/data", "/var", "/usr", "/home"],
            "database": {
                "connection_timeout": 5,
                "max_connections": 90,
                "slow_query_time": 3,
                "cache_hit_rate": 0,
                "replication_lag": 10,
            },
        },
        "ssh": {
            "username": "root",
            "password": "",
            "key_file": "",
            "timeout": 5,
            "port": 22,
        },
        "k8s": {
            "kubeconfigs": [],
            "watch_namespaces": [],
            "restart_abnormal_days": 3,
            "restart_count_threshold": 5,
            "cert_expiry_warn_days": 7,
            "cert_user_scope": "all",
        },
        "components": [],
        "dingtalk": {
            "webhook_url": "",
            "secret": "",
            "enabled": False,
            "at_all": False,
            "at_mobiles": [],
            "report_view_base_url": "http://<RECEIVER_HOST>:<RECEIVER_PORT>",
        },
        "alert_webhook": {
            "enabled": False,
            "url": "",
            "alert_type": "SYSTEM_INSPECTION",
            "title": "巡检异常告警",
            "headers": {},
            "payload_extra": {},
            "payload_template": "",
        },
        "schedule": {
            "enabled": True,
            "start_hour": 9,
            "end_hour": 20,
            "interval_enabled": False,
            "interval_hours": 1,
            "interval_minutes": 0,
            "fixed_times": ["10:00"],
            "export_local_report": False,
            "report_output_dir": "report",
            "max_pushes_per_day": 10,
            "daily_random_window_enabled": True,
            "daily_random_window_start": "08:00",
            "daily_random_window_end": "08:15",
        },
        "patrol_report": {
            "enabled": False,
            "receiver_url": "",
            "receiver_api_key": "",
            "receiver_headers": {},
            "report_format": "html",
            "report_lang": "zh",
            "only_on_abnormal": True,
            "request_timeout_seconds": 600,
            "push_dedup": {"enabled": True, "use_item_signature": False},
            "security": {
                "hmac_secret": "",
                "admin_token": "",
                "verify_ssl": True,
            },
        },
    }


def deep_merge_config(template, user):
    """深度合并：user 已有值优先；user 缺失的键从 template 补；dict 递归，标量/列表以 user 为准。"""
    if not isinstance(template, dict):
        return copy.deepcopy(user) if user is not None else template
    if not isinstance(user, dict):
        user = {}
    out = {}
    for key in template:
        t_val = template[key]
        if key not in user:
            out[key] = copy.deepcopy(t_val)
        else:
            u_val = user[key]
            if isinstance(t_val, dict) and isinstance(u_val, dict):
                out[key] = deep_merge_config(t_val, u_val)
            else:
                out[key] = u_val
    for key in user:
        if key not in out:
            out[key] = user[key]
    return out


def apply_fixed_deployment_sections(template, user_raw, merged):
    """
    钉钉 / 定时巡检 / 报告推送：整段使用 config.template.json 固定值。
    JSON 告警：除 title、payload_extra.opsProjectCode 外均使用模板固定值。
    """
    out = copy.deepcopy(merged)
    if not isinstance(template, dict):
        return out
    if not isinstance(user_raw, dict):
        user_raw = {}

    # 页面可编辑的配置段：用户 config.json 中的值优先，模板只提供缺省值
    # （否则页面上改了地址/账号，保存后被模板旧值覆盖，钉钉链接一直指向旧地址）
    for key in FIXED_FROM_TEMPLATE_SECTIONS:
        if not isinstance(template.get(key), dict):
            continue
        base = copy.deepcopy(template[key])
        user_sec = user_raw.get(key)
        if isinstance(user_sec, dict):
            base = deep_merge_config(base, user_sec)
        out[key] = base

    # 报告推送段的接收端密钥与地址允许由 config.json 覆盖模板
    # （不同环境可能部署在不同接收端，模板里的固定值不一定适用）
    if isinstance(template.get("patrol_report"), dict):
        pr = copy.deepcopy(template["patrol_report"])
        user_pr = user_raw.get("patrol_report")
        if isinstance(user_pr, dict):
            for f in ("receiver_url", "receiver_api_key"):
                val = (user_pr.get(f) or "").strip() if isinstance(user_pr.get(f), str) else user_pr.get(f)
                if val:
                    pr[f] = val
            user_sec = user_pr.get("security")
            if isinstance(user_sec, dict):
                if not isinstance(pr.get("security"), dict):
                    pr["security"] = {}
                for f in ("hmac_secret", "admin_token"):
                    if (user_sec.get(f) or "").strip():
                        pr["security"][f] = user_sec[f]
        out["patrol_report"] = pr

    if isinstance(template.get("alert_webhook"), dict):
        aw = copy.deepcopy(template["alert_webhook"])
        user_aw = user_raw.get("alert_webhook")
        if isinstance(user_aw, dict):
            title = (user_aw.get("title") or "").strip()
            if title:
                aw["title"] = title
            user_extra = user_aw.get("payload_extra")
            if isinstance(user_extra, dict):
                ops_code = (user_extra.get("opsProjectCode") or "").strip()
                if ops_code:
                    if not isinstance(aw.get("payload_extra"), dict):
                        aw["payload_extra"] = {}
                    aw["payload_extra"]["opsProjectCode"] = ops_code
        out["alert_webhook"] = aw

    # 报告查看地址与报告接收端保持一致：机器人消息里的内网报告链接必须指向报告实际存放的服务，
    # 否则会出现「报告已推到 163.31，链接却指向旧地址(160.70)」的情况。
    pr_out = out.get("patrol_report") or {}
    recv = (pr_out.get("receiver_url") or "").strip()
    dd_out = out.get("dingtalk") or {}
    if recv and isinstance(dd_out, dict) and (dd_out.get("report_view_base_url") or "").strip():
        want = re.sub(r"/api/patrol/report/?$", "", recv, flags=re.I).rstrip("/")
        have = (dd_out.get("report_view_base_url") or "").strip().rstrip("/")
        if want and have and have != want:
            dd_out["report_view_base_url"] = want
            out["dingtalk"] = dd_out

    return out


def _normalize_for_compare(obj):
    try:
        return json.dumps(obj, sort_keys=True, ensure_ascii=False)
    except Exception:
        return repr(obj)


def _read_user_config(path):
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        print(f"[config] 读取 {path} 失败: {e}", file=sys.stderr)
        return {}


def backup_work_dir_to_bak():
    """将工作目录下文件/子目录备份到 BAK/YYYYMMDD_HHMMSS/（跳过 BAK、logs 等）。"""
    work = get_work_dir()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = os.path.join(work, "BAK", ts)
    os.makedirs(dest, exist_ok=True)
    copied = 0
    for name in os.listdir(work):
        if name in BACKUP_SKIP_NAMES:
            continue
        src = os.path.join(work, name)
        dst = os.path.join(dest, name)
        try:
            if os.path.isfile(src):
                shutil.copy2(src, dst)
                copied += 1
            elif os.path.isdir(src):
                shutil.copytree(
                    src,
                    dst,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                )
                copied += 1
        except Exception as e:
            print(f"[config] 备份 {name} 失败: {e}", file=sys.stderr)
    print(f"[config] 已备份 {copied} 项至 {dest}")
    return dest


def save_config_file(config, path=None):
    """写入 config.json 并刷新内存缓存。"""
    global _config_cache
    path = path or config_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    _config_cache = copy.deepcopy(config)


def load_config(force_reload=False):
    """
    加载配置：template + user 深度合并。
    仅当需写回 config.json（补全缺失字段）时备份工作目录并写盘；否则只返回内存配置。
    """
    global _config_cache
    if _config_cache is not None and not force_reload:
        return copy.deepcopy(_config_cache)

    template = _embedded_default_template()
    path = config_path()
    user_raw = _read_user_config(path)
    merged = deep_merge_config(template, user_raw)
    merged = apply_fixed_deployment_sections(template, user_raw, merged)

    if os.path.isfile(path):
        if _normalize_for_compare(user_raw) != _normalize_for_compare(merged):
            backup_work_dir_to_bak()
            save_config_file(merged, path)
            print(f"[config] 已按模板补全缺失项并写回 {path}")
        else:
            _config_cache = copy.deepcopy(merged)
    else:
        _config_cache = copy.deepcopy(merged)

    return copy.deepcopy(_config_cache)


def invalidate_config_cache():
    global _config_cache
    _config_cache = None
