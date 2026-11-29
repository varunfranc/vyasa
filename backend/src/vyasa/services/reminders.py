from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.domain.hindi_time import part_of_day, time_in_words
from vyasa.models import Reminder, User


def resolve_times(
    due_local: str, remind_local: str | None, tz_name: str, now: datetime, lead_minutes: int
) -> tuple[datetime, datetime] | None:
    """"Riya 4 baje" -> remind at 3:30. Returns None when the moment has already passed."""
    tz = ZoneInfo(tz_name)
    try:
        due = datetime.fromisoformat(due_local).replace(tzinfo=tz)
        remind = datetime.fromisoformat(remind_local).replace(tzinfo=tz) if remind_local else None
    except ValueError:
        return None
    if due <= now:
        return None
    if remind is None:
        remind = due - timedelta(minutes=lead_minutes)
    remind = max(remind, now + timedelta(minutes=1))
    if remind > due:
        remind = due
    return due, remind


def add_reminder(
    session: AsyncSession, user: User, text: str, due_local: str, remind_local: str | None,
    now: datetime, source: str, call_id: int | None = None,
) -> Reminder | None:
    times = resolve_times(due_local, remind_local, user.timezone, now, get_settings().reminder_lead_minutes)
    if times is None:
        return None
    due, remind = times
    r = Reminder(user_id=user.id, text=text.strip()[:200], due_at=due, remind_at=remind, source=source,
                 source_call_id=call_id)
    session.add(r)
    return r


def spoken_reminder(text: str, due: datetime, tz_name: str, name: str | None) -> str:
    """Script for the reminder voice note, deterministic (no model call): "नमस्ते Sunita ji.
    चार बजे: Riya ko tuition se lena. ध्यान रखियेगा।" """
    local = due.astimezone(ZoneInfo(tz_name)).time()
    who = f" {name}" if name else ""
    return f"नमस्ते{who}। {part_of_day(local)} {time_in_words(local)}: {text}। ध्यान रखियेगा।"
