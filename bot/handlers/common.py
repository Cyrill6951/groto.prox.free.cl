"""Общие хендлеры: /start, главное меню, help."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from config import settings
from services.keys import get_or_create_user
from keyboards import main_menu
from utils.texts import HELP_TEXT, SUPPORT_TEXT, greeting

log = logging.getLogger(__name__)
router = Router(name="common")


@router.message(CommandStart())
async def on_start(message: Message) -> None:
    assert message.from_user is not None
    user = await get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
    )
    is_admin = message.from_user.id in settings.admin_ids or user.role == "admin"
    await message.answer(
        greeting(message.from_user.first_name or "друг"),
        reply_markup=main_menu(is_admin=is_admin),
    )


@router.message(Command("help"))
async def on_help_cmd(message: Message) -> None:
    await message.answer(HELP_TEXT, disable_web_page_preview=True)


@router.callback_query(F.data == "menu:back")
async def on_back(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    is_admin = cb.from_user.id in settings.admin_ids
    try:
        await cb.message.edit_text(
            greeting(cb.from_user.first_name or "друг"),
            reply_markup=main_menu(is_admin=is_admin),
        )
    except Exception:
        await cb.message.answer(
            greeting(cb.from_user.first_name or "друг"),
            reply_markup=main_menu(is_admin=is_admin),
        )
    await cb.answer()


@router.callback_query(F.data == "menu:help")
async def on_help(cb: CallbackQuery) -> None:
    assert cb.message is not None
    await cb.message.edit_text(HELP_TEXT, disable_web_page_preview=True)
    await cb.answer()


@router.callback_query(F.data == "menu:support")
async def on_support(cb: CallbackQuery) -> None:
    assert cb.message is not None
    await cb.message.edit_text(SUPPORT_TEXT)
    await cb.answer()


# Fallback — любое нераспознанное сообщение
@router.message()
async def on_any_text(message: Message) -> None:
    assert message.from_user is not None
    is_admin = message.from_user.id in settings.admin_ids
    await message.answer(
        "Используйте меню 👇",
        reply_markup=main_menu(is_admin=is_admin),
    )
