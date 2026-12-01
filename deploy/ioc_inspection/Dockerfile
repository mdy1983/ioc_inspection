# IOC 巡检主程序 — linux/amd64 (x86_64)
# 构建命令见同目录 build.sh：
#   docker build --platform linux/amd64 -t ioc_inspection:amd64 -f deploy/ioc_inspection/Dockerfile <仓库根目录>
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FLASK_DEBUG=false \
    TZ=Asia/Shanghai \
    PORT=5000

# tzdata 用于 Asia/Shanghai 时区（定时巡检时段依赖本地时间）
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime \
    && echo $TZ > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先装依赖，充分利用层缓存（走阿里云 PyPI 镜像，内网构建更快更稳）
COPY requirements.txt ./
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt \
    && chmod -R a+rX /usr/local/lib/python3.11/site-packages

# 源码与静态资源（config.json / hosts.txt 等敏感运行配置不打入镜像，部署时挂载）
# 用通配复制全部根目录 Python 模块，避免新增模块漏打包
COPY *.py ./
COPY version_baseline.json ./version_baseline.json
COPY config.template.json ./
COPY templates/ ./templates/
COPY static/ ./static/

RUN mkdir -p logs report \
    && useradd -m -u 1000 ioc \
    && chown -R ioc:ioc /app
# 说明：部署时宿主机的 ./logs、./report 会以 bind mount 方式挂载到 /app/logs、/app/report，
# 挂载目录属宿主 root，容器内非 root 用户无法写入会导致启动失败，因此容器以 root 运行。
# 如需非 root 运行，请把挂载卷属主改为 uid 1000 并恢复下方 USER ioc。
USER root

EXPOSE 5000

HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/config/schedule/status', timeout=8)" || exit 1

CMD ["python", "app.py"]
