# MTProto proxy

Используется официальный образ от Telegram: **`telegrammessenger/proxy`**.
Поскольку в актуальном Xray/Marzban поддержка MTProto отсутствует, прокси
запускается отдельным контейнером (см. `docker-compose.yml`, сервис `mtproto`).

## Настройка

- `MTPROTO_SECRET` — 32-символьный hex-секрет. Генерируется автоматически скриптом
  `scripts/05_install_mtproto.sh` и записывается в `.env`.
- `MTPROTO_PORT` — внешний порт (по умолчанию **8443**). Убедитесь, что он открыт в UFW.
- `MTPROTO_TAG` — (опционально) промо-тег от [@MTProxybot](https://t.me/MTProxybot).

## Ссылка для клиента

```
https://t.me/proxy?server=<SERVER_IP>&port=<MTPROTO_PORT>&secret=dd<MTPROTO_SECRET>
```

Префикс `dd` перед секретом включает обфускацию (рекомендуется).

## Проверка

```bash
docker compose logs -f mtproto
# В логах должны быть строки вроде: [INFO] client connected
```

## Важно

MTProto — **узкоспециализированный** прокси только для Telegram.
Если нужен универсальный прокси/VPN — используйте VLESS/Trojan из Marzban.
