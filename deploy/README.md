# Docker Compose 部署

两套 **独立** 的 `docker-compose` 项目（主巡检 + 报告接收端）。**报告推送已内嵌主程序**，无需再部署 `report_plugin`。

```
公网服务器                     内网服务器（主巡检）
┌──────────────────┐          ┌──────────────────────────────┐
│ report_receiver  │  HTTPS   │ ioc_inspection :5000         │
│ :5002 / Nginx    │ ◄────────│ 内置 patrol_report 定时推送   │
└──────────────────┘          └──────────────────────────────┘
```

`deploy/report_plugin/` 仍保留作历史参考，新部署请直接在主程序 `config.json` 中配置 `patrol_report` 段。

---

## 0. 前置：构建上下文

所有 Dockerfile 的 `context` 均为 **仓库根目录** `ioc_inspection/`（包含 `app.py`、`patrol_report_push.py` 等）。

---

## 1. 主巡检 `ioc_inspection`（内网）

```bash
cd deploy/ioc_inspection
cp .env.example .env
# 编辑 .env，确认 IOC_CONFIG_PATH 指向你的 config.json

docker compose build
docker compose up -d
```

| 项 | 说明 |
|----|------|
| 端口 | 默认 `5000` |
| 必挂卷 | `config.json`（SSH、主机、K8S、**patrol_report** 配置） |
| 环境变量 | `FLASK_DEBUG=false`（生产） |
| 注意 | 容器内需能 SSH 到被巡主机；K8S 需在 config 或挂 kubeconfig |

验证：`curl http://<内网IP>:5000/api/summary`

### 内嵌报告推送（原 report_plugin）

在 `config.json` 增加或编辑 `patrol_report` 段（密钥与接收端一致）：

```json
"patrol_report": {
  "enabled": true,
  "receiver_url": "https://patrol.example.com/api/patrol/report",
  receiver_api_key": "<YOUR_RECEIVER_API_KEY>",
  "only_on_abnormal": true,
  "schedule": {
    "enabled": true,
    "interval_minutes": 60,
    "start_hour": 9,
    "end_hour": 20,
    "max_pushes_per_day": 10
  },
  "security": {
    "hmac_secret": "<与接收端相同>",
    "admin_token": "<管理令牌>",
    "verify_ssl": true
  }
}
```

| API | 说明 |
|-----|------|
| `GET/PUT /api/config/patrol_report` | 读写推送配置（保存后自动重启调度器） |
| `GET /api/patrol/report/status` | 最近推送状态、去重指纹 |
| `POST /api/patrol/report/run` | 手动触发；Header `X-Admin-Token`；body 可选 `force` / `force_export` / `force_push` |

手动触发示例：

```bash
curl -X POST http://<主巡检IP>:5000/api/patrol/report/run \
  -H "X-Admin-Token: <admin_token>"
```

状态文件：`patrol_report_state.json`（与 `config.json` 同目录，用于去重计数）。

---

## 2. 报告接收 `report_receiver`（公网）

**必须先配置密钥**，否则 `public_mode=true` 时容器会拒绝启动。

```bash
cd deploy/report_receiver
cp .env.example .env

chmod +x generate-docker-config.sh
./generate-docker-config.sh

docker compose down
docker compose up -d
docker logs report-receiver
```

把脚本输出的 `receiver_api_key`、`hmac_secret`、`admin_token` 填入主程序 `config.json` 的 **`patrol_report`** 段（不再使用独立插件）。

**推荐 HTTPS（Nginx）：**

```bash
docker compose -f docker-compose.yml -f docker-compose.nginx.yml up -d
```

主程序里 `receiver_url` 填：`https://你的域名/api/patrol/report`

| 项 | 说明 |
|----|------|
| 端口 | 默认 `5002`（公网建议只暴露 443） |
| 数据卷 | `receiver-data` 持久化报告文件 |
| 密钥 | `public_mode=true` 时必须配置 api_key + hmac_secret |

---

## 3. 配置关系

| 配置项 | 填什么 |
|--------|--------|
| 主程序 `patrol_report.receiver_url` | 接收端 **公网 HTTPS**，如 `https://patrol.xxx.com/api/patrol/report` |
| 主程序 `patrol_report.receiver_api_key` | = 接收端 `api_key` |
| 主程序 `patrol_report.security.hmac_secret` | = 接收端 `security.hmac_secret` |
| 报告 `sourceSystem` | 自动取 `dashboard_title`（仪表盘标题） |
| 报告 `opsProjectCode` | 自动取 `alert_webhook.payload_extra.opsProjectCode` |
| 接收端 `ip_allowlist` | 可选：仅允许主巡检服务器出口 IP |

---

## 4. 常用命令

```bash
docker compose logs -f
docker compose ps
docker compose down
docker compose up -d --build
```

---

## 5. 本机快速试跑（主巡检 + 接收端）

```bash
# 终端 1
cd deploy/ioc_inspection && docker compose up -d

# 终端 2
cd deploy/report_receiver
python generate_secrets.py   # 或 generate-docker-config.sh
docker compose up -d
# 将密钥写入主程序 config.json 的 patrol_report，enabled=true 后重启主巡检
```

---

## 6. 文件一览

| 路径 | 作用 |
|------|------|
| `deploy/ioc_inspection/` | 主巡检镜像 + compose |
| `patrol_report_push.py` | 内嵌报告推送逻辑（根目录，随主程序部署） |
| `deploy/report_receiver/` | 接收端镜像 + compose + 可选 Nginx |
| `deploy/report_plugin/` | **已废弃**，仅作参考 |
