from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import current_user, db, utcnow
from vyasa.api.labels import MEMORY_TITLES
from vyasa.api.schemas import (
    MemoriesOut,
    MemoryGroup,
    MemoryItem,
    MeOut,
    OnboardingIn,
    PushTokenIn,
    SettingsIn,
)
from vyasa.config import get_settings
from vyasa.domain import schedule
from vyasa.models import AuthSession, CallChannel, Memory, MemoryCategory, User, UserStatus
from vyasa.security import mask_phone
from vyasa.services import jobs, users

router = APIRouter(prefix="/v1/me", tags=["me"])


def me_out(user: User) -> MeOut:
    return MeOut(
        id=user.id, phone_masked=mask_phone(user.phone_e164), display_name=user.display_name,
        language=user.language, city=user.city, call_time=user.call_time,
        days=schedule.days_from_mask(user.call_days_mask), call_channel=user.call_channel.value,
        include_tithi=user.include_tithi, include_rahu_kaal=user.include_rahu_kaal,
        include_reminders=user.include_reminders, include_food=user.include_food,
        include_faith=user.faith_opt_in,
        onboarded=user.onboarded_at is not None, next_call_at=user.next_call_at,
        day_number=schedule.trial_day(user.trial_started_at, user.timezone, utcnow()),
        trial_days=get_settings().trial_days,
    )


@router.get("", response_model=MeOut)
async def get_me(user: User = Depends(current_user)) -> MeOut:
    return me_out(user)


@router.post("/onboarding", response_model=MeOut)
async def onboarding(body: OnboardingIn, user: User = Depends(current_user),
                     session: AsyncSession = Depends(db)) -> MeOut:
    first_time = user.onboarded_at is None
    await users.apply_onboarding(
        session, user, name=body.name, city=body.city, household=body.household, morning=body.morning,
        on_mind=body.on_mind, comfort=body.comfort, call_time=body.call_time, wants_panchang=body.wants_panchang,
        language=body.language, now=utcnow(),
    )
    if first_time and user.call_time is not None:  # older clients still send the time here
        await queue_welcome(session, user)
    return me_out(user)


async def queue_welcome(session: AsyncSession, user: User) -> None:
    """The WhatsApp welcome names the daily call time, so it goes out once a time is chosen
    (Varun, 30 Nov: the time is now asked after the first call). Sent once per person."""
    await jobs.enqueue(session, "welcome_whatsapp", {"user_id": user.id}, dedupe_key=f"welcome:{user.id}",
                       max_attempts=3)


@router.patch("/settings", response_model=MeOut)
async def update_settings(body: SettingsIn, user: User = Depends(current_user),
                          session: AsyncSession = Depends(db)) -> MeOut:
    if body.call_time is not None:
        first_time_chosen = user.call_time is None
        user.call_time = body.call_time
        if first_time_chosen and user.onboarded_at is not None:
            await queue_welcome(session, user)
    if body.days is not None:
        user.call_days_mask = schedule.mask_from_days(body.days)
    if body.language is not None:
        user.language = body.language
    for field in ("include_tithi", "include_rahu_kaal", "include_reminders", "include_food"):
        value = getattr(body, field)
        if value is not None:
            setattr(user, field, value)
    if body.include_faith is not None:
        user.faith_opt_in = body.include_faith
    if body.city is not None or body.lat is not None:
        users.set_city(user, body.city or user.city, body.lat, body.lon)
    users.refresh_next_call(user, utcnow())
    return me_out(user)


@router.put("/push-token", status_code=204)
async def set_push_token(body: PushTokenIn, user: User = Depends(current_user)) -> None:
    user.push_token = body.token
    user.call_channel = CallChannel.APP  # the app is installed: ring it rather than the phone line


@router.get("/memories", response_model=MemoriesOut)
async def memories(user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> MemoriesOut:
    rows = (
        await session.execute(select(Memory).where(Memory.user_id == user.id).order_by(Memory.created_at))
    ).scalars().all()
    groups: list[MemoryGroup] = []
    for cat in MemoryCategory:
        items = [MemoryItem(id=m.id, text=m.text) for m in rows if m.category == cat]
        if items:
            groups.append(MemoryGroup(category=cat, title=MEMORY_TITLES[cat], items=items))
    return MemoriesOut(groups=groups)


@router.delete("/memories/{memory_id}", status_code=204)
async def forget_one(memory_id: int, user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> None:
    result = await session.execute(delete(Memory).where(Memory.id == memory_id, Memory.user_id == user.id))
    if result.rowcount == 0:
        raise HTTPException(404, "not found")


@router.delete("/memories", status_code=204)
async def forget_all(user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> None:
    """"Sab bhool jaiye"."""
    await session.execute(delete(Memory).where(Memory.user_id == user.id))


@router.delete("", status_code=202)
async def delete_account(user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> None:
    user.status = UserStatus.DELETED
    user.next_call_at = None
    await session.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    await jobs.enqueue(session, "delete_user_data", {"user_id": user.id}, dedupe_key=f"delete:{user.id}")
