"""When is the next morning call, and which trial day is it."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

ALL_DAYS = 0b1111111


def day_enabled(mask: int, weekday: int) -> bool:
    """weekday: Monday = 0 (Python convention). Bit 0 of the mask is Monday."""
    return bool(mask & (1 << weekday))


def mask_from_days(days: list[bool]) -> int:
    """`days` in the Settings-screen order: Ravivaar (Sun) first, then Mon..Sat."""
    if len(days) != 7:
        raise ValueError("expected 7 days")
    mask = 0
    for i, on in enumerate(days):
        if on:
            weekday = 6 if i == 0 else i - 1
            mask |= 1 << weekday
    return mask


def days_from_mask(mask: int) -> list[bool]:
    return [day_enabled(mask, 6)] + [day_enabled(mask, wd) for wd in range(6)]


def next_call_at(call_time: time, mask: int, tz_name: str, after: datetime) -> datetime | None:
    """First enabled slot strictly after `after`. None if no day is enabled."""
    if mask & ALL_DAYS == 0:
        return None
    tz = ZoneInfo(tz_name)
    local_after = after.astimezone(tz)
    for offset in range(0, 8):
        d = local_after.date() + timedelta(days=offset)
        candidate = datetime.combine(d, call_time, tz)
        if candidate > local_after and day_enabled(mask, d.weekday()):
            return candidate
    return None  # unreachable when mask is non-zero


def local_today(tz_name: str, now: datetime) -> date:
    return now.astimezone(ZoneInfo(tz_name)).date()


def trial_day(trial_started_at: datetime | None, tz_name: str, now: datetime) -> int | None:
    """"Din 4 / 21": 1 on the day of the first call."""
    if trial_started_at is None:
        return None
    start = local_today(tz_name, trial_started_at)
    return (local_today(tz_name, now) - start).days + 1


def is_entitled(
    trial_started_at: datetime | None,
    entitled_until: datetime | None,
    trial_days: int,
    tz_name: str,
    now: datetime,
) -> bool:
    if entitled_until is not None and entitled_until > now:
        return True
    day = trial_day(trial_started_at, tz_name, now)
    return day is None or day <= trial_days


def spoken_time(t: time) -> str:
    """6:30 -> "6:30", 7:00 -> "7:00" for UI; the voice agent says it in words itself."""
    return f"{t.hour if t.hour <= 12 else t.hour - 12}:{t.minute:02d}"
