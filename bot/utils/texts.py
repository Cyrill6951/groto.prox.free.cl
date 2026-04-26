"""Пользовательские тексты (RU)."""
from __future__ import annotations

from config import settings


def greeting(name: str) -> str:
    return (
        f"👋 Привет, <b>{name}</b>!\n\n"
        f"Это бот сервиса <b>{settings.BOT_BRAND_NAME}</b>.\n"
        "Здесь вы можете получить ключ для подключения, посмотреть статус "
        "или продлить подписку.\n\n"
        "Выберите действие в меню ниже."
    )


HELP_TEXT = (
    "<b>📖 Инструкция по подключению</b>\n\n"
    "<b>VPN (VLESS / Trojan):</b>\n"
    "1. Установите клиент:\n"
    "   • iOS — <a href=\"https://apps.apple.com/app/v2raytun/id6476628951\">v2RayTun</a> "
    "или <a href=\"https://apps.apple.com/app/streisand/id6450534064\">Streisand</a>\n"
    "   • Android — <a href=\"https://play.google.com/store/apps/details?id=com.v2raytun.android\">v2RayTun</a> "
    "или <a href=\"https://github.com/hiddify/hiddify-next/releases\">Hiddify</a>\n"
    "   • Windows/macOS — <a href=\"https://github.com/hiddify/hiddify-next/releases\">Hiddify</a> или "
    "<a href=\"https://github.com/2dust/v2rayN/releases\">v2rayN</a>\n"
    "2. Нажмите «🚀 Получить ключ» → «🌐 VPN ключ».\n"
    "3. Скопируйте <b>subscription-ссылку</b> и вставьте её в клиент "
    "(«Добавить подписку» / «Add from URL»).\n"
    "4. Включите VPN в приложении.\n\n"
    "<b>Telegram Proxy (MTProto):</b>\n"
    "1. Нажмите «🚀 Получить ключ» → «📱 Telegram Proxy».\n"
    "2. Нажмите на полученную ссылку — Telegram сам предложит добавить прокси.\n\n"
    "<b>Маршрутизация:</b>\n"
    "Российские банки, Госуслуги, Почта и Telegram работают <b>напрямую</b> "
    "(без VPN), чтобы не срабатывал анти-фрод. Всё остальное — через VPN."
)


SUPPORT_TEXT = (
    "❓ <b>Поддержка</b>\n\n"
    "Если что-то не работает:\n"
    "1. Перевыпустите ключ (обновите подписку в клиенте).\n"
    "2. Проверьте, не истёк ли срок.\n"
    "3. Напишите администратору — отметьте его через меню."
)


NO_KEY_TEXT = "У вас пока нет активного ключа. Получите его в меню."


ADMIN_DENIED = "⛔ Эта команда доступна только администратору."
