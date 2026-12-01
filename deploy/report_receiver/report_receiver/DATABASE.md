# 报告元数据 — MySQL 8 设计

- **文件**：`storage/reports/<source_dir>/*.html`
- **元数据**：MySQL 8 库 `patrol_reports`（默认）

## 配置 `config.json`

```json
"database": {
  "host": "192.168.1.100",
  "port": 3306,
  "user": "patrol",
  "password": "<YOUR_PASSWORD>",
  "database": "patrol_reports",
  "charset": "utf8mb4",
  "ssl_disabled": true,
  "migrate_json_on_startup": true
}
```

| 字段 | 说明 |
|------|------|
| `ssl_disabled` | 默认 `true`，内网不用 TLS；PyMySQL 会在非 SSL 下自动向服务端索取公钥（需 `pip install cryptography`） |
| `server_public_key` | 可选 PEM 公钥，与 DBeaver 预置公钥类似 |

环境变量可覆盖：`PATROL_DB_HOST`、`PATROL_DB_PORT`、`PATROL_DB_USER`、`PATROL_DB_PASSWORD`、`PATROL_DB_NAME`。

本地 `config.json` 未配置 `database` 时会默认连 `127.0.0.1`，与 DBeaver 里填的远程地址不一致时会报「积极拒绝」。

Compose 内网访问时 `host` 填 `mysql`（服务名）。

启动时会自动：

1. `CREATE DATABASE IF NOT EXISTS patrol_reports`
2. `CREATE TABLE IF NOT EXISTS` 四张表

## 表说明

| 表 | 用途 |
|----|------|
| `patrol_source` | 巡检来源（source_system / source_dir） |
| `patrol_report` | 每次推送一条，`meta_json` 全量可追溯 |
| `patrol_report_metric` | 按维度展开，看板时序统计 |
| `patrol_cert_alert` | K8S 证书到期明细 |

## 看板 API

`GET /api/patrol/dashboard/summary?days=7`

## 与 SQLite 迁移

旧版 `storage/patrol.db` 不再使用；若有历史 `index.json`，设 `migrate_json_on_startup: true` 首次导入。

## 手动建库

见 `deploy/report_receiver/sql/init_mysql.sql`
