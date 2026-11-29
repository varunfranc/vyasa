"""Small copy helpers so every screen phrases things the same way (Roman Hinglish, per mockups)."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from vyasa.llm.persona import WEEKDAYS_HI
from vyasa.models import MemoryCategory

MEMORY_TITLES = {
    MemoryCategory.PARIVAR: "Parivar",
    MemoryCategory.SEHAT: "Sehat",
    MemoryCategory.PASAND: "Pasand",
    MemoryCategory.DINCHARYA: "Dincharya",
    MemoryCategory.OTHER: "Aur",
}

NOTICES = {"rahu_kaal_enabled": "Aapne teen din rahu kaal poochha. Ab se roz bataunga."}


def _part_of_day(hour: int) -> str:
    if hour < 12:
        return "subah"
    if hour < 16:
        return "dopahar"
    if hour < 19:
        return "shaam"
    return "raat"


def next_call_label(next_call_at: datetime | None, tz_name: str, now: datetime) -> str | None:
    if next_call_at is None:
        return None
    tz = ZoneInfo(tz_name)
    local, today = next_call_at.astimezone(tz), now.astimezone(tz).date()
    days = (local.date() - today).days
    when = {0: "Aaj", 1: "Kal"}.get(days, WEEKDAYS_HI[local.weekday()] if days < 7 else local.strftime("%d %b"))
    hhmm = f"{local.hour % 12 or 12}:{local.minute:02d}"
    return f"{when} {_part_of_day(local.hour)} {hhmm} par milte hain"


def greeting(name: str | None, now: datetime, tz_name: str) -> str:
    hour = now.astimezone(ZoneInfo(tz_name)).hour
    word = "Suprabhat" if hour < 12 else "Namaste"
    return f"{word}, {name}" if name else word


def hhmm(dt: datetime, tz_name: str) -> str:
    local = dt.astimezone(ZoneInfo(tz_name))
    return f"{local.hour % 12 or 12}:{local.minute:02d}"
