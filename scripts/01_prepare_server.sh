#!/usr/bin/env bash
# ============================================================
# 01_prepare_server.sh — подготовка свежего Ubuntu 22.04
# - Обновление системы
# - Базовые пакеты
# - Смена SSH-порта
# - UFW (без открытого 5432!)
# ============================================================
set -euo pipefail

# Проверка root
if [[ $EUID -ne 0 ]]; then
  echo "❌ Скрипт должен быть запущен от root" >&2
  exit 1
fi

# Загружаем .env
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
if [[ ! -f "$ROOT_DIR/.env" ]]; then
  echo "❌ Не найден $ROOT_DIR/.env — скопируйте из .env.example и заполните" >&2
  exit 1
fi
# shellcheck source=/dev/null
set -a; source "$ROOT_DIR/.env"; set +a

SSH_PORT="${SSH_PORT:-2222}"

echo "==> Обновление системы"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get upgrade -y

echo "==> Установка базовых пакетов"
apt-get install -y \
  curl wget git vim jq unzip \
  ca-certificates gnupg lsb-release \
  ufw fail2ban \
  certbot \
  software-properties-common \
  htop net-tools dnsutils

echo "==> Настройка часового пояса: ${TZ:-Europe/Moscow}"
timedatectl set-timezone "${TZ:-Europe/Moscow}"

echo "==> Настройка SSH (порт ${SSH_PORT})"
SSHD_CONFIG=/etc/ssh/sshd_config
cp "$SSHD_CONFIG" "${SSHD_CONFIG}.bak.$(date +%s)"

# Убираем возможные предыдущие Port-директивы
sed -i -E 's/^[#[:space:]]*Port[[:space:]]+[0-9]+/#&/' "$SSHD_CONFIG"
echo "Port ${SSH_PORT}" >> "$SSHD_CONFIG"

# Безопасные дефолты
sed -i -E 's/^[#[:space:]]*PermitRootLogin.*/PermitRootLogin prohibit-password/' "$SSHD_CONFIG"
sed -i -E 's/^[#[:space:]]*PasswordAuthentication.*/PasswordAuthentication yes/' "$SSHD_CONFIG"
# ⚠️ Рекомендуется после добавления SSH-ключа переключить PasswordAuthentication в no.

systemctl restart ssh || systemctl restart sshd

echo "==> Настройка UFW"
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow "${SSH_PORT}/tcp" comment 'SSH'
ufw allow 80/tcp             comment 'HTTP (certbot/redirect)'
ufw allow 443/tcp            comment 'HTTPS (Marzban panel + Xray TLS)'
ufw allow 443/udp            comment 'HTTPS/QUIC (optional)'
ufw allow "${MTPROTO_PORT:-8443}/tcp" comment 'MTProto proxy'
# ВНИМАНИЕ: 5432 (PostgreSQL) НЕ открываем — БД должна быть только внутри docker.
ufw --force enable

echo "==> Включаем unattended-upgrades (security only)"
apt-get install -y unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "✅ Сервер подготовлен."
echo "   SSH теперь на порту ${SSH_PORT}"
echo "   Следующий шаг: scripts/02_install_docker.sh"
