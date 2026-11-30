from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from livekit import api
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import current_user, db, utcnow
from vyasa.api.labels import next_call_label
from vyasa.api.schemas import CallJoinOut, CallOut, SnoozeOut
from vyasa.config import get_settings
from vyasa.integrations import livekit
from vyasa.models import Call, CallStatus, User
from vyasa.services import calls

router = APIRouter(prefix="/v1/calls", tags=["calls"])

ERRORS = {"not_found": 404, "not_ringing": 409, "already_snoozed": 409}


def _raise(e: calls.CallError) -> None:
    raise HTTPException(ERRORS.get(str(e), 400), str(e))


def _join(call: Call, user: User) -> CallJoinOut:
    assert call.room_name is not None
    s = get_settings()
    return CallJoinOut(call_id=call.id, livekit_url=s.livekit_public_url or s.livekit_url, room=call.room_name,
                       token=livekit.participant_token(user.id, call.room_name))


def call_out(call: Call, user: User) -> CallOut:
    summary = call.summary or {}
    return CallOut(
        id=call.id, kind=call.kind.value, status=call.status, scheduled_for=call.scheduled_for,
        duration_s=call.duration_s, day_number=call.day_number, thought=summary.get("thought"),
        evening_prompt=summary.get("evening_prompt"), reminders=summary.get("reminders") or [],
        next_call_label=next_call_label(user.next_call_at, user.timezone, utcnow()),
    )


@router.post("", response_model=CallJoinOut)
async def call_now(user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> CallJoinOut:
    """"Abhi baat kijiye". Creates the room and dispatches the agent before returning, so the app
    joins a room the agent is already entering."""
    call, created = await calls.start_on_demand(session, user, utcnow())
    await session.commit()
    if created:
        try:
            await livekit.open_call_room(call.id, call.room_name or "")
        except Exception as exc:
            call.status, call.end_reason = CallStatus.FAILED, "dispatch_error"
            await session.commit()
            raise HTTPException(503, "voice service unavailable") from exc
    return _join(call, user)


@router.post("/{call_id}/answer", response_model=CallJoinOut)
async def answer(call_id: int, user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> CallJoinOut:
    """"Uthaiye" on the incoming-call screen."""
    try:
        call = await calls.answer(session, user, call_id)
    except calls.CallError as e:
        _raise(e)
    return _join(call, user)


@router.post("/{call_id}/snooze", response_model=SnoozeOut)
async def snooze(call_id: int, user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> SnoozeOut:
    """"Thodi der mein": Vyasa Ji calls again in ten minutes."""
    try:
        retry = await calls.snooze(session, user, call_id, utcnow())
        call = await calls.get_user_call(session, user, call_id)
    except calls.CallError as e:
        _raise(e)
    room = call.room_name
    await session.commit()
    if room:
        try:
            async with livekit.lk_api() as lk:  # release the waiting agent now
                await lk.room.delete_room(api.DeleteRoomRequest(room=room))
        except Exception:
            pass  # the agent's own ring timeout cleans up
    return SnoozeOut(retry_call_id=retry.id, retry_at=retry.scheduled_for)


@router.get("/latest", response_model=CallOut)
async def latest(user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> CallOut:
    """After-call screen: the most recent completed call."""
    call = (
        await session.execute(
            select(Call).where(Call.user_id == user.id, Call.status == CallStatus.COMPLETED)
            .order_by(Call.ended_at.desc()).limit(1)
        )
    ).scalar_one_or_none()
    if call is None:
        raise HTTPException(404, "no calls yet")
    return call_out(call, user)


@router.get("/{call_id}", response_model=CallOut)
async def get_call(call_id: int, user: User = Depends(current_user), session: AsyncSession = Depends(db)) -> CallOut:
    try:
        call = await calls.get_user_call(session, user, call_id)
    except calls.CallError as e:
        _raise(e)
    return call_out(call, user)
