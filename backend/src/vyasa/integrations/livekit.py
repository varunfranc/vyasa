"""LiveKit: one room per call. The API/worker creates the room and dispatches the `vyas-ji` agent
into it; the app joins with a short-lived token (in-app call) or the agent dials out over SIP
(phone call)."""

from __future__ import annotations

import json
import secrets
from contextlib import asynccontextmanager
from datetime import timedelta

from livekit import api

from vyasa.config import get_settings


@asynccontextmanager
async def lk_api():
    s = get_settings()
    client = api.LiveKitAPI(s.livekit_url, s.livekit_api_key, s.livekit_api_secret)
    try:
        yield client
    finally:
        await client.aclose()


def new_room_name(call_id: int) -> str:
    return f"call-{call_id}-{secrets.token_hex(4)}"


async def open_call_room(call_id: int, room_name: str) -> None:
    s = get_settings()
    async with lk_api() as lk:
        await lk.room.create_room(
            api.CreateRoomRequest(
                name=room_name,
                empty_timeout=120,  # nobody joined -> room closes; agent marks the call missed first
                departure_timeout=10,
                max_participants=3,
            )
        )
        await lk.agent_dispatch.create_dispatch(
            api.CreateAgentDispatchRequest(
                agent_name=s.livekit_agent_name,
                room=room_name,
                metadata=json.dumps({"call_id": call_id}),
            )
        )


def participant_token(user_id: int, room_name: str, ttl_minutes: int = 15) -> str:
    s = get_settings()
    return (
        api.AccessToken(s.livekit_api_key, s.livekit_api_secret)
        .with_identity(f"user-{user_id}")
        .with_name("user")
        .with_ttl(timedelta(minutes=ttl_minutes))
        .with_grants(
            api.VideoGrants(room_join=True, room=room_name, can_publish=True, can_subscribe=True,
                            can_publish_data=False)
        )
        .to_jwt()
    )


async def dial_out(room_name: str, phone_e164: str, ring_timeout_s: int, max_minutes: int) -> None:
    """Blocks until the person answers; raises api.TwirpError if they do not."""
    s = get_settings()
    async with lk_api() as lk:
        await lk.sip.create_sip_participant(
            api.CreateSIPParticipantRequest(
                sip_trunk_id=s.livekit_sip_trunk_id,
                sip_call_to=phone_e164,
                room_name=room_name,
                participant_identity="phone",
                participant_name="phone",
                wait_until_answered=True,
                ringing_timeout=timedelta(seconds=ring_timeout_s),
                max_call_duration=timedelta(minutes=max_minutes + 1),
            )
        )
