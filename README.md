# IOC 运维巡检系统

一个基于 Flask 的自动化运维巡检系统，支持主机、中间件、K8S、数据库、安全类巡检，
并提供普通巡检、深度巡检、安全巡检三种独立巡检模式与报告推送。

## 目录结构

- `app.py` — Flask 主程序与巡检 API
- `component_checks.py` / `mw_checks.py` — 组件与中间件深度巡检实现
- `security_checks.py` / `security_checklist.py` — 安全巡检实现与清单
- `middleware_checklist.py` — 中间件深度巡检清单
- `k8s_exec.py` — K8S 集群内 Pod exec 执行器
- `patrol_report_push.py` — 报告生成与接收端推送
- `templates/` / `static/` — 页面与报告模板
- `deploy/` — Docker 构建与报告接收端部署文件
- `config.template.json` — 配置模板（**请复制为 config.json 后填写**）

## 快速开始

```bash
pip install -r requirements.txt
cp config.template.json config.json
# 编辑 config.json：填写主机 SSH、钉钉机器人、接收端地址等
python app.py
```

Docker 部署见 `deploy/ioc_inspection/BUILD.md`。

## 安全说明

- 本仓库**不包含**任何真实主机清单、账号密码、API Key 或 Webhook Token。
- `config.json`、`hosts.txt`、`middleware.txt`、`databases.txt` 及 `*_state.json` 为本地运行文件，
  已加入 `.gitignore`，请勿提交到仓库。
- 模板中的 `<YOUR_*>` / `<RECEIVER_*>` 占位符请替换为自己的配置。
- 深度巡检周期默认 7 天，可在页面「配置管理 → 巡检配置 → 深度巡检」调整。
