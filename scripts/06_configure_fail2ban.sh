#!/usr/bin/env bash
# ============================================================
# 06_configure_fail2ban.sh — jail и фильтры
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

# shellcheck source=/dev/null
set -a; source "$ROOT_DIR/.env"; set +a

SSH_PORT="${SSH_PORT:-2222}"

echo "==> Копирование jail.local"
# В шаблоне подставим порт SSH
sed "s/__SSH_PORT__/${SSH_PORT}/" "$ROOT_DIR/fail2ban/jail.local" \
  > /etc/fail2ban/jail.local

echo "==> Копирование фильтров"
install -Dm644 "$ROOT_DIR/fail2ban/filter.d/marzban-api.conf" \
  /etc/fail2ban/filter.d/marzban-api.conf

echo "==> Перезапуск fail2ban"
systemctl enable fail2ban
systemctl restart fail2ban

sleep 2
fail2ban-client status
echo "✅ Fail2ban настроен."
echo "   Следующий шаг: scripts/07_install_bot.sh"
