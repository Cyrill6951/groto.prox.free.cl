# Marzban

Официальный репозиторий: https://github.com/Gozargah/Marzban

## Первый вход

1. Панель: `https://<DOMAIN>/dashboard`
2. Логин/пароль — из `.env` (`MARZBAN_ADMIN_USERNAME` / `MARZBAN_ADMIN_PASSWORD`).

## Inbounds, которые нужно создать вручную

Бот создаёт **пользователей**, но inbounds в Xray создаёт админ через UI Marzban.

**Рекомендуемые inbounds:**

### 1. VLESS + Reality (основной)

| Поле | Значение |
|------|----------|
| Protocol | `vless` |
| Tag | `VLESS_TCP_REALITY` |
| Port | `443` |
| Network | `tcp` |
| Security | `reality` |
| SNI / dest | `www.google.com` (или `www.microsoft.com`, `www.apple.com`) |
| Flow | `xtls-rprx-vision` |

Приватный ключ генерируется Marzban'ом или командой:
```bash
docker compose exec marzban xray x25519
```
Публичный ключ Marzban покажет клиенту в подписке.

### 2. Trojan + WS + TLS (резерв/обход)

| Поле | Значение |
|------|----------|
| Protocol | `trojan` |
| Tag | `TROJAN_WS` |
| Port | `2053` (или другой, не 443) |
| Network | `ws` |
| Path | `/trojan` |
| Security | `tls` (использует сертификат Let's Encrypt) |

### 3. VMess (опционально)

По желанию — VMess over WebSocket на отдельном порту.

## Sudo-админ для бота

Бот использует отдельного админа (`MARZBAN_SUDO_*` из `.env`) для вызовов API.
Создаётся автоматически скриптом `04_install_marzban.sh`.

## Полезные команды

```bash
# Логи
docker compose logs -f marzban

# CLI
docker compose exec marzban marzban-cli --help
docker compose exec marzban marzban-cli admin list

# Перезапуск Xray-ядра без перезапуска панели
docker compose exec marzban marzban-cli core restart
```
