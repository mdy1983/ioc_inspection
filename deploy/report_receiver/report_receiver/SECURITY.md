# 公网部署安全说明

接收服务面向公网时，请按本清单配置，降低被扫、撞库、恶意上传等风险。

## 1. 必做：生成密钥

```bash
cd report_receiver
python generate_secrets.py
```

会写入：

- `api_key`（≥24 字符，请求头 `X-Api-Key`）
- `security.hmac_secret`（≥32 字符，与插件共用）
- 同步到 `report_plugin` 的 `receiver_api_key`、`hmac_secret`、`admin_token`

**勿将 config.json 提交到 Git。**

## 2. 传输层：HTTPS

- 公网只暴露 **Nginx / 云 LB**，终止 TLS，反代到 `127.0.0.1:5002`。
- 不要将 Flask 直接暴露在 0.0.0.0:5002 且无防火墙。

示例 Nginx 片段：

```nginx
limit_req_zone $binary_remote_addr zone=patrol:10m rate=10r/m;

server {
    listen 443 ssl;
    server_name patrol.example.com;
    client_max_body_size 55m;

    location /api/patrol/report {
        limit_req zone=patrol burst=5 nodelay;
        proxy_pass http://127.0.0.1:5002;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

## 3. 已内置防护

| 能力 | 说明 |
|------|------|
| API Key | 常量时间比较，防时序攻击 |
| HMAC 签名 | `X-Timestamp` + `X-Signature`，防篡改与重放（时间窗默认 5 分钟） |
| eventId 去重 | 同 `eventId` 在 TTL 内拒绝重复上传 |
| 限流 | 按 IP：默认 60/min，上传 10/min，读取 30/min |
| IP 白名单 | `security.ip_allowlist` 可填 IP 或 CIDR |
| 文件校验 | 仅 `.html` / `.xlsx`，校验文件头 |
| 请求体上限 | `max_upload_mb` + Flask `MAX_CONTENT_LENGTH` |
| 安全响应头 | `nosniff`、`DENY` 框架、`CSP` 等 |
| UUID 路径 | 下载接口仅接受合法 UUID，防路径穿越 |
| 公网启动校验 | `public_mode=true` 且密钥不足则拒绝启动 |

## 4. 插件（内网）

- 默认 `host: 127.0.0.1`，**不要**把插件端口暴露公网。
- 管理接口需 `X-Admin-Token`（`generate_secrets.py` 会生成）。
- `verify_ssl: true` 时对接 HTTPS 接收端。

## 5. 推荐运维

- 防火墙：仅允许插件所在机器 IP 访问接收端 443。
- 定期轮换 `api_key` / `hmac_secret`。
- 日志与告警：关注 401/429/413 突增。
- 生产使用 gunicorn + 非 root 用户，不用 `debug=True`。
- 报告目录权限：`storage/reports` 仅服务账户可写。

## 6. 上传请求头（插件自动带）

```
X-Api-Key: <api_key>
X-Timestamp: <unix秒>
X-Signature: HMAC-SHA256(secret, "{ts}\n{file_sha256}\n{meta_json}")
```

## 7. 仍须注意

- 限流为**单进程内存**实现，多 worker 时每进程独立计数；高可用请在 Nginx 再加 `limit_req`。
- `api_key` 泄露等同于上传权限，请与 `hmac_secret` 分开保管。
- 列表/下载接口同样需 API Key，避免报告被枚举下载。
