#!/bin/sh
# 为 Docker 部署生成 config.docker.json.local（勿提交 Git）
set -e
cd "$(dirname "$0")"
OUT="${1:-config.docker.json.local}"
TEMPLATE="${2:-config.docker.json}"

if [ ! -f "$TEMPLATE" ]; then
  echo "缺少模板 $TEMPLATE"
  exit 1
fi

python3 << PY
import json
import secrets
import shutil

template = "$TEMPLATE"
out = "$OUT"
with open(template, "r", encoding="utf-8") as f:
    cfg = json.load(f)

api_key = secrets.token_urlsafe(32)
hmac_secret = secrets.token_urlsafe(48)
admin_token = secrets.token_urlsafe(24)

cfg["api_key"] = api_key
if "security" not in cfg or not isinstance(cfg["security"], dict):
    cfg["security"] = {}
cfg["security"]["hmac_secret"] = hmac_secret
cfg["security"]["require_api_key"] = True
cfg["security"]["require_hmac"] = True
cfg["security"]["public_mode"] = True

with open(out, "w", encoding="utf-8") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)

print("已写入:", out)
print("")
print("=== 接收端（本机 Docker 已挂载此文件即可）===")
print("api_key:", api_key)
print("hmac_secret:", hmac_secret)
print("")
print("=== 请同步到内网 report_plugin 配置 ===")
print("receiver_api_key:", api_key)
print("security.hmac_secret:", hmac_secret)
print("security.admin_token:", admin_token)
PY

echo ""
echo "下一步:"
echo "  1. 在 .env 中设置: RECEIVER_CONFIG_PATH=./$OUT"
echo "  2. docker compose down && docker compose up -d"
