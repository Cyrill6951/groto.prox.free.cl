"""Показ статуса пользователя."""
from __future__ import annotations

import html
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from services.keys import get_or_create_user, user_status_summary
from keyboards import back_button
from utils.format import fmt_bytes, fmt_ts

log = logging.getLogger(__name__)
router = Router(name="status")


def _render_status(info: dict) -> str:
    lines = [
        "<b>📊 Ваш статус</b>\n",
        f"Telegram ID: <code>{info['telegram_id']}</code>",
        f"Роль: <b>{info['role']}</b>",
        f"Статус: <b>{info['status']}</b>\n",
    ]

    keys = info["keys"]
    if not keys:
        lines.append("У вас нет активных ключей.")
    else:
        lines.append("<b>Активные ключи:</b>")
        for k in keys:
            type_ru = {"telegram": "Telegram Proxy", "vpn": "VPN", "unlimited": "Безлимит"}.get(
                k["type"], k["type"]
            )
            line = f"• <b>{type_ru}</b>"
            if k["expires_at"]:
                line += f" — до {html.escape(k['expires_at'])}"
            if k["traffic_limit"]:
                line += (
                    f"\n   Трафик: {fmt_bytes(k['used_traffic'])} / {fmt_bytes(k['traffic_limit'])}"
                )
            lines.append(line)

    mz = info.get("marzban")
    if mz:
        lines.append("\n<b>Данные из панели:</b>")
        lines.append(f"• Статус: <code>{mz.get('status')}</code>")
        if mz.get("data_limit"):
            lines.append(
                f"• Трафик: {fmt_bytes(mz.get('used_traffic', 0))} / {fmt_bytes(mz['data_limit'])}"
            )
        else:
            lines.append(f"• Трафик использовано: {fmt_bytes(mz.get('used_traffic', 0))}")
        lines.append(f"• Действует до: {fmt_ts(mz.get('expire'))}")

    return "\n".join(lines)


async def _send_status(target: Message | CallbackQuery) -> None:
    user_tg = target.from_user
    assert user_tg is not None
    user = await get_or_create_user(user_tg.id, user_tg.username, user_tg.first_name)
    info = await user_status_summary(user)
    text = _render_status(info)

    if isinstance(target, CallbackQuery):
        assert target.message is not None
        await target.message.edit_text(text, reply_markup=back_button())
        await target.answer()
    else:
        await target.answer(text, reply_markup=back_button())


@router.message(Command("status"))
async def on_status_cmd(message: Message) -> None:
    await _send_status(message)


@router.callback_query(F.data == "menu:status")
async def on_status_cb(cb: CallbackQuery) -> None:
    await _send_status(cb)
