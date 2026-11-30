from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.domain import panchang, schedule
from vyasa.domain.cities import coords_for
from vyasa.llm.persona import PersonContext
from vyasa.models import (
    Call,
    CallStatus,
    Festival,
    Language,
    Memory,
    MemoryCategory,
    Reminder,
    ReminderStatus,
    User,
    UserStatus,
)


async def get_or_create_by_phone(session: AsyncSession, phone_e164: str) -> tuple[User, bool]:
    user = (await session.execute(select(User).where(User.phone_e164 == phone_e164))).scalar_one_or_none()
    if user is not None:
        if user.status == UserStatus.DELETED:
            user.status = UserStatus.ACTIVE
        return user, False
    user = User(phone_e164=phone_e164, timezone=get_settings().default_timezone, status=UserStatus.ACTIVE)
    session.add(user)
    await session.flush()
    return user, True


def refresh_next_call(user: User, now: datetime) -> None:
    if user.call_time is None or user.status not in (UserStatus.ACTIVE, UserStatus.INVITED):
        user.next_call_at = None
        return
    user.next_call_at = schedule.next_call_at(user.call_time, user.call_days_mask, user.timezone, now)


def set_city(user: User, city: str | None, lat: float | None = None, lon: float | None = None) -> None:
    user.city = city
    if lat is not None and lon is not None:
        user.lat, user.lon = lat, lon
    else:
        user.lat, user.lon = coords_for(city)


ONBOARDING_MEMORY_FIELDS: list[tuple[str, MemoryCategory, str]] = [
    ("household", MemoryCategory.PARIVAR, "Ghar mein: {}"),
    ("morning", MemoryCategory.DINCHARYA, "Subah ki shuruaat: {}"),
    ("on_mind", MemoryCategory.OTHER, "Aajkal din: {}"),
    ("comfort", MemoryCategory.PASAND, "Sukoon milta hai: {}"),
]


async def apply_onboarding(
    session: AsyncSession,
    user: User,
    *,
    name: str,
    city: str | None,
    household: str | None,
    morning: str | None,
    on_mind: str | None,
    call_time: time,
    comfort: str | None = None,
    wants_panchang: bool,
    language: Language | None,
    now: datetime,
) -> None:
    user.display_name = name.strip().strip(".,!?।").strip()[:80]  # STT returns "Varun." for a spoken name
    set_city(user, city)
    user.call_time = call_time
    user.include_tithi = wants_panchang
    if language is not None:
        user.language = language
    answers = {"household": household, "morning": morning, "on_mind": on_mind, "comfort": comfort}
    for key, category, fmt in ONBOARDING_MEMORY_FIELDS:
        value = answers[key]
        if value and value.strip() and value.strip().lower() != "kuch khaas nahi":
            session.add(Memory(user_id=user.id, category=category, text=fmt.format(value.strip())[:300],
                               source="onboarding"))
    user.onboarded_at = user.onboarded_at or now
    refresh_next_call(user, now)


def panchang_line(user: User, now: datetime) -> str | None:
    if not (user.include_tithi or user.include_rahu_kaal):
        return None
    lat, lon = (user.lat, user.lon) if user.lat is not None else coords_for(user.city)
    today = schedule.local_today(user.timezone, now)
    p = panchang.panchang_for(today, lat, lon, user.timezone)
    parts = []
    if user.include_tithi:
        parts.append(f"tithi {p.tithi.label}")
    if user.include_rahu_kaal:
        start = panchang.round_to_5min(p.rahu_kaal_start).strftime("%H:%M")
        end = panchang.round_to_5min(p.rahu_kaal_end).strftime("%H:%M")
        parts.append(f"rahu kaal {start} to {end} (say the times in words)")
    return "; ".join(parts)


async def festival_soon(session: AsyncSession, user: User, now: datetime, within_days: int = 2) -> Festival | None:
    today = schedule.local_today(user.timezone, now)
    return (
        await session.execute(
            select(Festival)
            .where(Festival.on_date >= today, Festival.on_date <= today + timedelta(days=within_days))
            .order_by(Festival.on_date)
            .limit(1)
        )
    ).scalar_one_or_none()


def festival_phrase(f: Festival, today) -> str:
    days = (f.on_date - today).days
    when = {0: "Aaj", 1: "Kal", 2: "Parson"}.get(days, f"{days} din mein")
    return f"{when} {f.name}"


async def build_context(session: AsyncSession, user: User, now: datetime, call: Call | None = None) -> PersonContext:
    tz = ZoneInfo(user.timezone)
    local_now = now.astimezone(tz)
    today = local_now.date()
    day_start = datetime.combine(today, time(0), tz)

    memories = (
        await session.execute(
            select(Memory.text).where(Memory.user_id == user.id).order_by(Memory.created_at).limit(60)
        )
    ).scalars().all()

    reminders = []
    if user.include_reminders:
        rows = (
            await session.execute(
                select(Reminder)
                .where(
                    Reminder.user_id == user.id,
                    Reminder.status == ReminderStatus.PENDING,
                    Reminder.due_at >= day_start,
                    Reminder.due_at < day_start + timedelta(days=1),
                )
                .order_by(Reminder.due_at)
            )
        ).scalars().all()
        reminders = [f"{r.text} at {r.due_at.astimezone(tz).strftime('%H:%M')}" for r in rows]

    previous = (
        await session.execute(
            select(Call)
            .where(Call.user_id == user.id, Call.status == CallStatus.COMPLETED)
            .order_by(Call.ended_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    last_prompt = None
    missed_yesterday = False
    if previous is not None and previous.ended_at is not None:
        prev_day = previous.ended_at.astimezone(tz).date()
        if prev_day == today - timedelta(days=1) and previous.summary:
            last_prompt = previous.summary.get("evening_prompt")
        missed_yesterday = (today - prev_day).days >= 2 and schedule.day_enabled(
            user.call_days_mask, (today - timedelta(days=1)).weekday()
        )

    fest = await festival_soon(session, user, now)
    return PersonContext(
        name=user.display_name,
        language=user.language,
        city=user.city,
        today=today,
        local_time=local_now,
        day_number=schedule.trial_day(user.trial_started_at, user.timezone, now),
        panchang_line=panchang_line(user, now),
        festival_line=festival_phrase(fest, today) if fest and fest.blessing_nudge else None,
        memories=list(memories),
        todays_reminders=reminders,
        last_evening_prompt=last_prompt,
        missed_yesterday=missed_yesterday,
        first_call=previous is None,
        needs_call_time=user.call_time is None,
        call_kind=call.kind.value if call else "chat",
    )
