#!/usr/bin/env bash
# ============================================================
# 04_install_marzban.sh — запуск Marzban через compose
# - Проверяет .env
# - Поднимает postgres + marzban
# - Создаёт первого админа
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$ROOT_DIR"

# shellcheck source=/dev/null
set -a; source .env; set +a

required=(DOMAIN POSTGRES_PASSWORD MARZBAN_ADMIN_USERNAME MARZBAN_ADMIN_PASSWORD MARZBAN_SUDO_USERNAME MARZBAN_SUDO_PASSWORD)
for v in "${required[@]}"; do
  if [[ -z "${!v:-}" ]]; then
    echo "❌ В .env не задано: $v" >&2
    exit 1
  fi
done

# Если пароль совпадает с дефолтом из .env.example — не продолжаем
if [[ "$POSTGRES_PASSWORD" == "CHANGE_ME_strong_password_32_chars" ]]; then
  echo "❌ Смените POSTGRES_PASSWORD в .env" >&2
  exit 1
fi

echo "==> Подготовка каталогов"
mkdir -p xray
# Если xray_config.json ещё не подложен — копируем шаблон
if [[ ! -f xray/xray_config.json ]]; then
  echo "❌ xray/xray_config.json отсутствует (должен быть в репозитории)" >&2
  exit 1
fi

echo "==> Поднимаем Postgres и Marzban"
docker compose --env-file .env up -d postgres
# Ждём готовность БД
for i in {1..30}; do
  if docker compose exec -T postgres pg_isready -U "$POSTGRES_USER" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

docker compose --env-file .env up -d marzban

echo "==> Ждём запуска Marzban (до 60с)"
for i in {1..30}; do
  if curl -fsSk "https://${DOMAIN}/api/system" >/dev/null 2>&1 || \
     curl -fsS "http://127.0.0.1:8000/api/system" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "==> Создание sudo-админа для бота (если ещё нет)"
# Marzban CLI создаёт админа идемпотентно: если уже существует, команда вернёт ошибку — игнорируем
docker compose exec -T marzban marzban-cli admin create \
  --username "$MARZBAN_SUDO_USERNAME" \
  --password "$MARZBAN_SUDO_PASSWORD" \
  --sudo 2>&1 || echo "   (возможно, админ уже существует — это ок)"

echo "✅ Marzban поднят."
echo "   Панель: https://${DOMAIN}/dashboard"
echo "   Логин:  ${MARZBAN_ADMIN_USERNAME}"
echo ""
echo "   ДАЛЕЕ ВРУЧНУЮ в панели:"
echo "   1. Войти под ${MARZBAN_ADMIN_USERNAME}"
echo "   2. Создать inbounds (VLESS Reality / Trojan) — см. docs/DEPLOYMENT.md"
echo "   3. Проверить, что Xray core стартовал: docker compose logs marzban | grep xray"
echo ""
echo "   Следующий шаг: scripts/05_install_mtproto.sh"
