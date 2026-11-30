"""Call lifecycle.

    scheduler: user.next_call_at due  -> Call(SCHEDULED) + job dispatch_call at scheduled_for
    dispatch_call                      -> room + agent dispatch, Call(RINGING), push or SIP dial
    agent: person joins / answers      -> IN_PROGRESS
    agent: call ends                   -> COMPLETED + transcript + job post_call
    agent: nobody answers              -> MISSED (+ one RETRY in 10 min for scheduled calls)
    app: "Thodi der mein"              -> SNOOZED + RETRY in 10 min
    app: "Abhi baat kijiye"            -> ON_DEMAND call, RINGING immediately, token returned
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.domain import schedule
from vyasa.integrations import livekit
from vyasa.models import (
    Call,
    CallChannel,
    CallKind,
    CallStatus,
    CallTurn,
    Gift,
    Memory,
    MemoryCategory,
    User,
    UserStatus,
)
from vyasa.security import is_demo_phone, scrub_sensitive
from vyasa.services import jobs
from vyasa.services.reminders import add_reminder
from vyasa.services.users import refresh_next_call, set_city

log = logging.getLogger(__name__)

LIVE = (CallStatus.SCHEDULED, CallStatus.RINGING, CallStatus.IN_PROGRESS)


class CallError(Exception):
    pass


# ---------------------------------------------------------------- scheduling


async def schedule_due(session: AsyncSession, now: datetime, batch: int = 200) -> int:
    """Materialise the next morning call for every user whose slot is within the lead window."""
    s = get_settings()
    users = (
        await session.execute(
            select(User)
            .where(
                User.next_call_at.is_not(None),
                User.next_call_at <= now + timedelta(minutes=s.schedule_lead_minutes),
                User.status.in_([UserStatus.ACTIVE, UserStatus.INVITED]),
            )
            .order_by(User.next_call_at)
            .limit(batch)
            .with_for_update(skip_locked=True)
        )
    ).scalars().all()
    created = 0
    for user in users:
        slot = user.next_call_at
        assert slot is not None
        if not schedule.is_entitled(user.trial_started_at, user.entitled_until, s.trial_days, user.timezone, now):
            log.info("user %s trial over and no plan; not scheduling", user.id)
            user.next_call_at = None
            continue
        if slot >= now - timedelta(minutes=30):  # skip slots we were down for; never call late
            call_id = (
                await session.execute(
                    insert(Call)
                    .values(user_id=user.id, kind=CallKind.SCHEDULED, channel=user.call_channel,
                            status=CallStatus.SCHEDULED, scheduled_for=slot)
                    .on_conflict_do_nothing(constraint="uq_call_slot")
                    .returning(Call.id)
                )
            ).scalar_one_or_none()
            if call_id is not None:
                await jobs.enqueue(session, "dispatch_call", {"call_id": call_id}, run_at=slot,
                                   dedupe_key=f"dispatch:{call_id}", max_attempts=2)
                created += 1
        refresh_next_call(user, max(slot, now - timedelta(minutes=30)))
    return created


async def _live_call_for(session: AsyncSession, user_id: int, exclude: int | None = None) -> Call | None:
    q = select(Call).where(Call.user_id == user_id, Call.status.in_([CallStatus.RINGING, CallStatus.IN_PROGRESS]))
    if exclude is not None:
        q = q.where(Call.id != exclude)
    return (await session.execute(q.limit(1))).scalar_one_or_none()


async def prepare_dispatch(session: AsyncSession, call_id: int, now: datetime) -> Call | None:
    """DB half of dispatch: decide channel, assign a room, mark RINGING. Returns None to skip."""
    call = await session.get(Call, call_id, with_for_update=True)
    if call is None or call.status != CallStatus.SCHEDULED:
        return None
    user = await session.get(User, call.user_id)
    assert user is not None
    if user.status not in (UserStatus.ACTIVE, UserStatus.INVITED) or await _live_call_for(session, user.id, call.id):
        call.status = CallStatus.CANCELLED
        call.end_reason = "user_inactive_or_busy"
        return None
    if is_demo_phone(user.phone_e164):  # demo users only use "Abhi baat kijiye" in the browser
        call.status = CallStatus.CANCELLED
        call.end_reason = "demo_user"
        return None
    if call.channel == CallChannel.APP and not user.push_token:
        call.channel = CallChannel.PHONE  # no app installed on this phone: ring the number
    call.room_name = livekit.new_room_name(call.id)
    call.status = CallStatus.RINGING
    call.ringing_at = now
    return call


async def start_on_demand(session: AsyncSession, user: User, now: datetime) -> tuple[Call, bool]:
    """Returns (call, created). A call that started ringing moments ago is reused (a double tap);
    anything older is treated as stuck, e.g. its agent was restarted by a deploy, and replaced.
    Reusing a stuck call would put the person in a room with nobody to talk to."""
    existing = await _live_call_for(session, user.id)
    if existing is not None:
        fresh = (existing.status == CallStatus.RINGING and existing.ringing_at is not None
                 and existing.ringing_at > now - timedelta(seconds=get_settings().ring_timeout_s))
        if fresh:
            return existing, False
        existing.status, existing.end_reason, existing.ended_at = CallStatus.FAILED, "superseded", now
    call = Call(user_id=user.id, kind=CallKind.ON_DEMAND, channel=CallChannel.APP,
                status=CallStatus.RINGING, scheduled_for=now, ringing_at=now)
    session.add(call)
    await session.flush()
    call.room_name = livekit.new_room_name(call.id)
    return call, True


async def get_user_call(session: AsyncSession, user: User, call_id: int) -> Call:
    call = await session.get(Call, call_id)
    if call is None or call.user_id != user.id:
        raise CallError("not_found")
    return call


async def answer(session: AsyncSession, user: User, call_id: int) -> Call:
    call = await get_user_call(session, user, call_id)
    if call.status not in (CallStatus.RINGING, CallStatus.IN_PROGRESS) or call.room_name is None:
        raise CallError("not_ringing")
    return call


async def snooze(session: AsyncSession, user: User, call_id: int, now: datetime) -> Call:
    call = await get_user_call(session, user, call_id)
    if call.status != CallStatus.RINGING:
        raise CallError("not_ringing")
    call.status = CallStatus.SNOOZED
    call.ended_at = now
    call.end_reason = "snoozed"
    retry = await _schedule_retry(session, call, now + timedelta(minutes=get_settings().snooze_minutes))
    if retry is None:
        raise CallError("already_snoozed")
    return retry


async def _schedule_retry(session: AsyncSession, call: Call, at: datetime) -> Call | None:
    if call.attempt >= 2:
        return None  # one retry only: never chase people
    retry = Call(user_id=call.user_id, kind=CallKind.RETRY, channel=call.channel,
                 status=CallStatus.SCHEDULED, scheduled_for=at, attempt=call.attempt + 1)
    session.add(retry)
    await session.flush()
    await jobs.enqueue(session, "dispatch_call", {"call_id": retry.id}, run_at=at,
                       dedupe_key=f"dispatch:{retry.id}", max_attempts=2)
    return retry


# ---------------------------------------------------------------- called by the voice agent


async def mark_in_progress(session: AsyncSession, call_id: int, now: datetime) -> None:
    call = await session.get(Call, call_id, with_for_update=True)
    if call is not None and call.status == CallStatus.RINGING:
        call.status = CallStatus.IN_PROGRESS
        call.started_at = now


async def mark_missed(session: AsyncSession, call_id: int, now: datetime, reason: str) -> None:
    call = await session.get(Call, call_id, with_for_update=True)
    if call is None or call.status != CallStatus.RINGING:
        return  # snoozed or already handled
    call.status = CallStatus.MISSED
    call.ended_at = now
    call.end_reason = reason
    if call.kind == CallKind.SCHEDULED:
        await _schedule_retry(session, call, now + timedelta(minutes=get_settings().missed_call_retry_minutes))


async def mark_completed(
    session: AsyncSession, call_id: int, turns: list[tuple[str, str]], now: datetime, reason: str
) -> None:
    call = await session.get(Call, call_id, with_for_update=True)
    if call is None or call.status in (CallStatus.COMPLETED, CallStatus.FAILED):
        return
    user = await session.get(User, call.user_id, with_for_update=True)
    assert user is not None
    call.status = CallStatus.COMPLETED
    call.started_at = call.started_at or now
    call.ended_at = now
    call.end_reason = reason
    for speaker, text in turns:
        if text.strip():
            session.add(CallTurn(call_id=call.id, speaker=speaker, text=scrub_sensitive(text)))
    first_call = user.trial_started_at is None
    if first_call:
        user.trial_started_at = now
    if user.status == UserStatus.INVITED:
        user.status = UserStatus.ACTIVE
    call.day_number = schedule.trial_day(user.trial_started_at, user.timezone, now)
    await jobs.enqueue(session, "post_call", {"call_id": call.id}, dedupe_key=f"post_call:{call.id}")
    if first_call:
        gift = (
            await session.execute(select(Gift).where(Gift.recipient_user_id == user.id,
                                                     Gift.first_call_notified_at.is_(None)))
        ).scalars().first()
        if gift is not None:
            await jobs.enqueue(session, "gift_first_call", {"gift_id": gift.id}, dedupe_key=f"gift_first:{gift.id}")


async def sweep_stale(session: AsyncSession, now: datetime) -> int:
    """Calls stuck RINGING/IN_PROGRESS because an agent crashed."""
    s = get_settings()
    stale = (
        await session.execute(
            select(Call).where(
                ((Call.status == CallStatus.RINGING) & (Call.ringing_at < now - timedelta(minutes=5)))
                | ((Call.status == CallStatus.IN_PROGRESS)
                   & (Call.started_at < now - timedelta(minutes=s.max_call_minutes + 5)))
            ).with_for_update(skip_locked=True)
        )
    ).scalars().all()
    for call in stale:
        call.status = CallStatus.FAILED
        call.ended_at = now
        call.end_reason = "stale"
    return len(stale)


# ---------------------------------------------------------------- after the call


async def apply_extraction(session: AsyncSession, call: Call, user: User, ex, now: datetime) -> list[str]:
    """Apply a CallExtraction. Returns follow-up actions for the caller (WhatsApp messages)."""
    followups: list[str] = []
    if ex.preferred_name and not user.display_name:
        user.display_name = ex.preferred_name.strip()[:80]
    if ex.city and not user.city:
        set_city(user, ex.city.strip()[:80])
    if ex.forget_memory_ids:
        rows = (
            await session.execute(
                select(Memory).where(Memory.user_id == user.id, Memory.id.in_(ex.forget_memory_ids))
            )
        ).scalars().all()
        for m in rows:
            await session.delete(m)
    for m in ex.new_memories:
        session.add(Memory(user_id=user.id, category=MemoryCategory(m.category),
                           text=scrub_sensitive(m.text)[:300], source="call", source_call_id=call.id))

    tz = ZoneInfo(user.timezone)
    reminder_cards = []
    for r in ex.reminders:
        rem = add_reminder(session, user, scrub_sensitive(r.text), r.due_local, r.remind_local, now, "call", call.id)
        if rem is not None:
            reminder_cards.append({"text": rem.text, "remind_at": rem.remind_at.astimezone(tz).strftime("%H:%M")})

    notice = None
    if ex.asked_rahu_kaal and not user.include_rahu_kaal:
        user.rahu_kaal_asks += 1
        if user.rahu_kaal_asks >= 3:
            user.include_rahu_kaal = True
            notice = "rahu_kaal_enabled"  # Home: "Aapne teen din rahu kaal poochha. Ab se roz bataunga."
    if ex.wants_calls_stopped:
        followups.append("confirm_stop")
    if ex.wellbeing == "crisis":
        log.warning("SAFETY: call %s flagged crisis for user %s", call.id, user.id)
        followups.append("safety_alert")

    call.summary = {
        "thought": ex.thought_of_day,
        "evening_prompt": ex.evening_prompt,
        "reminders": reminder_cards,
        "notice": notice,
        "wellbeing": ex.wellbeing,
    }
    return followups
