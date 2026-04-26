#!/usr/bin/env bash
# ============================================================
# 07_install_bot.sh — сборка и запуск Telegram-бота пользователей
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$ROOT_DIR"

# shellcheck source=/dev/null
set -a; source .env; set +a

if [[ -z "${BOT_TOKEN:-}" || "${BOT_TOKEN}" == "0000000000:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" ]]; then
  echo "❌ В .env не задан реальный BOT_TOKEN" >&2
  exit 1
fi

echo "==> Собираем образ бота"
docker compose --env-file .env build bot

echo "==> Запуск"
docker compose --env-file .env up -d bot

sleep 2
docker compose logs --tail=40 bot

echo "✅ Бот запущен. Напишите ему /start в Telegram."
