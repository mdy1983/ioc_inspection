# 巡检报告接收服务

接收插件推送的 HTML/XLSX。**公网部署请务必阅读 [SECURITY.md](SECURITY.md)。**

## 快速开始（内网测试）

```bash
cd report_receiver
python -m pip install -r requirements.txt
python generate_secrets.py   # 生成并同步密钥
python receiver_app.py
```

默认端口 **5002**。`public_mode=true` 时未配置密钥将**拒绝启动**。

业务日志（API Key / HMAC 失败、入库成功）输出到 stdout，默认 `INFO`；调试设 `LOG_LEVEL=DEBUG`。

## Web 查看

- 默认展示**当天**（`DATE(received_at)`）有报告的环境列表。
- URL 参数 `date=YYYY-MM-DD` 按天筛选；日期选择器改选后自动刷新，无需点查询。
- 进入某环境后同样可按日期切换，仅列出该日期的 HTML 报告。
- 报告列表支持**弹窗 iframe 预览**（Esc / 点击遮罩关闭，可新标签打开）。

## 配置要点

| 配置项 | 说明 |
|--------|------|
| `api_key` | 所有受保护接口必填（除 health 可选） |
| `security.hmac_secret` | 与插件一致，上传签名校验 |
| `security.ip_allowlist` | 如 `["1.2.3.4", "10.0.0.0/8"]`，空=不限制 |
| `security.public_mode` | `true` 启用公网严格校验 |
| `max_upload_mb` | 单文件上限 |

## 接口

- `POST /api/patrol/report` — 上传（需 Key + HMAC）
- `GET /api/patrol/reports` — 列表
- `GET /api/patrol/reports/<uuid>` — 下载
- `GET /health` — 最小健康检查

## 联调

```bash
# 1. 主巡检 5000  2. 本服务 5002  3. 插件 5001
curl -X POST http://127.0.0.1:5001/api/run -H "X-Admin-Token: <admin_token>"
```
