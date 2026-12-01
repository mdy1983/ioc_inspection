# -*- coding: utf-8 -*-
"""组件版本基线：部署前预存最新版本号与发布时间，巡检时与线上版本对比。

- 基线文件 version_baseline.json 随包发布（部署前预取），无网环境直接用它对比
- 有网环境可自动刷新（GitHub Releases / tags），刷新结果回写基线文件
"""
import json
import os
import re
import ssl
import time
import urllib.request

BASELINE_FILE = "version_baseline.json"

# key -> (显示名, repo, 取版本方式, tag 正则, 归一化)
SPEC = {
    'nginx':        ('Nginx', 'nginx/nginx', 'releases', None, lambda t: re.sub(r'^release-', '', t)),
    'redis':        ('Redis', 'redis/redis', 'releases', None, lambda t: t),
    'elasticsearch': ('Elasticsearch', 'elastic/elasticsearch', 'releases', None, lambda t: t.lstrip('v')),
    'rocketmq':     ('RocketMQ', 'apache/rocketmq', 'releases', None,
                     lambda t: (re.search(r'(\d+\.\d+\.\d+)$', t) or [None, t])[1] if re.search(r'(\d+\.\d+\.\d+)$', t) else t),
    'cassandra':    ('Cassandra', 'apache/cassandra', 'tags', r'^cassandra-\d+\.\d+\.\d+$',
                     lambda t: t.split('-', 1)[1]),
    'mysql':        ('MySQL', 'mysql/mysql-server', 'tags', r'^mysql-8\.4\.\d+$',
                     lambda t: t.split('-', 1)[1]),
    'postgresql':   ('PostgreSQL', 'postgres/postgres', 'tags', r'^REL_\d+_\d+$',
                     lambda t: '%s.%s' % (t.split('_')[1], t.split('_')[2])),
    'kubernetes':   ('Kubernetes', 'kubernetes/kubernetes', 'releases', None, lambda t: t.lstrip('v')),
}

UA = {'User-Agent': 'ioc-inspection-baseline', 'Accept': 'application/vnd.github+json'}
_ctx = ssl.create_default_context()

_cache = None


def baseline_path():
    return os.path.join(os.getcwd(), BASELINE_FILE)


def load_baseline():
    """读取基线（内存缓存）。"""
    global _cache
    if _cache is not None:
        return _cache
    data = {}
    for p in (baseline_path(), os.path.join(os.path.dirname(os.path.abspath(__file__)), BASELINE_FILE)):
        try:
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                break
        except Exception:
            continue
    _cache = data if isinstance(data, dict) else {}
    return _cache


def save_baseline(data):
    global _cache
    try:
        with open(baseline_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        _cache = data
        return True
    except Exception:
        return False


def _fetch_json(url, timeout=8):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=_ctx) as r:
        return json.loads(r.read().decode("utf-8"))


def _latest_from_repo(repo, mode, pattern, norm, timeout=8):
    if mode == "releases":
        d = _fetch_json("https://api.github.com/repos/%s/releases/latest" % repo, timeout)
        tag = (d.get("tag_name") or "").strip()
        if tag:
            return {"latest": norm(tag), "released_at": (d.get("published_at") or "")[:10],
                    "source": d.get("html_url") or ""}
    for page in range(1, 4):
        rows = _fetch_json("https://api.github.com/repos/%s/tags?per_page=100&page=%d" % (repo, page), timeout)
        if not rows:
            break
        for t in rows:
            raw = (t.get("name") or "").strip()
            if raw and (not pattern or re.match(pattern, raw)):
                return {"latest": norm(raw), "released_at": "", "source": "https://github.com/%s/tags" % repo}
    return None


def refresh_baseline(keys=None, timeout=8):
    """有网时自动获取最新版本并回写基线；返回本次刷新的条目。"""
    data = load_baseline()
    items = data.setdefault("items", {})
    updated = {}
    for key, (name, repo, mode, pattern, norm) in SPEC.items():
        if keys and key not in keys:
            continue
        try:
            got = _latest_from_repo(repo, mode, pattern, norm, timeout)
        except Exception:
            got = None
        if not got:
            continue
        got["name"] = name
        got["repo"] = repo
        got["checked_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        items[key] = got
        updated[key] = got
    if updated:
        data["generated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        data["note"] = "部署前预存的组件最新稳定版本基线（含发布时间）；巡检时与线上版本对比，有网环境会自动刷新。"
        save_baseline(data)
    return updated


def refresh_if_online(timeout=6, probe_timeout=4):
    """有网则自动获取最新版本；无网或失败时继续使用已预存的基线。"""
    try:
        req = urllib.request.Request("https://api.github.com/rate_limit", headers=UA)
        with urllib.request.urlopen(req, timeout=probe_timeout, context=_ctx) as r:
            r.read(64)
    except Exception:
        return {}
    try:
        return refresh_baseline(timeout=timeout)
    except Exception:
        return {}


def baseline_for(key):
    return (load_baseline().get("items") or {}).get(key) or {}


def _vnum(v):
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(x) for x in nums[:4]) if nums else None


def compare_version(installed, key):
    """与基线对比：返回 (状态, 说明)。状态取 正常/警告/异常。"""
    base = baseline_for(key)
    latest = (base.get("latest") or "").strip()
    if not installed or not latest:
        return None, ""
    a, b = _vnum(installed), _vnum(latest)
    released = (base.get("released_at") or "").strip()
    tail = "（基线发布时间 %s）" % released if released else ""
    if not a or not b:
        return None, "线上版本 %s，基线 %s" % (installed, latest)
    if a == b:
        return "正常", "线上版本 %s 与基线一致%s" % (installed, tail)
    if a < b:
        return "警告", "线上版本 %s 落后于基线 %s%s，存在已知高危漏洞未修复风险" % (installed, latest, tail)
    return "正常", "线上版本 %s 高于基线 %s%s（基线可更新）" % (installed, latest, tail)
