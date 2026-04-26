# Troubleshooting

## Бот не запускается: `connection to host.docker.internal refused`

Бот в bridge-сети обращается к Marzban, который в host-режиме. На Linux `host.docker.internal`
работает только с `extra_hosts: host-gateway` (это уже есть в compose). Проверьте:

```bash
docker compose exec bot getent hosts host.docker.internal
```

Должен вернуть IP. Если не работает — замените в `.env`:
```
MARZBAN_API_URL=http://172.17.0.1:8000
```

## `401 Unauthorized` от Marzban API

Проверьте, что `MARZBAN_SUDO_USERNAME` / `MARZBAN_SUDO_PASSWORD` в `.env` совпадают
с тем, что реально создано:

```bash
docker compose exec marzban marzban-cli admin list
```

Пересоздать sudo-админа:
```bash
docker compose exec marzban marzban-cli admin create \
  --username $MARZBAN_SUDO_USERNAME \
  --password $MARZBAN_SUDO_PASSWORD --sudo
```

## Клиент не видит inbound'ов (пустая подписка)

В панели Marzban у пользователя должны быть отмечены нужные inbounds. Бот при создании
передаёт `proxies: {vless:{}, trojan:{}}` — Marzban раздаст все **активные** inbounds.
Если в панели нет ни одного активного inbound — подписка будет пустой.

## Let's Encrypt: `Too many failed authorizations`

Достигнут лимит Let's Encrypt для домена. Подождите час или используйте staging:

```bash
certbot certonly --standalone --staging -d $DOMAIN --email $EMAIL --agree-tos -n
```

## MTProto не работает

1. Проверьте, что порт открыт:
   ```bash
   ss -tulpn | grep $MTPROTO_PORT
   ufw status | grep $MTPROTO_PORT
   ```
2. В ссылке должен быть префикс `dd` перед секретом.
3. Секрет — **32 hex-символа**. Если короче/длиннее, Telegram молча отклонит.

## Пользователь не открывает сайт банка через VPN

Это by design — весь `geosite:category-ru` + домены банков ходят **мимо VPN**
(иначе сработает анти-фрод и IP-геолокация). Если нужно принудительно через VPN —
уберите соответствующие правила из `xray/xray_config.json` и перезапустите ядро:
```bash
docker compose exec marzban marzban-cli core restart
```

## `sqlalchemy.exc.OperationalError: could not translate host name "postgres"`

Бот поднялся раньше Postgres. Перезапустите:
```bash
docker compose restart bot
```
(в compose уже стоит `depends_on: service_healthy`, но после первой инициализации
иногда бывает гонка из-за времени, уходящего на `init-bot-db.sql`).

## Fail2ban: `No such file or directory: /var/log/marzban/api.log`

Marzban по умолчанию логирует в stdout контейнера. Для работы `fail2ban` нужно:

1. Либо монтировать том с логами и включить файловое логирование в настройках Marzban.
2. Либо отключить джейл `marzban-api` в `/etc/fail2ban/jail.local` (закомментировать секцию)
   и полагаться на rate-limit на уровне самой панели.

Простейший вариант — второй, пока не настроите централизованный сбор логов.
