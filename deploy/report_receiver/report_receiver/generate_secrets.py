# -*- coding: utf-8 -*-
"""生成 api_key / hmac_secret，写入 config.json（保留其它字段）。"""
import json
import os
import secrets

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(APP_DIR)
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
PLUGIN_CONFIG_PATH = os.path.join(ROOT_DIR, "report_plugin", "config.json")


def main():
    api_key = secrets.token_urlsafe(32)
    hmac_secret = secrets.token_urlsafe(48)
    admin_token = secrets.token_urlsafe(24)

    cfg = {}
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    cfg["api_key"] = api_key
    if "security" not in cfg or not isinstance(cfg["security"], dict):
        cfg["security"] = {}
    cfg["security"]["hmac_secret"] = hmac_secret
    cfg["security"]["require_api_key"] = True
    cfg["security"]["require_hmac"] = True
    cfg["security"]["public_mode"] = True
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    if os.path.exists(PLUGIN_CONFIG_PATH):
        with open(PLUGIN_CONFIG_PATH, "r", encoding="utf-8") as f:
            pc = json.load(f)
        pc["receiver_api_key"] = api_key
        if "security" not in pc or not isinstance(pc["security"], dict):
            pc["security"] = {}
        pc["security"]["hmac_secret"] = hmac_secret
        pc["security"]["admin_token"] = admin_token
        with open(PLUGIN_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(pc, f, ensure_ascii=False, indent=2)
        print("已同步 report_plugin/config.json")

    print("已写入 report_receiver/config.json")
    print("api_key / receiver_api_key:", api_key)
    print("hmac_secret:", hmac_secret)
    print("admin_token (插件 X-Admin-Token):", admin_token)


if __name__ == "__main__":
    main()
