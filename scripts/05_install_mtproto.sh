#!/usr/bin/env bash
# ============================================================
# 05_install_mtproto.sh — MTProto прокси (отдельный контейнер)
# Образ: telegrammessenger/proxy — официальный от Telegram
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$ROOT_DIR"

# shellcheck source=/dev/null
set -a; source .env; set +a

# Генерация секрета, если пуст
if [[ -z "${MTPROTO_SECRET:-}" ]]; then
  SECRET=$(head -c 16 /dev/urandom | xxd -ps)
  echo "==> Сгенерирован MTPROTO_SECRET: $SECRET"
  # Записываем в .env (перезаписываем существующую строку или добавляем новую)
  if grep -q '^MTPROTO_SECRET=' .env; then
    sed -i "s|^MTPROTO_SECRET=.*|MTPROTO_SECRET=${SECRET}|" .env
  else
    echo "MTPROTO_SECRET=${SECRET}" >> .env
  fi
  MTPROTO_SECRET="$SECRET"
fi

echo "==> Запуск mtproto"
docker compose --env-file .env up -d mtproto

sleep 3
docker compose logs --tail=30 mtproto || true

# Формируем ссылку для клиента
SERVER_IP=$(curl -s https://api.ipify.org || echo "YOUR_SERVER_IP")
TG_LINK="https://t.me/proxy?server=${SERVER_IP}&port=${MTPROTO_PORT}&secret=dd${MTPROTO_SECRET}"

echo ""
echo "✅ MTProto proxy запущен на порту ${MTPROTO_PORT}"
echo "   Ссылка для клиента:"
echo "   ${TG_LINK}"
echo ""
echo "   Следующий шаг: scripts/06_configure_fail2ban.sh"
