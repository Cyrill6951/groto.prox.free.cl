"""Inline-клавиатуры бота."""
from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu(is_admin: bool = False) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🚀 Получить ключ", callback_data="menu:get_key")
    b.button(text="📊 Мой статус", callback_data="menu:status")
    b.button(text="⏰ Продлить ключ", callback_data="menu:extend")
    b.button(text="📖 Инструкция", callback_data="menu:help")
    b.button(text="❓ Поддержка", callback_data="menu:support")
    if is_admin:
        b.button(text="👨‍💼 Админ-меню", callback_data="admin:root")
    b.adjust(2, 2, 1, 1)
    return b.as_markup()


def key_type_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📱 Telegram Proxy", callback_data="key:telegram")
    b.button(text="🌐 VPN ключ", callback_data="key:vpn")
    b.button(text="♾️ Безлимитный", callback_data="key:unlimited")
    b.button(text="« Назад", callback_data="menu:back")
    b.adjust(1)
    return b.as_markup()


def extend_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="+7 дней", callback_data="extend:7")
    b.button(text="+30 дней", callback_data="extend:30")
    b.button(text="+90 дней", callback_data="extend:90")
    b.button(text="« Назад", callback_data="menu:back")
    b.adjust(3, 1)
    return b.as_markup()


def back_button() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="« В меню", callback_data="menu:back")
    return b.as_markup()


def admin_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="👥 Пользователи", callback_data="admin:users")
    b.button(text="🔑 Ключи", callback_data="admin:keys")
    b.button(text="📈 Статистика", callback_data="admin:stats")
    b.button(text="« Назад", callback_data="menu:back")
    b.adjust(2, 1, 1)
    return b.as_markup()


def admin_users_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📋 Список (10 последних)", callback_data="admin:users_list")
    b.button(text="🔍 Найти по TG ID", callback_data="admin:users_find")
    b.button(text="« Назад", callback_data="admin:root")
    b.adjust(1)
    return b.as_markup()
