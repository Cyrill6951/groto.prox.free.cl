"""Выдача ключей: Telegram / VPN / Unlimited."""
from __future__ import annotations

import html
import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery

from services.keys import (
    extend_vpn_key,
    get_or_create_user,
    issue_telegram_key,
    issue_vpn_key,
)
from services.marzban import MarzbanError
from keyboards import extend_menu, key_type_menu, main_menu
from utils.format import fmt_dt
from utils.texts import NO_KEY_TEXT
from config import settings

log = logging.getLogger(__name__)
router = Router(name="keys")


@router.callback_query(F.data == "menu:get_key")
async def on_get_key(cb: CallbackQuery) -> None:
    assert cb.message is not None
    await cb.message.edit_text(
        "Выберите тип ключа:",
        reply_markup=key_type_menu(),
    )
    await cb.answer()


@router.callback_query(F.data == "key:telegram")
async def on_key_telegram(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None
    await cb.answer("Готовлю ссылку…")

    user = await get_or_create_user(
        cb.from_user.id, cb.from_user.username, cb.from_user.first_name
    )
    try:
        key = await issue_telegram_key(user)
    except Exception as e:
        log.exception("issue_telegram_key failed")
        await cb.message.edit_text(
            f"⚠️ Не удалось выдать Telegram-ключ: <code>{html.escape(str(e))}</code>",
            reply_markup=main_menu(cb.from_user.id in settings.admin_ids),
        )
        return

    link = key.key_data
    text = (
        "📱 <b>Telegram Proxy (MTProto)</b>\n\n"
        "Нажмите на ссылку ниже — Telegram сам предложит добавить прокси:\n\n"
        f"<a href=\"{link}\">Подключить прокси в Telegram</a>\n\n"
        "<i>Этот прокси работает только для Telegram.</i>"
    )
    await cb.message.edit_text(text, disable_web_page_preview=True, reply_markup=main_menu())


@router.callback_query(F.data == "key:vpn")
async def on_key_vpn(cb: CallbackQuery) -> None:
    await _issue_and_reply(cb, unlimited=False)


@router.callback_query(F.data == "key:unlimited")
async def on_key_unlimited(cb: CallbackQuery) -> None:
    assert cb.from_user is not None
    # На усмотрение админа: здесь можно добавить проверку права (подписка/оплата)
    is_admin = cb.from_user.id in settings.admin_ids
    if not is_admin:
        await cb.answer(
            "Безлимитный ключ выдаётся администратором вручную. Обратитесь в поддержку.",
            show_alert=True,
        )
        return
    await _issue_and_reply(cb, unlimited=True)


async def _issue_and_reply(cb: CallbackQuery, *, unlimited: bool) -> None:
    assert cb.from_user is not None and cb.message is not None
    await cb.answer("Создаю ключ…")

    user = await get_or_create_user(
        cb.from_user.id, cb.from_user.username, cb.from_user.first_name
    )
    try:
        key = await issue_vpn_key(user, unlimited=unlimited)
    except MarzbanError as e:
        log.exception("Marzban error")
        await cb.message.edit_text(
            "⚠️ Не удалось создать ключ в панели.\n"
            f"<code>{html.escape(str(e))}</code>\n\n"
            "Сообщите администратору.",
            reply_markup=main_menu(cb.from_user.id in settings.admin_ids),
        )
        return
    except Exception as e:
        log.exception("issue_vpn_key failed")
        await cb.message.edit_text(
            f"⚠️ Внутренняя ошибка: <code>{html.escape(str(e))}</code>",
            reply_markup=main_menu(cb.from_user.id in settings.admin_ids),
        )
        return

    sub = key.key_data
    title = "♾️ <b>Безлимитный ключ</b>" if unlimited else "🌐 <b>VPN ключ</b>"
    expire_line = f"Действует до: <b>{fmt_dt(key.expires_at)}</b>\n"
    traffic_line = (
        "Трафик: <b>безлимит</b>\n" if unlimited else
        f"Лимит трафика: <b>{settings.DEFAULT_VPN_TRAFFIC_GB} ГБ</b>\n"
    )

    text = (
        f"{title}\n\n"
        f"{expire_line}"
        f"{traffic_line}\n"
        "Подписка для клиента (скопируйте и вставьте в Hiddify / v2RayTun / v2rayN):\n\n"
        f"<code>{html.escape(sub)}</code>\n\n"
        "Инструкция: <i>Меню → 📖 Инструкция</i>."
    )
    await cb.message.edit_text(text, disable_web_page_preview=True, reply_markup=main_menu())


@router.callback_query(F.data == "menu:extend")
async def on_extend_menu(cb: CallbackQuery) -> None:
    assert cb.message is not None
    await cb.message.edit_text(
        "На сколько продлить ключ?",
        reply_markup=extend_menu(),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("extend:"))
async def on_extend(cb: CallbackQuery) -> None:
    assert cb.from_user is not None and cb.message is not None and cb.data is not None
    try:
        days = int(cb.data.split(":")[1])
    except (ValueError, IndexError):
        await cb.answer("Некорректный параметр", show_alert=True)
        return

    await cb.answer(f"Продлеваю на {days} дн…")
    user = await get_or_create_user(
        cb.from_user.id, cb.from_user.username, cb.from_user.first_name
    )
    try:
        key = await extend_vpn_key(user, days)
    except MarzbanError as e:
        await cb.message.edit_text(
            f"⚠️ Не удалось продлить: <code>{html.escape(str(e))}</code>",
            reply_markup=main_menu(),
        )
        return

    if not key:
        await cb.message.edit_text(NO_KEY_TEXT, reply_markup=main_menu())
        return

    await cb.message.edit_text(
        f"✅ Ключ продлён на <b>{days}</b> дн.\n"
        f"Новая дата окончания: <b>{fmt_dt(key.expires_at)}</b>",
        reply_markup=main_menu(),
    )
