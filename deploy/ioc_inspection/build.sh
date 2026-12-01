#!/usr/bin/env bash
# 一键构建 linux/amd64 镜像并导出 tar.gz
# 用法：在仓库根目录（或任意位置）执行  bash deploy/ioc_inspection/build.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/../.." && pwd)"
IMAGE_NAME="ioc_inspection"
IMAGE_TAG="amd64"
OUT_TAR="${SCRIPT_DIR}/ioc_inspection_amd64.tar.gz"

cd "${ROOT_DIR}"

echo "==> 构建 ${IMAGE_NAME}:${IMAGE_TAG} (linux/amd64)"
# 注：构建机为 x86_64 时，默认产物即 linux/amd64。
# 老版本 Docker（<19.03）不支持 --platform 参数；如构建机为 ARM/Mac，请升级 Docker 或开启 daemon experimental 后加回 --platform linux/amd64。
docker build \
  -t "${IMAGE_NAME}:${IMAGE_TAG}" \
  -f deploy/ioc_inspection/Dockerfile \
  .

echo "==> 导出镜像到 ${OUT_TAR}"
docker save "${IMAGE_NAME}:${IMAGE_TAG}" | gzip > "${OUT_TAR}"

echo "==> 完成"
echo "    镜像: ${IMAGE_NAME}:${IMAGE_TAG} (linux/amd64)"
echo "    文件: ${OUT_TAR}"
echo "    大小: $(du -h "${OUT_TAR}" | cut -f1)"
echo "    部署: 目标机执行  docker load -i ioc_inspection_amd64.tar.gz"
