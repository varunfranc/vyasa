"""Demo login for judges: `docker compose up` has no WhatsApp linked, so the real signup cannot
finish. Each demo login creates a fresh, isolated user seeded with a few days of history so every
screen has something to show (Sunita ji, day 4 of 21).

Safety: demo users get a +999 number. 999 is not a country code, so no real person can own it,
and every WhatsApp send or phone call to such a number is dropped (see is_demo_phone)."""

from __future__ import annotations

import secrets
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.models import (
    AuthSession,
    Call,
    CallChannel,
    CallKind,
    CallStatus,
    Language,
    Memory,
    MemoryCategory,
    Reminder,
    User,
    UserStatus,
)
from vyasa.security import DEMO_PREFIX, hash_token, is_demo_phone, new_token
from vyasa.services.users import refresh_next_call, set_city

__all__ = ["DEMO_PREFIX", "DemoLimit", "create_demo_user", "is_demo_phone"]
MAX_PER_HOUR = 300

MEMORIES = [  # from the "Vyasa Ji aapke baare mein" mockup
    (MemoryCategory.PARIVAR, "Beti Riya, 12 saal, roz chaar baje tuition"),
    (MemoryCategory.PARIVAR, "Saasu maa ki tulsi wali aadat"),
    (MemoryCategory.PARIVAR, "Beta Amit Bengaluru mein, Ravivaar ko call"),
    (MemoryCategory.SEHAT, "BP ke liye doctor sahab se milte hain"),
    (MemoryCategory.SEHAT, "Shaam ko bees minute sair"),
    (MemoryCategory.PASAND, "Adrak wali chai, kam cheeni"),
    (MemoryCategory.PASAND, "Lata ji ke purane geet"),
]


class DemoLimit(Exception):
    pass


async def create_demo_user(session: AsyncSession, now: datetime) -> tuple[User, str]:
    recent = (
        await session.execute(
            select(func.count(User.id)).where(User.phone_e164.like(f"{DEMO_PREFIX}%"),
                                              User.created_at > now - timedelta(hours=1))
        )
    ).scalar_one()
    if recent >= MAX_PER_HOUR:
        raise DemoLimit()

    tz = ZoneInfo("Asia/Kolkata")
    local_now = now.astimezone(tz)
    today = local_now.date()
    user = User(
        phone_e164=f"{DEMO_PREFIX}{secrets.randbelow(10**9):09d}",
        display_name="Sunita ji",
        language=Language.HINGLISH,
        timezone="Asia/Kolkata",
        status=UserStatus.ACTIVE,
        call_time=time(6, 30),
        call_days_mask=0b1111111,  # set explicitly: column defaults only apply at INSERT
        call_channel=CallChannel.APP,
        include_tithi=True,
        include_rahu_kaal=True,
        rahu_kaal_asks=3,
        onboarded_at=now - timedelta(days=4),
        trial_started_at=datetime.combine(today - timedelta(days=3), time(6, 30), tz),  # "Din 4 / 21"
    )
    set_city(user, "Lucknow")
    refresh_next_call(user, now)
    session.add(user)
    await session.flush()

    for category, text in MEMORIES:
        session.add(Memory(user_id=user.id, category=category, text=text, source="call"))

    # This morning's call, already finished: drives the after-call screen and the Home notice.
    started = min(datetime.combine(today, time(6, 30), tz), now - timedelta(minutes=10))
    session.add(Call(
        user_id=user.id, kind=CallKind.SCHEDULED, channel=CallChannel.APP, status=CallStatus.COMPLETED,
        scheduled_for=started, started_at=started, ended_at=started + timedelta(minutes=4, seconds=44),
        end_reason="complete", day_number=4, room_name=f"demo-{user.id}-{secrets.token_hex(3)}",
        summary={
            "thought": "Purani aadatein ghar ki neev hoti hain. Unhe sambhal kar rakhiye.",
            "evening_prompt": "Maa ke haath ka kaunsa khaana sabse zyada yaad aata hai?",
            "reminders": [{"text": "Riya ko tuition se lena", "remind_at": "15:30"}],
            "notice": "rahu_kaal_enabled",
            "wellbeing": "ok",
        },
    ))
    due = datetime.combine(today, time(16, 0), tz)
    if due <= now:
        due = now + timedelta(hours=2)
    session.add(Reminder(user_id=user.id, text="Riya ko tuition se lena", due_at=due,
                         remind_at=due - timedelta(minutes=30), source="call"))

    token = new_token()
    session.add(AuthSession(user_id=user.id, token_hash=hash_token(token), last_seen_at=now))
    return user, token
