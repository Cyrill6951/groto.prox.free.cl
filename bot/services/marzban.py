"""Минимальный async-клиент Marzban API.

Документация API: https://github.com/Gozargah/Marzban/blob/master/docs/api_usage.md
Схема OpenAPI: /docs на самом инстансе Marzban.

Реализуем только нужные endpoints:
  - POST /api/admin/token                 — получить JWT
  - POST /api/user                        — создать пользователя
  - GET  /api/user/{username}             — инфо о пользователе
  - PUT  /api/user/{username}             — обновить (продление)
  - DELETE /api/user/{username}           — удалить
  - GET  /api/user/{username}/subscription-info (или subscription url)

В Marzban subscription URL имеет вид:
  https://<DOMAIN>/sub/<token>/
(а также /<token>/ws, /<token>/v2ray и т.д.)
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import aiohttp

from config import settings

log = logging.getLogger(__name__)


class MarzbanError(Exception):
    """Любая ошибка при обращении к Marzban API."""


class MarzbanClient:
    """Клиент Marzban API с автоматическим обновлением токена."""

    def __init__(self) -> None:
        self._base_url = settings.MARZBAN_API_URL.rstrip("/")
        self._username = settings.MARZBAN_SUDO_USERNAME
        self._password = settings.MARZBAN_SUDO_PASSWORD
        self._token: Optional[str] = None
        self._token_exp: float = 0.0
        self._lock = asyncio.Lock()
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20),
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _ensure_token(self) -> str:
        """Получает токен, если истёк или отсутствует."""
        async with self._lock:
            if self._token and time.time() < self._token_exp - 30:
                return self._token

            session = await self._get_session()
            url = f"{self._base_url}/api/admin/token"
            data = {"username": self._username, "password": self._password}
            async with session.post(url, data=data) as resp:
                if resp.status != 200:
                    text = await resp.text()
                    raise MarzbanError(f"Auth failed {resp.status}: {text}")
                payload = await resp.json()
                self._token = payload["access_token"]
                # Marzban обычно не возвращает expires_in — считаем на час
                self._token_exp = time.time() + 60 * 60
                log.info("Obtained Marzban token")
                return self._token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Any = None,
    ) -> Any:
        token = await self._ensure_token()
        session = await self._get_session()
        url = f"{self._base_url}{path}"
        headers = {"Authorization": f"Bearer {token}"}

        async with session.request(method, url, json=json, params=params, headers=headers) as resp:
            text = await resp.text()
            if resp.status == 401:
                # Токен протух — сбросим и повторим один раз
                self._token = None
                token = await self._ensure_token()
                headers["Authorization"] = f"Bearer {token}"
                async with session.request(method, url, json=json, params=params, headers=headers) as resp2:
                    text = await resp2.text()
                    if resp2.status >= 400:
                        raise MarzbanError(f"{method} {path} -> {resp2.status}: {text}")
                    return await resp2.json() if text else {}
            if resp.status >= 400:
                raise MarzbanError(f"{method} {path} -> {resp.status}: {text}")
            return await resp.json() if text else {}

    # ----- Public methods -----

    async def get_user(self, username: str) -> Optional[dict]:
        try:
            return await self._request("GET", f"/api/user/{username}")
        except MarzbanError as e:
            if "404" in str(e):
                return None
            raise

    async def create_user(
        self,
        username: str,
        *,
        days: int = 30,
        traffic_gb: int = 0,
        inbounds: Optional[dict[str, list[str]]] = None,
        note: str = "",
    ) -> dict:
        """
        Создаёт пользователя в Marzban.

        :param username: уникальное имя (например, `tg_<telegram_id>`)
        :param days: срок жизни ключа (0 = без срока, максимум задать датой далеко в будущем)
        :param traffic_gb: лимит трафика (0 = без лимита)
        :param inbounds: словарь {protocol: [tag, ...]}. Если None — Marzban использует все активные.
        :param note: произвольная заметка
        """
        expire_ts: Optional[int] = None
        if days and days > 0:
            expire_ts = int((datetime.now(timezone.utc) + timedelta(days=days)).timestamp())

        body: dict[str, Any] = {
            "username": username,
            "status": "active",
            "note": note,
            "data_limit": traffic_gb * 1024 * 1024 * 1024 if traffic_gb else 0,
            "data_limit_reset_strategy": "no_reset",
            "expire": expire_ts,
            # Пустые proxies/inbounds = Marzban возьмёт defaults по активным inbound'ам
            "proxies": {"vless": {}, "trojan": {}},
            "inbounds": inbounds or {},
        }
        return await self._request("POST", "/api/user", json=body)

    async def update_user(self, username: str, patch: dict) -> dict:
        return await self._request("PUT", f"/api/user/{username}", json=patch)

    async def extend_user(self, username: str, days: int) -> dict:
        """Продлевает срок действия ключа на N дней от текущего expire (или от now)."""
        user = await self.get_user(username)
        if not user:
            raise MarzbanError(f"User {username} not found")

        now = int(datetime.now(timezone.utc).timestamp())
        current_expire: Optional[int] = user.get("expire")
        base = current_expire if current_expire and current_expire > now else now
        new_expire = base + days * 86400

        return await self.update_user(username, {"expire": new_expire, "status": "active"})

    async def delete_user(self, username: str) -> None:
        await self._request("DELETE", f"/api/user/{username}")

    async def reset_user_data(self, username: str) -> dict:
        return await self._request("POST", f"/api/user/{username}/reset")

    def subscription_url(self, user: dict) -> str:
        """Marzban возвращает subscription_url в объекте user."""
        sub = user.get("subscription_url", "")
        if sub.startswith("http"):
            return sub
        # Если вернулась относительная ссылка — достраиваем
        return f"https://{settings.DOMAIN}{sub}" if sub else ""


# Singleton
marzban = MarzbanClient()
