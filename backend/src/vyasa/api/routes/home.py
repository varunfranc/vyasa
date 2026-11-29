from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import current_user, db, utcnow
from vyasa.api.labels import NOTICES, greeting, hhmm, next_call_label
from vyasa.api.schemas import HomeOut, TodayItem
from vyasa.config import get_settings
from vyasa.domain import panchang, schedule
from vyasa.domain.cities import coords_for
from vyasa.models import Call, CallStatus, Reminder, ReminderStatus, User
from vyasa.services.users import festival_phrase, festival_soon

router = APIRouter(prefix="/v1", tags=["home"])


@router.get("/home", response_model=HomeOut)
async def home(user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> HomeOut:
    now = utcnow()
    tz = ZoneInfo(user.timezone)
    today = now.astimezone(tz).date()
    today_items: list[TodayItem] = []

    if user.include_tithi or user.include_rahu_kaal:
        lat, lon = (user.lat, user.lon) if user.lat is not None else coords_for(user.city)
        p = panchang.panchang_for(today, lat, lon, user.timezone)
        if user.include_tithi:
            today_items.append(TodayItem(kind="tithi", label=f"{p.tithi.label} tithi"))
        if user.include_rahu_kaal:
            start, end = panchang.round_to_5min(p.rahu_kaal_start), panchang.round_to_5min(p.rahu_kaal_end)
            today_items.append(TodayItem(kind="rahu_kaal", label="Rahu kaal",
                                         value=f"{start:%H:%M} – {end:%H:%M}"))

    day_start = datetime.combine(today, time(0), tz)
    reminders = (
        await session.execute(
            select(Reminder).where(Reminder.user_id == user.id, Reminder.status == ReminderStatus.PENDING,
                                   Reminder.due_at >= now, Reminder.due_at < day_start + timedelta(days=1))
            .order_by(Reminder.due_at)
        )
    ).scalars().all()
    today_items += [TodayItem(kind="reminder", label=r.text, value=hhmm(r.due_at, user.timezone)) for r in reminders]

    last = (
        await session.execute(
            select(Call).where(Call.user_id == user.id, Call.status == CallStatus.COMPLETED)
            .order_by(Call.ended_at.desc()).limit(1)
        )
    ).scalar_one_or_none()
    notice = None
    if last and last.summary and last.ended_at and last.ended_at.astimezone(tz).date() == today:
        notice = NOTICES.get(last.summary.get("notice") or "")

    live = (
        await session.execute(
            select(Call.id).where(Call.user_id == user.id,
                                  Call.status.in_([CallStatus.RINGING, CallStatus.IN_PROGRESS])).limit(1)
        )
    ).scalar_one_or_none()

    fest = await festival_soon(session, user, now)
    return HomeOut(
        greeting=greeting(user.display_name, now, user.timezone),
        day_number=schedule.trial_day(user.trial_started_at, user.timezone, now),
        trial_days=get_settings().trial_days,
        next_call_label=next_call_label(user.next_call_at, user.timezone, now),
        next_call_at=user.next_call_at,
        today=today_items,
        notice=notice,
        festival_nudge=f"{festival_phrase(fest, today)}. Apnon ko aashirvaad bhejiye"
        if fest and fest.blessing_nudge else None,
        live_call_id=live,
    )
