# Развёртывание

## Предварительные требования

- VDS с Ubuntu 22.04 LTS (минимум 1 vCPU / 1 GB RAM, для 100+ пользователей — 2/2).
- Публичный IP.
- Домен с A-записью на этот IP (для Let's Encrypt и для Reality-SNI достаточно одного домена).
- Telegram-бот: токен от [@BotFather](https://t.me/BotFather).
- Ваш Telegram ID: узнать у [@userinfobot](https://t.me/userinfobot).

## Пошагово

### 1. Клонируем и настраиваем

```bash
cd /opt
git clone <this-repo> vpn-stack
cd vpn-stack
cp .env.example .env
```

В `.env` **обязательно** заполнить:

| Переменная | Пример |
|-----------|--------|
| `DOMAIN` | `vpn.example.com` |
| `EMAIL` | `admin@example.com` |
| `POSTGRES_PASSWORD` / `DATABASE_URL` / `BOT_DB_URL` | один и тот же пароль в trёх местах |
| `MARZBAN_ADMIN_PASSWORD` | |
| `MARZBAN_SUDO_PASSWORD` | |
| `BOT_TOKEN` | `123:ABC…` от BotFather |
| `BOT_ADMIN_IDS` | `123456789` |

### 2. Готовим сервер

```bash
bash scripts/01_prepare_server.sh
# Переподключитесь по SSH на порт 2222!
bash scripts/02_install_docker.sh
```

### 3. SSL

```bash
bash scripts/03_configure_ssl.sh
```

Если DNS ещё не прогрелся — подождите 5–15 минут.

### 4. Marzban + Xray

```bash
bash scripts/04_install_marzban.sh
```

Открываем `https://<DOMAIN>/dashboard`, логинимся под `MARZBAN_ADMIN_*`.

**Создаём inbounds** (см. `marzban/README.md`):
- VLESS + Reality (порт 443)
- Trojan + WS + TLS (порт 2053)

Генерация ключей Reality внутри контейнера:
```bash
docker compose exec marzban xray x25519
```

Публичный ключ подставьте в inbound → Reality settings. После этого перезапустите core:
```bash
docker compose exec marzban marzban-cli core restart
```

### 5. MTProto

```bash
bash scripts/05_install_mtproto.sh
```

### 6. Fail2ban

```bash
bash scripts/06_configure_fail2ban.sh
```

### 7. Bot

```bash
bash scripts/07_install_bot.sh
docker compose logs -f bot
```

Пишем `/start` своему боту в Telegram — должно работать.

## Проверка

- `https://<DOMAIN>/dashboard` — открывается.
- `docker compose ps` — все сервисы `Up (healthy)`.
- Бот отвечает на `/start`.
- Из панели создаётся тестовый пользователь — подключается VLESS-клиентом.
- MTProto-ссылка из `.env` работает в Telegram → Settings → Data → Proxy.

## Обновление

```bash
cd /opt/vpn-stack
git pull
docker compose pull
docker compose build bot
docker compose up -d
```

## Бэкап

```bash
# Dump БД
docker compose exec -T postgres pg_dumpall -U marzban > backup-$(date +%F).sql

# Конфиги Xray (хранятся в volume marzban_data) и .env
tar czf vpn-stack-$(date +%F).tar.gz .env xray/ marzban/ /var/lib/docker/volumes/vpn-stack_marzban_data
```
