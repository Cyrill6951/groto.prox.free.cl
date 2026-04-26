"""Модели БД бота (SQLAlchemy async).

Таблицы соответствуют ТЗ:
  users    — пользователи бота
  keys     — выданные ключи (ссылка на Marzban-пользователя)
  payments — (заготовка) платежи
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from config import settings


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(255))
    first_name: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(String(32), default="active")  # active|blocked|expired
    role: Mapped[str] = mapped_column(String(32), default="user")       # user|admin
    # Привязка к записи Marzban-пользователя (username в Marzban)
    marzban_username: Mapped[Optional[str]] = mapped_column(String(128), unique=True)

    keys: Mapped[list["Key"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Key(Base):
    __tablename__ = "keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    key_type: Mapped[str] = mapped_column(String(32), nullable=False)  # telegram|vpn|unlimited
    # Для VPN — subscription_url; для Telegram — tg://proxy... ссылка
    key_data: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    is_unlimited: Mapped[bool] = mapped_column(Boolean, default=False)
    traffic_limit: Mapped[int] = mapped_column(BigInteger, default=0)  # bytes, 0 = бесконечно
    used_traffic: Mapped[int] = mapped_column(BigInteger, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    user: Mapped[User] = relationship(back_populates="keys")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="RUB")
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|paid|failed|refunded
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    provider: Mapped[Optional[str]] = mapped_column(String(64))


# --- Engine & session factory ---
engine = create_async_engine(settings.BOT_DB_URL, echo=False, future=True)
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine, expire_on_commit=False
)


async def init_db() -> None:
    """Создаёт таблицы, если их ещё нет (простая миграция без alembic)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
