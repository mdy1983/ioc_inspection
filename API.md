# IOC 巡检服务 API 文档

主服务默认地址：`http://<host>:5000`（可通过环境变量 `PORT` 修改端口）。

除页面 `/` 与文件下载类接口外，绝大多数 API 返回 `application/json`。配置类写操作成功时通常返回 `{"ok": true}`，失败时 `{"ok": false, "error": "..."}` 并带 HTTP 4xx/5xx。

配置文件：`config.json`；主机/中间件/数据库列表分别存于 `hosts.txt`、`middleware.txt`、`databases.txt`。

---

## 目录

1. [页面](#1-页面)
2. [巡检数据](#2-巡检数据)
3. [详情查询](#3-详情查询)
4. [报告导出](#4-报告导出)
5. [告警触发](#5-告警触发)
6. [报告推送](#6-报告推送)
7. [全局与阈值配置](#7-全局与阈值配置)
8. [主机 / 中间件 / 数据库 / K8S 配置](#8-主机--中间件--数据库--k8s-配置)
9. [定时巡检与调度](#9-定时巡检与调度)
10. [钉钉与 JSON 告警配置](#10-钉钉与-json-告警配置)
11. [测试接口](#11-测试接口)
12. [报告接收端（report_receiver）接口摘要](#12-报告接收端report_receiver接口摘要)

---

## 1. 页面

### `GET /`

仪表盘 Web 界面（HTML）。

---

## 2. 巡检数据

以下接口会**实时执行巡检**（连接 SSH、K8S、数据库等），响应时间取决于资产数量与网络状况。

### `GET /api/summary`

汇总各维度正常/异常数量。

**响应示例：**

```json
{
  "host": { "total": 10, "normal": 9, "abnormal": 1 },
  "middleware": { "total": 5, "normal": 5, "abnormal": 0 },
  "k8s": { "total": 20, "normal": 18, "abnormal": 2 },
  "database": { "total": 3, "normal": 3, "abnormal": 0 },
  "k8s_cert_expiry": {
    "alert_count": 0,
    "warn_days": 7,
    "items": []
  }
}
```

| 字段 | 说明 |
|------|------|
| `k8s.abnormal` | Pod 非 Running，或近 N 天内有容器重启（N=`k8s.restart_abnormal_days`） |
| `k8s_cert_expiry` | kubeconfig 客户端证书到期预警 |

---

### `GET /api/hosts`

主机巡检列表。

**响应数组元素：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `ip` | string | IP |
| `name` | string | 显示名称 |
| `cpu` | number | CPU 使用率 % |
| `memory` | number | 内存使用率 % |
| `disk` | number | 磁盘使用率 %（取配置挂载点中最高值） |
| `status` | string | `正常` / `异常` |

---

### `GET /api/middleware`

中间件 TCP 探测列表。

| 字段 | 说明 |
|------|------|
| `ip` | IP |
| `port` | 端口 |
| `name` | 名称 |
| `status` | `正常` / `异常` |

---

### `GET /api/k8s`

K8S Pod 列表（按 `config.json` → `k8s.kubeconfigs` 与命名空间范围）。

| 字段 | 说明 |
|------|------|
| `cluster` | 集群名 |
| `namespace` | 命名空间 |
| `name` | Pod 名 |
| `status` | Phase，如 `Running` |
| `restart_count` | 最大容器重启次数 |
| `restarted_today` | 近 N 天内是否重启（用于判异常） |
| `restart_note` | 重启说明（如有） |

---

### `GET /api/databases`

数据库巡检列表。

| 字段 | 说明 |
|------|------|
| `host` / `port` | 地址 |
| `type` | `mysql` / `redis` 等 |
| `status` | `正常` / `异常` |
| `database_count` | 库数量（MySQL） |
| 其他 | 连接率、慢查询、缓存命中率等 |

---

## 3. 详情查询

### `GET /api/host/<ip>/detail`

主机详情（告警、磁盘分区、进程等）。

**路径参数：** `ip` — 主机 IP

**失败：** `404` — 主机不存在或无法连接

---

### `GET /api/k8s/pod/detail`

Pod 详情：容器状态、事件列表。

**Query 参数（必填）：**

| 参数 | 说明 |
|------|------|
| `cluster` | 集群名称 |
| `namespace` | 命名空间 |
| `name` | Pod 名称 |

**响应主要字段：**

```json
{
  "cluster": "...",
  "namespace": "...",
  "name": "...",
  "phase": "Running",
  "containers": [
    {
      "name": "app",
      "ready": true,
      "restart_count": 2,
      "state": "Running",
      "reason": "",
      "message": "",
      "last_reason": "",
      "last_message": "",
      "restart_days_ago": 1,
      "restart_abnormal_days": 3,
      "restart_note": "3天内重启过",
      "abnormal_display": "容器 app: Running ... (重启 2)"
    }
  ],
  "events": [
    { "type": "Warning", "reason": "...", "message": "...", "count": 1, "last_timestamp": "..." }
  ]
}
```

---

### `GET /api/database/<host>/<port>/detail`

数据库实例详情（连接、慢查询、告警与建议）。

**路径参数：** `host`、`port`

---

### `GET /api/k8s/namespaces`

从已配置集群拉取命名空间（配置页选 NS 用）。

**Query 参数：**

| 参数 | 必填 | 说明 |
|------|------|------|
| `cluster` | 否 | 指定集群名时只返回该集群 |

**响应：**

```json
{
  "namespaces": ["default", "kube-system"],
  "by_cluster": { "集群A": ["default"] },
  "errors": { "集群B": "连接错误信息" }
}
```

---

## 4. 报告导出

### `GET /api/export/report`

导出全量巡检报告（含异常详情），触发一次完整 `build_export_report()`。

**Query 参数：**

| 参数 | 默认 | 说明 |
|------|------|------|
| `format` | `html` | `html` 或 `xlsx` |
| `lang` | `zh` | `zh` 或 `en` |

**响应：** 文件下载（`Content-Disposition: attachment`）

---

## 5. 告警触发

### `POST /api/dingtalk/notify`

执行全量巡检，若存在异常则尝试发送**钉钉**和/或 **JSON 告警**（取决于 `config.json` 中是否启用）。

**请求体：** 无（可空 JSON）

**响应：**

```json
{ "ok": true, "sent": true }
{ "ok": true, "sent": false, "reason": "无异常" }
{ "ok": true, "sent": false, "reason": "钉钉：当前不在告警时段 9:00-20:00" }
{ "ok": false, "sent": false, "error": "钉钉发送失败原因" }
```

**发送条件（钉钉）：**

- `dingtalk.enabled = true` 且 `webhook_url` 已配置
- 当前小时在 `start_hour`～`end_hour` 内
- 未超过 `max_alerts_per_day`（0 表示不限制）
- 主机/中间件/K8S/数据库任一类有异常，或 K8S 证书到期预警

**触发方式：**

1. 仪表盘点击「开始巡检」完成后前端自动调用
2. 服务端定时任务 `dingtalk_periodic`（按 `alert_interval_hours` 在告警时段内整点执行）
3. 手动：`curl -X POST http://127.0.0.1:5000/api/dingtalk/notify`

**钉钉消息中的内网报告链接格式：**

```
{report_view_base_url}/ui/source/{dashboard_title}?api_key={receiver_api_key}&date=YYYY-MM-DD
```

`api_key` 取自 `patrol_report.receiver_api_key`；`report_view_base_url` 取自 `dingtalk.report_view_base_url`，留空则从 `receiver_url` 去掉 `/api/patrol/report` 推导。

---

## 6. 报告推送

推送到独立服务 `report_receiver`（配置在 `config.json` → `patrol_report`）。

### `GET /api/patrol/report/status`

推送模块状态（不含明文密钥）。

**响应字段：**

| 字段 | 说明 |
|------|------|
| `enabled` | 是否启用推送 |
| `receiver_url` | 接收端地址 |
| `source_system` | 即 `dashboard_title` |
| `opsProjectCode` | 来自 `alert_webhook.payload_extra` |
| `daily_push_count` | 当日已推送次数 |
| `max_pushes_per_day` | 每日上限（来自 `schedule`） |
| `last` | 最近一次推送结果摘要 |

---

### `POST /api/patrol/report/run`

手动触发报告生成并推送。

**鉴权（若配置了 `patrol_report.security.admin_token`）：**

- Header：`X-Admin-Token: <token>`
- 或 Query：`?admin_token=<token>`

**请求体（JSON，均可选）：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `force` | bool | 忽略部分去重限制 |
| `force_export` | bool | 强制生成本地报告 |
| `force_push` | bool | 强制推送 |

**示例：**

```bash
curl -X POST http://127.0.0.1:5000/api/patrol/report/run \
  -H "X-Admin-Token: YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"force\": true}"
```

---

### `GET /api/config/patrol_report`

获取报告推送配置（**不返回** `receiver_api_key`、`hmac_secret` 等密钥）。

### `PUT /api/config/patrol_report`

更新报告推送配置。密钥字段仅当请求体**显式包含**时才覆盖，避免 UI 保存时清空。

**请求体字段：**

| 字段 | 说明 |
|------|------|
| `enabled` | 是否启用 |
| `receiver_url` | 接收端 URL，如 `https://example.com/api/patrol/report` |
| `receiver_api_key` | API Key（可选，仅显式传入时更新） |
| `only_on_abnormal` | 仅异常时推送 |
| `security.hmac_secret` | HMAC 密钥（可选） |
| `security.admin_token` | 手动推送鉴权（可选） |
| `security.verify_ssl` | 是否校验 HTTPS 证书 |

---

## 7. 全局与阈值配置

### `GET /api/config/settings`

```json
{ "dashboard_title": "运维巡检仪表盘" }
```

### `PUT /api/config/settings`

| 字段 | 说明 |
|------|------|
| `dashboard_title` | 仪表盘标题；同时作为报告 `sourceSystem`、钉钉/JSON 告警项目名 |

---

### `GET /api/config/thresholds`

| 字段 | 说明 |
|------|------|
| `cpu` / `memory` / `disk` | 主机阈值 0–100 |
| `disk_watch_mounts` | 磁盘巡检挂载点数组 |

### `PUT /api/config/thresholds`

请求体同上；`disk_watch_mounts` 可为数组或逗号分隔字符串。至少保留一个挂载点。

---

## 8. 主机 / 中间件 / 数据库 / K8S 配置

### 主机 ` /api/config/hosts`

| 方法 | 说明 |
|------|------|
| `GET` | 列表 `[{ip, port, username, password, name}]` |
| `POST` | 新增，`{"items": [{...}]}` 或单对象 |
| `PUT` | 更新，`old_ip` + 新字段 |
| `DELETE` | 删除，`{"ips": ["1.2.3.4"]}` 或 `"ip": "..."` |

---

### 中间件 `/api/config/middleware`

| 方法 | 说明 |
|------|------|
| `GET` | `[{ip, port, name}]` |
| `POST` | `{"items": [{ip, port, name}]}` |
| `PUT` | `old_ip` + `old_port` + 新字段 |
| `DELETE` | `{"items": [{ip, port}]}` |

---

### 数据库 `/api/config/databases`

| 方法 | 说明 |
|------|------|
| `GET` | `[{host, port, username, password, type}]` |
| `POST` | `type` 默认 `mysql` |
| `PUT` | `old_host` + `old_port` + 新字段 |
| `DELETE` | `{"items": [{host, port}]}` |

---

### K8S `/api/config/k8s`

**GET 响应：**

```json
{
  "kubeconfigs": [
    {
      "name": "集群名",
      "content": "kubeconfig YAML 全文",
      "inspect_ns_mode": "all",
      "namespaces": []
    }
  ],
  "watch_namespaces": [],
  "restart_abnormal_days": 3,
  "cert_expiry_warn_days": 7,
  "cert_user_scope": "all"
}
```

| 字段 | 说明 |
|------|------|
| `inspect_ns_mode` | `all` 全命名空间；`selected` 仅 `namespaces` 列表 |
| `restart_abnormal_days` | 近 N 天重启视为 K8S 异常 |
| `cert_expiry_warn_days` | 证书 N 天内到期预警；`0` 关闭 |
| `cert_user_scope` | `all` / `admin_only` |

**PUT：** 传入需更新的字段；`kubeconfigs` 为完整数组替换。

---

### `POST /api/config/reset`

清空指定配置。

**请求体：**

```json
{
  "hosts": true,
  "middleware": true,
  "databases": true,
  "k8s": true
}
```

各字段为 `true` 时清空对应项。

---

## 9. 定时巡检与调度

定时逻辑由 `schedule` + `patrol_report` + `dingtalk` + `alert_webhook` 共同决定，保存相关配置后会自动重启调度器。

### `GET /api/config/schedule`

| 字段 | 说明 |
|------|------|
| `enabled` | 是否启用定时巡检任务 |
| `start_hour` / `end_hour` | 巡检时段（小时 0–23） |
| `interval_hours` | 小时间隔（`interval_minutes=0` 时用 cron 整点） |
| `interval_minutes` | `>0` 时改为每 N 分钟执行（测试用） |
| `export_local_report` | 是否生成本地 HTML |
| `report_output_dir` | 本地报告目录 |
| `max_pushes_per_day` | 每日最多推送次数，0 不限制 |
| `push_enabled` | 是否推送到接收端 |
| `receiver_url` | 接收端地址（不含密钥） |
| `only_on_abnormal` | 仅异常时推送 |

### `PUT /api/config/schedule`

请求体字段与 GET 一致。`push_enabled`、`receiver_url`、`only_on_abnormal` 写入 `patrol_report`。**不会**通过此接口修改 API Key / HMAC（请在 `config.json` 的 `patrol_report` 段配置）。

---

### `GET /api/config/schedule/status`

查看 APScheduler 状态与下次执行时间。

```json
{
  "ok": true,
  "apscheduler": true,
  "scheduler_running": true,
  "jobs": [
    {
      "id": "dingtalk_periodic",
      "next_run_time": "2026-05-20T14:00:00+08:00",
      "trigger": "cron[hour='14', minute='0', second='0']"
    }
  ]
}
```

常见 `job.id`：

| id | 说明 |
|----|------|
| `schedule_inspection` | 定时巡检 + 可选导出/推送报告 |
| `dingtalk_periodic` | 定时告警巡检（钉钉/JSON） |

---

## 10. 钉钉与 JSON 告警配置

### `GET /api/config/dingtalk`

| 字段 | 说明 |
|------|------|
| `webhook_url` | 机器人 Webhook |
| `secret` | 加签 Secret |
| `enabled` | 是否启用 |
| `start_hour` / `end_hour` | 告警时段 |
| `alert_interval_hours` | 定时巡检间隔（小时） |
| `max_alerts_per_day` | 每日上限，0 不限制 |
| `at_all` | @所有人 |
| `at_mobiles` / `at_mobiles_str` | @指定手机号 |
| `report_view_base_url` | 内网报告查看根地址 |

### `PUT /api/config/dingtalk`

请求体字段同上。保存后重启调度器。

---

### `GET /api/config/alert_webhook`

| 字段 | 说明 |
|------|------|
| `enabled` | 是否启用 |
| `url` | POST 地址 |
| `alert_type` | 默认 `SYSTEM_INSPECTION` |
| `title` | 告警标题 |
| `headers` | 自定义请求头对象 |
| `payload_extra` | 合并进 JSON 正文的扩展字段（如 `opsProjectCode`） |
| `payload_template` | JSON 字符串，深度合并覆盖正文 |
| `follow_dingtalk_schedule` | `true` 时时段与钉钉一致 |
| `start_hour` / `end_hour` | 独立时段（`follow_dingtalk_schedule=false` 时） |
| `max_alerts_per_day` | 每日上限 |
| `alert_interval_hours` | 仅 JSON、未启用钉钉时的定时间隔 |

### `PUT /api/config/alert_webhook`

请求体字段同上。

**JSON 告警正文结构（`_build_alert_webhook_payload`）：**

```json
{
  "alertType": "SYSTEM_INSPECTION",
  "sourceSystem": "仪表盘标题",
  "alertTime": "2026-05-20 14:00:00",
  "title": "巡检异常告警",
  "summary": {
    "inspectionTime": "2026-05-20 14:00:00",
    "categories": [
      { "type": "主机", "total": 10, "normal": 9, "abnormal": 1 }
    ],
    "totalAbnormal": 1,
    "abnormalDetail": "主机异常: 1个"
  },
  "opsProjectCode": "来自 payload_extra"
}
```

---

## 11. 测试接口

### `GET|POST /api/test/alert_webhook_receiver`

**仅用于本地联调 JSON 告警**，可将 `alert_webhook.url` 临时指向此地址。

| 方法 | 说明 |
|------|------|
| `POST` | 缓存最近一次 JSON 正文 |
| `GET` | 查看缓存 |

---

## 12. 报告接收端（report_receiver）接口摘要

独立服务，默认 `http://<host>:5002`。完整说明见 `deploy/report_receiver/report_receiver/README.md`。

### 上传报告

`POST /api/patrol/report`

- Header：`X-Api-Key`、可选 HMAC 签名头
- Multipart：`file`（HTML/XLSX）、`meta`（JSON，含 `sourceSystem`、`summary` 等）

### 查询报告

| 接口 | 说明 |
|------|------|
| `GET /api/patrol/reports` | 报告列表 |
| `GET /api/patrol/reports/<id>` | 下载报告文件 |
| `GET /api/patrol/reports/<id>/meta` | 报告元数据 |
| `GET /api/patrol/dashboard/summary` | 仪表盘汇总 |

### Web 查看（浏览器）

| 路径 | 说明 |
|------|------|
| `GET /ui/?api_key=...&date=YYYY-MM-DD` | 来源列表 |
| `GET /ui/source/<dir_name>?api_key=...&date=...` | 某系统当日报告列表 |
| `GET /ui/view/<report_id>?api_key=...` | 预览单份报告 |

`dir_name` 与主程序 `dashboard_title`（`sourceSystem`）经安全化后的目录名一致。

### 健康检查

`GET /health`

---

## 附录：config.json 主要段落

| 段落 | 用途 |
|------|------|
| `logging` | `level`（INFO/DEBUG）、`dir`（日志目录） |
| `dashboard_title` | 仪表盘标题 / sourceSystem |
| `thresholds` | 主机与数据库阈值 |
| `ssh` | 默认 SSH 连接参数 |
| `k8s` | 集群 kubeconfig 与 K8S 策略 |
| `dingtalk` | 钉钉告警 |
| `alert_webhook` | JSON 告警平台 |
| `schedule` | 定时巡检时段与本地导出 |
| `patrol_report` | 报告推送（含密钥，勿通过 GET API 暴露） |

---

## 附录：常用 curl 示例

```bash
# 汇总
curl http://127.0.0.1:5000/api/summary

# 手动告警
curl -X POST http://127.0.0.1:5000/api/dingtalk/notify

# 调度器状态
curl http://127.0.0.1:5000/api/config/schedule/status

# 手动推送报告
curl -X POST http://127.0.0.1:5000/api/patrol/report/run \
  -H "X-Admin-Token: YOUR_TOKEN"

# 导出 HTML 报告
curl -o report.html "http://127.0.0.1:5000/api/export/report?format=html&lang=zh"
```
