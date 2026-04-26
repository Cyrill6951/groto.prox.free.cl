"""Конфигурация бота из переменных окружения."""
from __future__ import annotations

from functools import cached_property
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # В pydantic-settings v2 для типов List/Dict включается JSON-декодер ПЕРЕД валидатором,
    # поэтому принимаем BOT_ADMIN_IDS как строку "1,2,3" и парсим сами в admin_ids.
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Telegram
    BOT_TOKEN: str
    BOT_ADMIN_IDS: str = ""   # CSV вида "123,456"
    BOT_BRAND_NAME: str = "VPN"

    # Database
    BOT_DB_URL: str

    # Marzban
    MARZBAN_API_URL: str = "http://host.docker.internal:8000"
    MARZBAN_SUDO_USERNAME: str
    MARZBAN_SUDO_PASSWORD: str

    # Server info
    DOMAIN: str
    MTPROTO_PORT: int = 8443
    MTPROTO_SECRET: str = ""

    # Defaults
    DEFAULT_VPN_DAYS: int = 30
    DEFAULT_VPN_TRAFFIC_GB: int = 50
    UNLIMITED_DAYS: int = 30

    TZ: str = "Europe/Moscow"

    @cached_property
    def admin_ids(self) -> List[int]:
        if not self.BOT_ADMIN_IDS:
            return []
        return [int(x.strip()) for x in self.BOT_ADMIN_IDS.split(",") if x.strip()]


settings = Settings()
