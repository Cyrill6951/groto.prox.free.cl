#!/usr/bin/env bash
# =============================================================================
# install_all.sh — единая точка входа для развёртывания VPN-стека
#
# Использование:
#   sudo bash install_all.sh              # интерактивно (подтверждения)
#   sudo bash install_all.sh --yes        # без подтверждений (CI/re-run)
#   sudo bash install_all.sh --from 4     # начать с шага N (игнорируя state)
#   sudo bash install_all.sh --only 5     # выполнить только шаг N
#   sudo bash install_all.sh --reset      # сбросить state и начать с нуля
#
# Скрипт идемпотентный: после успешного шага пишет в .install_state,
# при повторном запуске пропускает уже выполненные шаги.
# =============================================================================
set -euo pipefail

# --- paths ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$SCRIPT_DIR"
STATE_FILE="$ROOT_DIR/.install_state"
LOG_FILE="/var/log/vpn-stack-install.log"

# --- colors ---
if [[ -t 1 ]]; then
  C_R="\033[31m"; C_G="\033[32m"; C_Y="\033[33m"; C_B="\033[34m"; C_M="\033[35m"; C_N="\033[0m"; C_BD="\033[1m"
else
  C_R=""; C_G=""; C_Y=""; C_B=""; C_M=""; C_N=""; C_BD=""
fi

log() { echo -e "${C_B}[$(date +%H:%M:%S)]${C_N} $*" | tee -a "$LOG_FILE"; }
info() { echo -e "${C_G}✓${C_N} $*" | tee -a "$LOG_FILE"; }
warn() { echo -e "${C_Y}⚠${C_N} $*" | tee -a "$LOG_FILE"; }
err()  { echo -e "${C_R}✗${C_N} $*" | tee -a "$LOG_FILE" >&2; }
step() { echo -e "\n${C_BD}${C_M}━━━ Шаг $1: $2 ━━━${C_N}" | tee -a "$LOG_FILE"; }

die() { err "$*"; exit 1; }

# --- args ---
ASSUME_YES=0
FROM_STEP=0
ONLY_STEP=0
RESET_STATE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    -y|--yes)    ASSUME_YES=1 ;;
    --from)      FROM_STEP="${2:-0}"; shift ;;
    --only)      ONLY_STEP="${2:-0}"; shift ;;
    --reset)    RESET_STATE=1 ;;
    -h|--help)
      sed -n '2,20p' "$0"; exit 0 ;;
    *) die "Неизвестный аргумент: $1" ;;
  esac
  shift
done

# --- helpers ---
confirm() {
  local prompt="${1:-Продолжить?}"
  if [[ $ASSUME_YES -eq 1 ]]; then
    info "[auto-yes] $prompt"
    return 0
  fi
  read -rp "$(echo -e "${C_Y}?${C_N} $prompt [y/N]: ")" ans
  [[ "$ans" =~ ^[Yy]$ ]]
}

mark_done() {
  local n="$1"
  grep -v "^step_${n}=" "$STATE_FILE" 2>/dev/null > "${STATE_FILE}.tmp" || true
  echo "step_${n}=done" >> "${STATE_FILE}.tmp"
  mv "${STATE_FILE}.tmp" "$STATE_FILE"
}

is_done() {
  local n="$1"
  [[ -f "$STATE_FILE" ]] && grep -q "^step_${n}=done$" "$STATE_FILE"
}

should_run() {
  local n="$1"
  # --only — выполняем только этот шаг
  if [[ $ONLY_STEP -ne 0 ]]; then
    [[ $n -eq $ONLY_STEP ]]; return
  fi
  # --from — выполняем, если n >= FROM_STEP (игнорируя state)
  if [[ $FROM_STEP -ne 0 ]]; then
    [[ $n -ge $FROM_STEP ]]; return
  fi
  # Обычный режим — пропускаем, если уже сделано
  ! is_done "$n"
}

# =============================================================================
# Preflight
# =============================================================================
preflight() {
  step "0" "Pre-flight проверки"

  # 0.1 root
  [[ $EUID -eq 0 ]] || die "Нужны права root (запускайте через sudo)"

  # 0.2 лог-файл
  mkdir -p "$(dirname "$LOG_FILE")"
  touch "$LOG_FILE"
  info "Лог: $LOG_FILE"

  # 0.3 OS
  if [[ -f /etc/os-release ]]; then
    . /etc/os-release
    if [[ "$ID" != "ubuntu" ]]; then
      warn "Обнаружена ОС $ID (ожидалась Ubuntu). Скрипт тестировался только на Ubuntu 22.04."
      confirm "Продолжить на свой страх и риск?" || die "Отменено пользователем"
    elif [[ "${VERSION_ID}" != "22.04" && "${VERSION_ID}" != "24.04" ]]; then
      warn "Ubuntu версии $VERSION_ID (рекомендована 22.04)"
      confirm "Продолжить?" || die "Отменено"
    else
      info "ОС: Ubuntu $VERSION_ID"
    fi
  else
    warn "Не удалось определить ОС"
  fi

  # 0.4 .env
  if [[ ! -f "$ROOT_DIR/.env" ]]; then
    err "Не найден $ROOT_DIR/.env"
    err "Выполните: cp .env.example .env && nano .env"
    die "Заполните .env и повторите запуск"
  fi
  # shellcheck source=/dev/null
  set -a; source "$ROOT_DIR/.env"; set +a

  local required=(DOMAIN EMAIL POSTGRES_PASSWORD MARZBAN_ADMIN_USERNAME MARZBAN_ADMIN_PASSWORD \
                  MARZBAN_SUDO_USERNAME MARZBAN_SUDO_PASSWORD BOT_TOKEN BOT_ADMIN_IDS)
  local missing=()
  for v in "${required[@]}"; do
    if [[ -z "${!v:-}" ]]; then
      missing+=("$v")
    fi
  done
  if [[ ${#missing[@]} -gt 0 ]]; then
    die ".env не заполнен: ${missing[*]}"
  fi

  # 0.5 проверки на дефолтные/небезопасные значения
  if [[ "$DOMAIN" == "vpn.example.com" ]]; then
    die "DOMAIN в .env — значение по умолчанию. Замените на реальный домен."
  fi
  if [[ "$EMAIL" == "admin@example.com" ]]; then
    die "EMAIL в .env — значение по умолчанию. Замените на реальный email."
  fi
  if [[ "$POSTGRES_PASSWORD" == "CHANGE_ME_strong_password_32_chars" ]]; then
    die "POSTGRES_PASSWORD в .env — значение по умолчанию. Смените."
  fi
  if [[ "$MARZBAN_ADMIN_PASSWORD" == "CHANGE_ME_admin_password" ]]; then
    die "MARZBAN_ADMIN_PASSWORD в .env — значение по умолчанию. Смените."
  fi
  if [[ "$MARZBAN_SUDO_PASSWORD" == "CHANGE_ME_sudo_password" ]]; then
    die "MARZBAN_SUDO_PASSWORD в .env — значение по умолчанию. Смените."
  fi
  if [[ "$BOT_TOKEN" == "0000000000:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA" ]]; then
    die "BOT_TOKEN в .env — значение по умолчанию. Получите у @BotFather."
  fi

  # 0.6 синхронизация пароля в DATABASE_URL/BOT_DB_URL (частая ошибка)
  if ! grep -q "${POSTGRES_PASSWORD}" <<< "${DATABASE_URL:-}"; then
    warn "DATABASE_URL, вероятно, не содержит POSTGRES_PASSWORD — Marzban не подключится к БД"
    warn "Текущий DATABASE_URL: ${DATABASE_URL}"
    confirm "Всё равно продолжить?" || die "Поправьте .env"
  fi
  if ! grep -q "${POSTGRES_PASSWORD}" <<< "${BOT_DB_URL:-}"; then
    warn "BOT_DB_URL не содержит POSTGRES_PASSWORD"
    confirm "Всё равно продолжить?" || die "Поправьте .env"
  fi

  info "DOMAIN=$DOMAIN"
  info "EMAIL=$EMAIL"
  info "SSH_PORT=${SSH_PORT:-2222}"
  info "Админов: ${BOT_ADMIN_IDS}"

  # 0.7 DNS → IP
  log "Проверяем DNS..."
  local server_ip
  server_ip=$(curl -fsS --max-time 5 https://api.ipify.org 2>/dev/null || \
              curl -fsS --max-time 5 https://ifconfig.me 2>/dev/null || echo "")
  if [[ -n "$server_ip" ]]; then
    info "Внешний IP сервера: $server_ip"
    local domain_ip
    domain_ip=$(getent hosts "$DOMAIN" | awk '{print $1}' | head -n1 || true)
    if [[ -z "$domain_ip" ]]; then
      warn "A-запись $DOMAIN не резолвится. Let's Encrypt не выдаст сертификат."
      confirm "Продолжить (сертификат можно получить позже вручную)?" || die "Настройте DNS"
    elif [[ "$domain_ip" != "$server_ip" ]]; then
      warn "$DOMAIN → $domain_ip, но сервер имеет IP $server_ip"
      confirm "Продолжить?" || die "Исправьте DNS"
    else
      info "DNS: $DOMAIN → $server_ip ✓"
    fi
  else
    warn "Не удалось определить внешний IP (нет доступа к api.ipify.org)"
  fi

  # 0.8 порты 80/443 свободны
  if command -v ss >/dev/null 2>&1; then
    for p in 80 443; do
      if ss -tln | awk '{print $4}' | grep -qE "[:.]${p}\$"; then
        warn "Порт $p уже кем-то занят. Сертификат и Marzban не стартуют."
        ss -tlnp | grep -E "[:.]${p}\$" || true
        confirm "Продолжить? (мы остановим занявший процесс позже)" || die "Освободите порт $p"
      fi
    done
  fi

  # 0.9 скрипты на месте
  for n in 01 02 03 04 05 06 07; do
    local s="$ROOT_DIR/scripts/${n}_"*.sh
    # shellcheck disable=SC2086
    ls $s >/dev/null 2>&1 || die "Не найден скрипт scripts/${n}_*.sh"
  done
  info "Все 7 скриптов установки найдены"

  # 0.10 место на диске
  local free_gb
  free_gb=$(df -BG --output=avail / | tail -n1 | tr -dc '0-9')
  if [[ -n "$free_gb" && "$free_gb" -lt 5 ]]; then
    warn "На / осталось ${free_gb}GB (рекомендуется ≥5GB)"
    confirm "Продолжить?" || die "Освободите место"
  fi

  if [[ $RESET_STATE -eq 1 ]]; then
    rm -f "$STATE_FILE"
    info "State сброшен"
  fi

  info "Pre-flight: OK"
  echo ""
}

# =============================================================================
# Шаги
# =============================================================================
run_step() {
  local n="$1"
  local title="$2"
  local script="$3"

  if ! should_run "$n"; then
    info "Шаг $n ($title) уже выполнен — пропускаю (--from N / --reset чтобы перезапустить)"
    return 0
  fi

  step "$n" "$title"

  if [[ $ASSUME_YES -eq 0 && "$n" == "1" ]]; then
    warn "Этот шаг изменит SSH-порт на ${SSH_PORT:-2222} и включит UFW."
    warn "После шага скрипт остановится — нужно переподключиться по новому порту и запустить install_all.sh снова."
    confirm "Начинаем?" || die "Отменено"
  fi

  if bash "$script" 2>&1 | tee -a "$LOG_FILE"; then
    mark_done "$n"
    info "Шаг $n: OK"
  else
    err "Шаг $n упал. Смотрите $LOG_FILE"
    err "После исправления запустите: sudo bash install_all.sh --from $n"
    exit 1
  fi
}

# =============================================================================
# Main
# =============================================================================
main() {
  echo -e "${C_BD}${C_M}"
  cat <<'EOF'
╔════════════════════════════════════════════════════╗
║     VPN-stack installer (Marzban + MTProto + Bot)  ║
╚════════════════════════════════════════════════════╝
EOF
  echo -e "${C_N}"

  preflight

  # Шаг 1 — меняет SSH-порт, поэтому требует переподключения после
  if should_run 1; then
    run_step 1 "Подготовка сервера (SSH, UFW, базовые пакеты)" \
                "$ROOT_DIR/scripts/01_prepare_server.sh"

    # Если это первый запуск и шаг 1 только что отработал — выходим с инструкцией
    warn "══════════════════════════════════════════════════════"
    warn "  SSH теперь на порту ${SSH_PORT:-2222}."
    warn "  Завершите этот SSH-сеанс и переподключитесь:"
    warn "    ssh -p ${SSH_PORT:-2222} <user>@<server>"
    warn "  Затем повторно запустите:"
    warn "    cd $ROOT_DIR && sudo bash install_all.sh --yes"
    warn "══════════════════════════════════════════════════════"
    exit 0
  fi

  run_step 2 "Docker Engine + Compose v2"        "$ROOT_DIR/scripts/02_install_docker.sh"
  run_step 3 "SSL-сертификат (Let's Encrypt)"    "$ROOT_DIR/scripts/03_configure_ssl.sh"
  run_step 4 "Marzban + Xray + PostgreSQL"        "$ROOT_DIR/scripts/04_install_marzban.sh"

  # После шага 4 — ручная пауза для создания inbounds в панели
  if ! is_done "4_postcheck"; then
    step "4.5" "Настройка inbounds в панели Marzban"
    warn "══════════════════════════════════════════════════════"
    warn "  Откройте панель: https://${DOMAIN}/dashboard"
    warn "  Логин:  ${MARZBAN_ADMIN_USERNAME}"
    warn "  Пароль: (из .env — MARZBAN_ADMIN_PASSWORD)"
    warn ""
    warn "  СОЗДАЙТЕ inbounds (иначе бот выдаст пустую подписку):"
    warn "    1. VLESS + Reality (порт 443, SNI www.google.com)"
    warn "    2. Trojan + WS + TLS (порт 2053, path /trojan)"
    warn ""
    warn "  Пошаговая инструкция: docs/DEPLOYMENT.md → «4. Marzban + Xray»"
    warn "══════════════════════════════════════════════════════"
    if [[ $ASSUME_YES -eq 0 ]]; then
      confirm "Inbounds созданы? Продолжаем?" || die "Создайте inbounds и запустите --from 5"
    else
      warn "[auto-yes] Пропускаю проверку inbounds — убедитесь, что они созданы"
    fi
    mark_done "4_postcheck"
  fi

  run_step 5 "MTProto proxy"                     "$ROOT_DIR/scripts/05_install_mtproto.sh"
  run_step 6 "Fail2ban"                          "$ROOT_DIR/scripts/06_configure_fail2ban.sh"
  run_step 7 "Telegram Bot"                      "$ROOT_DIR/scripts/07_install_bot.sh"

  # Финальная проверка — все контейнеры подняты
  step "Final" "Проверка"
  log "docker compose ps:"
  cd "$ROOT_DIR"
  docker compose ps | tee -a "$LOG_FILE" || true

  echo ""
  info "═══════════════════════════════════════════════════════"
  info "  ✅ Установка завершена!"
  info "═══════════════════════════════════════════════════════"
  info "  Панель Marzban: https://${DOMAIN}/dashboard"
  info "  Логин:          ${MARZBAN_ADMIN_USERNAME}"
  info "  Бот:            напишите /start вашему боту в Telegram"
  info "  MTProto:        https://t.me/proxy?server=${DOMAIN}&port=${MTPROTO_PORT:-8443}&secret=dd\${MTPROTO_SECRET}"
  info ""
  info "  Логи:           docker compose logs -f <service>"
  info "  Статус:         docker compose ps"
  info "  Файл лога:      $LOG_FILE"
  info "═══════════════════════════════════════════════════════"
}

main "$@"
