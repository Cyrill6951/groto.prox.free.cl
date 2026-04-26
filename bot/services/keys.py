"""Бизнес-логика: связывание Telegram-пользователя с Marzban и БД бота."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from db import AsyncSessionLocal, Key, User
from services.marzban import marzban, MarzbanError

log = logging.getLogger(__name__)


def _marzban_username(telegram_id: int) -> str:
    return f"tg_{telegram_id}"


async def get_or_create_user(
    telegram_id: int, username: Optional[str], first_name: Optional[str]
) -> User:
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = res.scalar_one_or_none()
        if user:
            # Обновим username/first_name, если изменились
            changed = False
            if username != user.username:
                user.username = username
                changed = True
            if first_name != user.first_name:
                user.first_name = first_name
                changed = True
            if changed:
                await session.commit()
            return user

        role = "admin" if telegram_id in settings.admin_ids else "user"
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            role=role,
            status="active",
            marzban_username=_marzban_username(telegram_id),
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return user


async def get_active_vpn_key(user: User) -> Optional[Key]:
    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Key)
            .where(Key.user_id == user.id, Key.key_type.in_(("vpn", "unlimited")), Key.active.is_(True))
            .order_by(Key.created_at.desc())
        )
        return res.scalar_one_or_none()


async def get_telegram_key(user: User) -> Optional[Key]:
    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Key)
            .where(Key.user_id == user.id, Key.key_type == "telegram", Key.active.is_(True))
            .order_by(Key.created_at.desc())
        )
        return res.scalar_one_or_none()


def build_mtproto_link() -> str:
    """Формирует ссылку t.me/proxy на основе конфига MTProto."""
    if not settings.MTPROTO_SECRET:
        return ""
    return (
        f"https://t.me/proxy?server={settings.DOMAIN}"
        f"&port={settings.MTPROTO_PORT}&secret=dd{settings.MTPROTO_SECRET}"
    )


async def issue_telegram_key(user: User) -> Key:
    """Выдаёт ссылку на MTProto (общий прокси — не уникальный для пользователя)."""
    link = build_mtproto_link()
    if not link:
        raise RuntimeError("MTProto не сконфигурирован: MTPROTO_SECRET пуст")

    existing = await get_telegram_key(user)
    if existing:
        return existing

    async with AsyncSessionLocal() as session:
        key = Key(
            user_id=user.id,
            key_type="telegram",
            key_data=link,
            is_unlimited=True,
            traffic_limit=0,
            expires_at=None,
            active=True,
        )
        session.add(key)
        await session.commit()
        await session.refresh(key)
        return key


async def issue_vpn_key(user: User, *, unlimited: bool = False) -> Key:
    """
    Создаёт (или переиспользует) пользователя в Marzban и сохраняет ключ в БД бота.
    """
    mz_username = user.marzban_username or _marzban_username(user.telegram_id)

    days = settings.UNLIMITED_DAYS if unlimited else settings.DEFAULT_VPN_DAYS
    traffic_gb = 0 if unlimited else settings.DEFAULT_VPN_TRAFFIC_GB

    # Проверяем, есть ли пользователь в Marzban
    mz_user = await marzban.get_user(mz_username)
    if mz_user is None:
        mz_user = await marzban.create_user(
            mz_username,
            days=days,
            traffic_gb=traffic_gb,
            note=f"telegram_id={user.telegram_id}",
        )
        log.info("Created Marzban user %s", mz_username)
    else:
        # Уже был — продлеваем и, при необходимости, убираем лимит
        patch: dict = {"status": "active"}
        if unlimited:
            patch["data_limit"] = 0
        mz_user = await marzban.update_user(mz_username, patch)
        mz_user = await marzban.extend_user(mz_username, days)

    sub_url = marzban.subscription_url(mz_user)
    expires_at = None
    if mz_user.get("expire"):
        expires_at = datetime.fromtimestamp(mz_user["expire"], tz=timezone.utc)

    async with AsyncSessionLocal() as session:
        # Деактивируем прежние VPN-ключи пользователя
        res = await session.execute(
            select(Key).where(
                Key.user_id == user.id,
                Key.key_type.in_(("vpn", "unlimited")),
                Key.active.is_(True),
            )
        )
        for old in res.scalars():
            old.active = False

        new_key = Key(
            user_id=user.id,
            key_type="unlimited" if unlimited else "vpn",
            key_data=sub_url,
            is_unlimited=unlimited,
            traffic_limit=0 if unlimited else traffic_gb * 1024 * 1024 * 1024,
            used_traffic=mz_user.get("used_traffic", 0),
            expires_at=expires_at,
            active=True,
        )
        session.add(new_key)
        await session.commit()
        await session.refresh(new_key)
        return new_key


async def extend_vpn_key(user: User, days: int) -> Optional[Key]:
    """Продлевает VPN-ключ на N дней."""
    mz_username = user.marzban_username or _marzban_username(user.telegram_id)
    mz_user = await marzban.get_user(mz_username)
    if not mz_user:
        return None

    mz_user = await marzban.extend_user(mz_username, days)

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Key)
            .where(Key.user_id == user.id, Key.active.is_(True), Key.key_type.in_(("vpn", "unlimited")))
            .order_by(Key.created_at.desc())
        )
        key = res.scalar_one_or_none()
        if key and mz_user.get("expire"):
            key.expires_at = datetime.fromtimestamp(mz_user["expire"], tz=timezone.utc)
            await session.commit()
            await session.refresh(key)
        return key


async def user_status_summary(user: User) -> dict:
    """Собирает сводку по пользователю для /status."""
    info = {
        "telegram_id": user.telegram_id,
        "role": user.role,
        "status": user.status,
        "keys": [],
        "marzban": None,
    }

    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(Key).where(Key.user_id == user.id, Key.active.is_(True))
        )
        for k in res.scalars():
            info["keys"].append(
                {
                    "type": k.key_type,
                    "expires_at": k.expires_at.isoformat() if k.expires_at else None,
                    "traffic_limit": k.traffic_limit,
                    "used_traffic": k.used_traffic,
                }
            )

    mz_username = user.marzban_username or _marzban_username(user.telegram_id)
    try:
        mz_user = await marzban.get_user(mz_username)
        if mz_user:
            info["marzban"] = {
                "status": mz_user.get("status"),
                "used_traffic": mz_user.get("used_traffic", 0),
                "data_limit": mz_user.get("data_limit", 0),
                "expire": mz_user.get("expire"),
                "subscription_url": marzban.subscription_url(mz_user),
            }
    except MarzbanError as e:
        log.warning("Could not fetch Marzban status for %s: %s", mz_username, e)

    return info
