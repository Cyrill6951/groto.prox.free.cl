# VPN Proxy Stack

Стек на базе **Marzban** (панель + Xray core) с отдельным **MTProto-прокси** для Telegram и пользовательским **Telegram-ботом** на aiogram 3 для выдачи ключей.

## Состав

| Компонент | Назначение | Порт (по умолчанию) |
|-----------|------------|---------------------|
| Marzban panel | Веб-панель управления, REST API, встроенный админ-бот | 8000 (за Caddy/Nginx → 443) |
| Xray core | Прокси-ядро: VLESS / VMess / Trojan / Shadowsocks | 443 (Reality / TLS) |
| MTProto proxy | Нативный Telegram-прокси (@MTProxybot) | 8443 (TCP) |
| Telegram Bot (users) | Бот для пользователей — выдача/продление ключей | — |
| PostgreSQL | БД Marzban + бота | 5432 (только loopback/docker) |
| Fail2ban | Защита SSH и API | — |

## Быстрый старт

На свежем **Ubuntu 22.04 LTS** с root-доступом:

```bash
git clone <этот репозиторий> /opt/vpn-stack
cd /opt/vpn-stack

# 1. Правим переменные окружения
cp .env.example .env
nano .env   # заполнить DOMAIN, EMAIL, TELEGRAM_*, пароли

# 2. Запустить автоматическую установку
sudo bash install_all.sh
```

`install_all.sh` пройдёт все 7 шагов с проверками. Скрипт **идемпотентный** —
можно перезапускать сколько угодно раз, он продолжит с места остановки.

### Флаги install_all.sh

| Флаг | Что делает |
|------|------------|
| (без флагов) | Интерактивно, с подтверждениями |
| `--yes` / `-y` | Без подтверждений (для повторных запусков) |
| `--from N` | Начать с шага N (игнорируя state) |
| `--only N` | Выполнить только шаг N |
| `--reset` | Сбросить state и начать с нуля |

### Важно: после шага 1 нужно переподключиться

Шаг 1 меняет SSH-порт на **2222** (настраивается в `.env`). После первого запуска
`install_all.sh` остановится и покажет инструкцию — переподключитесь по новому порту
и запустите скрипт снова с `--yes` для продолжения без вопросов:

```bash
# На локальной машине:
ssh -p 2222 <user>@<server>

# Снова на сервере:
cd /opt/vpn-stack && sudo bash install_all.sh --yes
```

### Пошаговая установка (вручную)

Если хотите контролировать каждый шаг — см. `docs/DEPLOYMENT.md`. Скрипты в `scripts/`
можно запускать по отдельности.

## Структура репозитория

```
.
├── README.md                  — этот файл
├── .env.example               — шаблон переменных окружения
├── install_all.sh             — единый bootstrap (прогоняет все шаги)
├── docker-compose.yml         — единый compose со всеми сервисами
├── scripts/                   — пошаговые установочные скрипты
│   ├── 01_prepare_server.sh
│   ├── 02_install_docker.sh
│   ├── 03_configure_ssl.sh
│   ├── 04_install_marzban.sh
│   ├── 05_install_mtproto.sh
│   ├── 06_configure_fail2ban.sh
│   └── 07_install_bot.sh
├── marzban/                   — конфиги Marzban
│   └── .env.marzban.example
├── xray/                      — конфиг Xray (routing + inbounds шаблон)
│   └── xray_config.json
├── mtproto/                   — настройки mtproto-proxy
│   └── README.md
├── fail2ban/                  — jail и фильтры
│   ├── jail.local
│   └── filter.d/marzban-api.conf
├── bot/                       — код Telegram-бота пользователей
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── handlers/
│   ├── services/
│   ├── keyboards/
│   └── utils/
└── docs/
    ├── ARCHITECTURE.md
    ├── DEPLOYMENT.md
    └── TROUBLESHOOTING.md
```

## Важные отличия от исходного ТЗ

Несколько пунктов исходного SPEC.md пришлось поправить, иначе система не заработает:

1. **Репозиторий Marzban** — используется официальный `Gozargah/Marzban`, а не несуществующий `marzanan/marzban`.
2. **Xray уже входит в Marzban** — ставить отдельно не нужно; ядро и панель — один стек.
3. **PostgreSQL не открывается наружу** — UFW не пропускает 5432, БД слушает только внутри docker-сети.
4. **MTProto вынесен в отдельный контейнер** (`mtproto-proxy`), т.к. в актуальном Xray его нет.
5. **Routing rules по протоколу `telegram`** заменены на IP-диапазоны Telegram (geoip) и правильный синтаксис `domain:` / `geosite:`.
6. **SSH порт** — 2222 по умолчанию, настраивается через `.env`.

См. `docs/ARCHITECTURE.md` — там подробно.

## Лицензия

MIT (для кода бота и скриптов). Marzban, Xray, mtproto-proxy — под своими лицензиями.
