# -*- coding: utf-8 -*-
"""IOC 主程序统一日志：控制台 + 滚动文件，配置来自 config.json 的 logging 段。"""
import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

_CONFIGURED = False


def setup_logging(cfg=None):
    """初始化根日志（幂等）。cfg 为 config.json 中的 logging 对象。"""
    global _CONFIGURED
    if _CONFIGURED:
        return logging.getLogger("ioc")

    if not isinstance(cfg, dict):
        cfg = {}
    level_name = (cfg.get("level") or "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    log_dir = (cfg.get("dir") or "logs").strip() or "logs"
    try:
        os.makedirs(log_dir, exist_ok=True)
    except Exception as e:
        print(f"[ioc_logging] 无法创建日志目录 {log_dir}: {e}", file=sys.stderr)
        log_dir = None
    log_file = os.path.join(log_dir, "ioc_inspection.log") if log_dir else None

    fmt = "%(asctime)s [%(name)s] %(levelname)s %(message)s"
    datefmt = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(fmt, datefmt=datefmt)

    root = logging.getLogger()
    root.setLevel(level)

    if not root.handlers:
        ch = logging.StreamHandler()
        ch.setFormatter(formatter)
        root.addHandler(ch)

        if log_file:
            try:
                fh = RotatingFileHandler(
                    log_file,
                    maxBytes=10 * 1024 * 1024,
                    backupCount=5,
                    encoding="utf-8",
                )
                fh.setFormatter(formatter)
                root.addHandler(fh)
            except Exception as e:
                # 目录不可写（如挂载卷属主非当前用户）时降级为仅控制台输出
                root.warning("日志文件不可写，仅输出到控制台: %s", e)
                log_file = None

    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    _CONFIGURED = True
    log = logging.getLogger("ioc")
    if log_file:
        log.info("日志已启动 level=%s file=%s", level_name, os.path.abspath(log_file))
    else:
        log.info("日志已启动 level=%s（仅控制台）", level_name)
    return log


def setup_logging_from_config_file(path="config.json"):
    """从合并后的 config 读取 logging 段并初始化。"""
    cfg = {}
    try:
        from config_loader import load_config as _load_cfg
        cfg = (_load_cfg() or {}).get("logging") or {}
    except Exception:
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data.get("logging"), dict):
                    cfg = data["logging"]
        except Exception:
            pass
    return setup_logging(cfg)
