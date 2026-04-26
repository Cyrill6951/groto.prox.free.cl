#!/usr/bin/env bash
# ============================================================
# 03_configure_ssl.sh — получение SSL от Let's Encrypt
# Использует standalone режим: на 80 порту не должно быть ничего.
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
# shellcheck source=/dev/null
set -a; source "$ROOT_DIR/.env"; set +a

if [[ -z "${DOMAIN:-}" || "${DOMAIN}" == "vpn.example.com" ]]; then
  echo "❌ В .env не задан реальный DOMAIN" >&2
  exit 1
fi
if [[ -z "${EMAIL:-}" ]]; then
  echo "❌ В .env не задан EMAIL" >&2
  exit 1
fi

# Проверяем, что домен указывает на этот сервер
SERVER_IP=$(curl -s https://api.ipify.org || true)
DOMAIN_IP=$(dig +short "${DOMAIN}" | tail -n1 || true)
if [[ -n "$SERVER_IP" && -n "$DOMAIN_IP" && "$SERVER_IP" != "$DOMAIN_IP" ]]; then
  echo "⚠️  Внимание: A-запись ${DOMAIN} → ${DOMAIN_IP}, а сервер имеет IP ${SERVER_IP}"
  read -rp "Продолжить всё равно? (y/N): " ans
  [[ "$ans" =~ ^[Yy]$ ]] || exit 1
fi

echo "==> Остановка сервисов, занимающих 80 порт"
# Если кто-то уже висит на 80 (nginx, caddy) — остановим на время
fuser -k 80/tcp 2>/dev/null || true

CERT_PATH="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"
if [[ -f "$CERT_PATH" ]]; then
  # Сертификат уже есть — проверяем срок
  if openssl x509 -in "$CERT_PATH" -noout -checkend 2592000 >/dev/null 2>&1; then
    echo "==> Сертификат для ${DOMAIN} уже существует и валиден ещё >30 дней — пропускаю запрос"
    echo "    Обновление управляется cron'ом."
  else
    echo "==> Сертификат для ${DOMAIN} истекает — запускаю renew"
    fuser -k 80/tcp 2>/dev/null || true
    certbot renew --standalone --non-interactive
  fi
else
  echo "==> Запрос сертификата для ${DOMAIN}"
  certbot certonly \
    --standalone \
    --non-interactive \
    --agree-tos \
    --email "${EMAIL}" \
    -d "${DOMAIN}"
fi

echo "==> Настройка автообновления (cron)"
CRON_LINE='0 3 * * * certbot renew --quiet --deploy-hook "docker compose -f /opt/vpn-stack/docker-compose.yml restart marzban"'
( crontab -l 2>/dev/null | grep -v 'certbot renew' ; echo "$CRON_LINE" ) | crontab -

echo "✅ Сертификат получен:"
ls -la "/etc/letsencrypt/live/${DOMAIN}/"
echo "   Следующий шаг: scripts/04_install_marzban.sh"
