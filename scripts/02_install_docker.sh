#!/usr/bin/env bash
# ============================================================
# 02_install_docker.sh — Docker Engine + Compose v2 из официального репо
# ============================================================
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "❌ Нужны права root" >&2
  exit 1
fi

if command -v docker >/dev/null 2>&1; then
  echo "✓ Docker уже установлен: $(docker --version)"
else
  echo "==> Установка Docker"
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
    gpg --dearmor -o /etc/apt/keyrings/docker.gpg
  chmod a+r /etc/apt/keyrings/docker.gpg

  echo \
    "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
    https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
    > /etc/apt/sources.list.d/docker.list

  apt-get update -y
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

  systemctl enable --now docker
fi

echo "==> Проверка"
docker --version
docker compose version

echo "✅ Docker готов."
echo "   Следующий шаг: scripts/03_configure_ssl.sh"
