# ioc_inspection x86_64 Docker 构建与部署

## 一、在哪构建？

镜像目标平台为 `linux/amd64`。构建机只需装有 Docker（Linux 服务器、带 Docker Desktop 的 Windows/Mac 均可）：

```bash
# 1. 把整个 ioc_inspection 工程目录拷到构建机（scp / sftp / u盘）
# 2. 构建 + 导出（一条命令）
bash deploy/ioc_inspection/build.sh
```

产物：`deploy/ioc_inspection/ioc_inspection_amd64.tar.gz`（docker save 导出的 gzip 包）。

## 二、目标 Linux x86 服务器部署

```bash
# 1. 导入镜像
docker load -i ioc_inspection_amd64.tar.gz
#    -> Loaded image: ioc_inspection:amd64

# 2. 准备部署目录（config 等与 docker-compose.yml 放同一目录）
mkdir -p /opt/ioc_inspection && cd /opt/ioc_inspection
cp /path/to/deploy/ioc_inspection/docker-compose.yml .
#    准备 config.json（SSH/K8S/钉钉/patrol_report 配置，可从现网 C:\mdy\ioc_inspection\config.json 复制）
#    hosts.txt / middleware.txt / databases.txt 可为空文件，之后在页面里配
touch hosts.txt middleware.txt databases.txt

# 3. 启动
docker compose up -d
docker compose logs -f

# 4. 验证
curl http://127.0.0.1:5000/api/config/schedule/status
```

打开 `http://<服务器IP>:5000` 即仪表盘。

## 三、要点

| 项 | 说明 |
|----|------|
| 基础镜像 | `python:3.11-slim-bookworm`（amd64） |
| 端口 | 5000（容器内 `PORT` 可改） |
| 时区 | Asia/Shanghai（定时巡检时段依赖） |
| 敏感配置 | `config.json` / `hosts.txt` / `middleware.txt` / `databases.txt` 不打入镜像，靠挂载；容器内 `/app` 可写，页面保存配置会写回挂载文件 |
| 注意 | `config_loader.py` 以 `config.template.json` 为 dingtalk/schedule/patrol_report 三段的固定值来源，密钥需填在打包时工程内的 template（或按需调整 config_loader） |
| 数据持久化 | `logs/`、`report/` 挂载到宿主机 |
| 健康检查 | `GET /api/config/schedule/status`，60s 一次 |

## 四、内网报告网页（report_receiver）

报告**不在巡检程序所在的机器上生成**，而是推送到独立的「报告接收端」，浏览器访问接收端查看——与其他项目共用同一台接收端、各项目按项目名分目录。

当前部署约定：

| 项 | 值 |
|----|----|
| 接收端地址 | `http://<RECEIVER_HOST>:<RECEIVER_PORT>`（容器 `report-receiver`，与 mysql8.4.3 同机） |
| 报告推送地址 | `http://<RECEIVER_HOST>:<RECEIVER_PORT>/api/patrol/report`（`patrol_report.receiver_url`） |
| 内网报告查看地址 | `http://<RECEIVER_HOST>:<RECEIVER_PORT>`（`dingtalk.report_view_base_url`） |
| 钉钉消息里的链接 | `{查看地址}/ui/source/{项目名}?api_key=xxx&date=当天日期` |
| 鉴权 | 请求头 `X-Api-Key` + `X-Timestamp`/`X-Signature`（HMAC-SHA256，密钥见 `patrol_report`） |

> 接收端按 `dashboard_title`（项目名）分目录存放，界面入口：`http://<RECEIVER_HOST>:<RECEIVER_PORT>/ui/`。

若需自建接收端（例如部署到另一台内网机器）：

```bash
cd /opt && mkdir -p report_receiver && cd report_receiver
cp -r /path/to/deploy/report_receiver/* .
# 编辑 config.docker.json：填 api_key / hmac_secret / admin_token / database 连接
bash generate-docker-config.sh        # 生成 config.json
docker compose up -d
```
（`deploy/report_receiver/` 内含 Dockerfile、compose、MySQL 变体与 Nginx HTTPS 变体。）

改完接收端地址后，需在巡检程序页面「配置管理 → 巡检配置」里同步修改两处并保存：
- **内网报告查看地址**（钉钉消息底部链接）
- **报告推送地址**（`patrol_report.receiver_url`）

## 五、常见问题

- **容器里巡检不到主机**：确认容器能 SSH 到目标网段：`docker exec -it ioc-inspection python -c "import socket;print(socket.create_connection(('IP',22),3))"`。
- **K8S 巡检失败**：kubeconfig 在页面「K8S 配置」里填，内容存于 config.json。
- **镜像导入后架构不对**：确认构建时用了 `--platform linux/amd64`（build.sh 已内置）。
- **报告推送 401**：接收端与巡检端的 `api_key` / `hmac_secret` 不一致，需与接收端 `config.json` 保持相同。
- **报告推送 200 但页面看不到**：接收端按项目名分目录，确认巡检端 `dashboard_title` 与页面上的项目名一致。

