# -*- coding: utf-8 -*-
"""Security helpers: HMAC signing, rate limit, upload validation, IP allowlist."""
import hashlib
import hmac
import ipaddress
import os
import re
import threading
import time
import uuid
from typing import Tuple

# ZIP (xlsx) magic
_XLSX_MAGIC = b"PK\x03\x04"
_HTML_MARKERS = (b"<!DOCTYPE", b"<!doctype", b"<html", b"<HTML")


def secure_compare(a: str, b: str) -> bool:
    if a is None or b is None:
        return False
    return hmac.compare_digest(str(a).encode("utf-8"), str(b).encode("utf-8"))


def is_valid_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value).strip())
        return True
    except (ValueError, AttributeError, TypeError):
        return False


def client_ip_from_request(req) -> str:
    """Trust X-Forwarded-For only when behind reverse proxy; use first hop."""
    xff = (req.headers.get("X-Forwarded-For") or "").strip()
    if xff:
        return xff.split(",")[0].strip()
    xreal = (req.headers.get("X-Real-IP") or "").strip()
    if xreal:
        return xreal
    return req.remote_addr or "0.0.0.0"


def ip_allowed(client_ip: str, allowlist) -> bool:
    if not allowlist:
        return True
    if not isinstance(allowlist, list):
        return True
    try:
        ip_obj = ipaddress.ip_address(client_ip)
    except ValueError:
        return False
    for entry in allowlist:
        s = str(entry).strip()
        if not s:
            continue
        try:
            if "/" in s:
                if ip_obj in ipaddress.ip_network(s, strict=False):
                    return True
            else:
                if ip_obj == ipaddress.ip_address(s):
                    return True
        except ValueError:
            continue
    return False


class RateLimiter:
    """Simple per-key sliding window limiter (in-memory, single process)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._buckets = {}

    def allow(self, key: str, limit: int, window_sec: int = 60) -> bool:
        if limit <= 0:
            return True
        now = time.time()
        cutoff = now - window_sec
        with self._lock:
            hits = self._buckets.get(key, [])
            hits = [t for t in hits if t > cutoff]
            if len(hits) >= limit:
                self._buckets[key] = hits
                return False
            hits.append(now)
            self._buckets[key] = hits
            if len(self._buckets) > 10000:
                self._prune(cutoff)
            return True

    def _prune(self, cutoff: float):
        dead = []
        for k, hits in self._buckets.items():
            nh = [t for t in hits if t > cutoff]
            if nh:
                self._buckets[k] = nh
            else:
                dead.append(k)
        for k in dead:
            self._buckets.pop(k, None)


class ReplayGuard:
    """Reject duplicate eventId / signature within TTL."""

    def __init__(self, max_entries: int = 5000):
        self._lock = threading.Lock()
        self._seen = {}
        self._max = max_entries

    def check_and_mark(self, key: str, ttl_sec: int) -> bool:
        """Return True if key is new (allowed), False if replay."""
        if not key:
            return True
        now = time.time()
        with self._lock:
            self._purge(now, ttl_sec)
            if key in self._seen:
                return False
            self._seen[key] = now
            if len(self._seen) > self._max:
                self._purge(now, ttl_sec, force=True)
            return True

    def _purge(self, now: float, ttl_sec: int, force: bool = False):
        cutoff = now - ttl_sec
        dead = [k for k, t in self._seen.items() if t < cutoff]
        for k in dead:
            del self._seen[k]
        if force and len(self._seen) > self._max:
            items = sorted(self._seen.items(), key=lambda x: x[1])
            for k, _ in items[: len(self._seen) - self._max // 2]:
                del self._seen[k]


def file_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_upload_signature(secret: str, timestamp: str, file_hash: str, meta_json: str) -> str:
    payload = f"{timestamp}\n{file_hash}\n{meta_json}"
    return hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_upload_signature(
    secret: str,
    timestamp_header: str,
    signature_header: str,
    file_bytes: bytes,
    meta_json: str,
    tolerance_sec: int = 300,
) -> Tuple[bool, str]:
    if not secret:
        return False, "未配置 hmac_secret"
    if not timestamp_header or not signature_header:
        return False, "缺少签名头"
    try:
        ts = int(timestamp_header)
    except ValueError:
        return False, "时间戳无效"
    now = int(time.time())
    if abs(now - ts) > tolerance_sec:
        return False, "请求已过期或时间戳偏差过大"
    fh = file_sha256(file_bytes)
    expected = build_upload_signature(secret, str(ts), fh, meta_json)
    if not secure_compare(expected, signature_header.strip()):
        return False, "签名校验失败"
    return True, ""


def safe_filename(name: str, default: str = "report.html") -> str:
    name = (name or default).strip()
    name = os.path.basename(name.replace("\\", "/"))
    if not name or name in (".", ".."):
        name = default
    return re.sub(r'[<>:"|?*]', "_", name)


def allowed_extension(filename: str, allowed_exts) -> bool:
    if not allowed_exts:
        return True
    ext = os.path.splitext(filename)[1].lower()
    allowed = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in allowed_exts}
    return ext in allowed


def validate_report_content(data: bytes, filename: str) -> Tuple[bool, str]:
    """Reject executables / polyglot uploads; allow HTML and XLSX only."""
    if not data:
        return False, "文件为空"
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".xlsx":
        if not data.startswith(_XLSX_MAGIC):
            return False, "xlsx 文件头校验失败"
        return True, ""
    if ext == ".html" or ext == ".htm":
        sample = data[:4096].lstrip()
        if any(sample.startswith(m) for m in _HTML_MARKERS):
            return True, ""
        if b"<" in sample[:512]:
            return True, ""
        return False, "html 内容校验失败"
    return False, "不允许的文件类型"
