"""Админские хендлеры.

Упрощённый набор: список последних пользователей, поиск по TG ID, статистика.
Для расширения бизнес-логики (ручная выдача/удаление) здесь оставлены заглушки.
"""
from __future__ import annotations

import html
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select

from config import settings
from db import AsyncSessionLocal, Key, User
from services.keys import user_status_summary
from keyboards import admin_menu, admin_users_menu, main_menu

log = logging.getLogger(__name__)
router = Router(name="admin")


def _is_admin(telegram_id: int) -> bool:
    return telegram_id in settings.admin_ids


class AdminFind(StatesGroup):
    waiting_tg_id = State()


@router.message(Command("admin"))
async def on_admin_cmd(message: Message) -> None:
    assert message.from_user is not None
    if not _is_admin(message.from_user.id):
        await message.answer("⛔ Только для администратора.")
        return
    await message.answer("👨‍💼 Админ-меню", reply_markup=admin_menu())


@router.callback_query(F.data == "admin:root")
async def on_admin_root(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔", show_alert=True)
        return
    await cb.message.edit_text("👨‍💼 Админ-меню", reply_markup=admin_menu())
    await cb.answer()


@router.callback_query(F.data == "admin:users")
async def on_admin_users(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔", show_alert=True)
        return
    await cb.message.edit_text("👥 Пользователи", reply_markup=admin_users_menu())
    await cb.answer()


@router.callback_query(F.data == "admin:users_list")
async def on_admin_users_list(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).order_by(User.created_at.desc()).limit(10))
        users = list(res.scalars())

    if not users:
        text = "Пользователей пока нет."
    else:
        lines = ["<b>Последние 10 пользователей:</b>\n"]
        for u in users:
            uname = f"@{u.username}" if u.username else "—"
            lines.append(
                f"• <code>{u.telegram_id}</code> — {html.escape(uname)} "
                f"({u.role}, {u.status})"
            )
        text = "\n".join(lines)

    await cb.message.edit_text(text, reply_markup=admin_users_menu())
    await cb.answer()


@router.callback_query(F.data == "admin:users_find")
async def on_admin_users_find(cb: CallbackQuery, state: FSMContext) -> None:
    assert cb.from_user is not None and cb.message is not None
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔", show_alert=True)
        return
    await state.set_state(AdminFind.waiting_tg_id)
    await cb.message.edit_text("Отправьте Telegram ID пользователя:")
    await cb.answer()


@router.message(AdminFind.waiting_tg_id)
async def on_admin_users_find_input(message: Message, state: FSMContext) -> None:
    assert message.from_user is not None and message.text is not None
    if not _is_admin(message.from_user.id):
        await state.clear()
        return

    try:
        tg_id = int(message.text.strip())
    except ValueError:
        await message.answer("Неверный ID. Нужно целое число. Повторите или /cancel.")
        return

    await state.clear()
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.telegram_id == tg_id))
        user = res.scalar_one_or_none()

    if not user:
        await message.answer("Пользователь не найден.", reply_markup=admin_menu())
        return

    info = await user_status_summary(user)
    # Переиспользуем рендерер из status.py — но он приватный, поэтому соберём кратко здесь
    uname = f"@{user.username}" if user.username else "—"
    lines = [
        f"<b>Пользователь</b>\n",
        f"TG ID: <code>{user.telegram_id}</code>",
        f"Username: {html.escape(uname)}",
        f"Создан: {user.created_at:%Y-%m-%d %H:%M}",
        f"Роль: {user.role}, статус: {user.status}",
        f"Marzban username: <code>{user.marzban_username}</code>",
    ]
    if info.get("marzban"):
        mz = info["marzban"]
        lines.append(f"\n<b>Marzban:</b>")
        lines.append(f"• status: {mz.get('status')}")
        lines.append(f"• used: {mz.get('used_traffic', 0)} B")
        lines.append(f"• limit: {mz.get('data_limit', 0)} B")
        lines.append(f"• expire: {mz.get('expire')}")

    await message.answer("\n".join(lines), reply_markup=admin_menu())


@router.callback_query(F.data == "admin:keys")
async def on_admin_keys(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        total = (await session.execute(select(func.count()).select_from(Key))).scalar() or 0
        active = (
            await session.execute(
                select(func.count()).select_from(Key).where(Key.active.is_(True))
            )
        ).scalar() or 0
        by_type = {
            row[0]: row[1]
            for row in (
                await session.execute(
                    select(Key.key_type, func.count())
                    .where(Key.active.is_(True))
                    .group_by(Key.key_type)
                )
            ).all()
        }

    text = (
        "🔑 <b>Ключи</b>\n\n"
        f"Всего: {total}\n"
        f"Активных: {active}\n"
        f"По типам: {by_type or '—'}\n\n"
        "<i>Редактирование/удаление делайте в панели Marzban.</i>"
    )
    await cb.message.edit_text(text, reply_markup=admin_menu())
    await cb.answer()


@router.callback_query(F.data == "admin:stats")
async def on_admin_stats(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    if not _is_admin(cb.from_user.id):
        await cb.answer("⛔", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        total_users = (await session.execute(select(func.count()).select_from(User))).scalar() or 0
        active_users = (
            await session.execute(
                select(func.count()).select_from(User).where(User.status == "active")
            )
        ).scalar() or 0

    text = (
        "📈 <b>Статистика</b>\n\n"
        f"Пользователей: <b>{total_users}</b>\n"
        f"Активных: <b>{active_users}</b>\n"
        f"Админов: <b>{len(settings.admin_ids)}</b>"
    )
    await cb.message.edit_text(text, reply_markup=admin_menu())
    await cb.answer()


@router.message(Command("cancel"))
async def on_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    assert message.from_user is not None
    is_admin = _is_admin(message.from_user.id)
    await message.answer("Отменено.", reply_markup=main_menu(is_admin=is_admin))
