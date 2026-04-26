"""Хелперы форматирования."""
from __future__ import annotations

from datetime import datetime, timezone


def fmt_bytes(n: int) -> str:
    if not n:
        return "—"
    units = ["Б", "КБ", "МБ", "ГБ", "ТБ"]
    size = float(n)
    i = 0
    while size >= 1024 and i < len(units) - 1:
        size /= 1024
        i += 1
    return f"{size:.2f} {units[i]}"


def fmt_ts(ts: int | None) -> str:
    if not ts:
        return "без срока"
    dt = datetime.fromtimestamp(ts, tz=timezone.utc).astimezone()
    return dt.strftime("%Y-%m-%d %H:%M")


def fmt_dt(dt: datetime | None) -> str:
    if not dt:
        return "без срока"
    return dt.astimezone().strftime("%Y-%m-%d %H:%M")


def fmt_days_left(ts: int | None) -> str:
    if not ts:
        return "∞"
    now = datetime.now(timezone.utc).timestamp()
    left = int((ts - now) / 86400)
    if left < 0:
        return "истёк"
    if left == 0:
        return "< 1 дня"
    return f"{left} дн."
