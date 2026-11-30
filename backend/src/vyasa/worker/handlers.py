"""Job handlers. Each opens its own unit of work; external calls happen after the state change
they depend on is committed, so a crash never leaves a call ringing that the DB does not know of."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select

from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.integrations import livekit, push, speech, storage, whatsapp
from vyasa.llm.extraction import extract_call
from vyasa.models import (
    Blessing,
    Call,
    CallChannel,
    CallStatus,
    CallTurn,
    Gift,
    Memory,
    PendingVoiceNote,
    Reminder,
    ReminderStatus,
    User,
    UserStatus,
    WisdomEvent,
)
from vyasa.services import calls, inbound, messaging
from vyasa.services.blessings import share_url
from vyasa.services.jobs import handler
from vyasa.services.reminders import spoken_reminder

log = logging.getLogger(__name__)


def now() -> datetime:
    return datetime.now(UTC)


@handler("dispatch_call")
async def dispatch_call(p: dict) -> None:
    async with session_scope() as s:
        call = await calls.prepare_dispatch(s, p["call_id"], now())
        if call is None:
            return
        call_id, room, channel = call.id, call.room_name, call.channel
        user = await s.get(User, call.user_id)
        assert user is not None and room is not None
        push_token = user.push_token
        phone, name = user.phone_e164, user.display_name
        # The first morning nudge also says how to stop (the welcome no longer does).
        first_nudge = not (await s.execute(select(Call.id).where(
            Call.user_id == user.id, Call.end_reason == "whatsapp_nudge").limit(1))).first()
    settings = get_settings()
    if channel == CallChannel.PHONE and not settings.livekit_sip_trunk_id:
        # No way to ring: no app push token (web users) and no phone line. Invite them on WhatsApp
        # instead; tapping the link opens Home, where "Abhi baat kijiye" starts the call.
        link = f"{settings.public_base_url.rstrip('/')}/home"
        try:
            text = (f"Suprabhat {name or 'ji'}. Baat karne ka samay ho gaya. Jab fursat ho, yahan tap "
                    f"kijiye, main intezaar kar raha hoon:\n{link} 🙏")
            if first_nudge:
                text += "\n\nRoz ki baat nahi chahiye, to kabhi bhi \"BAND\" likh dijiye."
            await whatsapp.send_text(phone, text)
            reason = "whatsapp_nudge"
        except Exception:
            log.exception("WhatsApp nudge failed for call %s", call_id)
            reason = "nudge_failed"
        async with session_scope() as s:
            c = await s.get(Call, call_id, with_for_update=True)
            if c is not None and c.status == CallStatus.RINGING:
                c.status, c.end_reason, c.ended_at = CallStatus.CANCELLED, reason, now()
        return
    try:
        await livekit.open_call_room(call_id, room)  # agent joins; for PHONE it dials out itself
        if channel == CallChannel.APP and push_token:
            await push.send_incoming_call(push_token, call_id, settings.ring_timeout_s)
    except Exception:
        log.exception("dispatch failed for call %s", call_id)
        async with session_scope() as s:
            c = await s.get(Call, call_id, with_for_update=True)
            if c is not None and c.status == CallStatus.RINGING:
                c.status, c.end_reason, c.ended_at = CallStatus.FAILED, "dispatch_error", now()


@handler("post_call")
async def post_call(p: dict) -> None:
    async with session_scope() as s:
        call = await s.get(Call, p["call_id"], with_for_update=True)
        if call is None or call.summary is not None:
            return
        user = await s.get(User, call.user_id, with_for_update=True)
        assert user is not None
        turns = (
            await s.execute(select(CallTurn.speaker, CallTurn.text).where(CallTurn.call_id == call.id)
                            .order_by(CallTurn.id))
        ).all()
        if not turns:
            call.summary = {"thought": None, "evening_prompt": None, "reminders": [], "notice": None}
            return
        mems = (await s.execute(select(Memory.id, Memory.text).where(Memory.user_id == user.id))).all()
        local_now = now().astimezone(ZoneInfo(user.timezone))
        ex = await extract_call([(t.speaker, t.text) for t in turns], [(m.id, m.text) for m in mems],
                                user.language, local_now)
        if ex is None:
            call.summary = {"thought": None, "evening_prompt": None, "reminders": [], "notice": None}
            return
        followups = await calls.apply_extraction(s, call, user, ex, now())
        phone, uid, call_id = user.phone_e164, user.id, call.id

    if "confirm_stop" in followups:
        await whatsapp.send_text(phone, "Aapne kaha ki roz ki call band kar dein. Agar sach mein band karni "
                                        "hai, to \"BAND\" likh kar bhej dijiye. Kuch nahin badlega jab tak "
                                        "aap na kahein. 🙏")
    if "safety_alert" in followups:
        await ops_alert(f"Safety review needed: call {call_id}, user {uid} (crisis language detected).")


async def ops_alert(text: str) -> None:
    url = get_settings().ops_alert_webhook_url
    if not url:
        log.warning("ops alert (no webhook configured): %s", text)
        return
    async with httpx.AsyncClient(timeout=10) as http:
        await http.post(url, json={"text": text})


@handler("reminder")
async def send_reminder(p: dict) -> None:
    async with session_scope() as s:
        r = await s.get(Reminder, p["reminder_id"], with_for_update=True)
        if r is None or r.status != ReminderStatus.PENDING:
            return
        user = await s.get(User, r.user_id)
        assert user is not None
        script = spoken_reminder(r.text, r.due_at, user.timezone, user.display_name)
        await messaging.send_voice_note(s, user, script, now())
        r.status, r.sent_at = ReminderStatus.SENT, now()


@handler("blessing_to_sender")
async def blessing_to_sender(p: dict) -> None:
    async with session_scope() as s:
        b = await s.get(Blessing, p["blessing_id"])
        if b is None or b.audio_key is None:
            return
        user = await s.get(User, b.sender_user_id)
        assert user is not None
        ogg = await speech.to_ogg_opus(await storage.get(b.audio_key))
        caption = f"{b.recipient_name} ke liye aashirvaad. Aage bhejiye: {share_url(b.slug)}"
        await messaging.send_voice_note(s, user, b.text, now(), caption=caption, ogg=ogg)


@handler("gift_intro")
async def gift_intro(p: dict) -> None:
    settings = get_settings()
    async with session_scope() as s:
        gift = await s.get(Gift, p["gift_id"], with_for_update=True)
        if gift is None or gift.intro_sent_at is not None:
            return
        recipient = await s.get(User, gift.recipient_user_id)
        assert recipient is not None
        ogg, _ = await messaging.render_voice_note(gift.intro_text, recipient.language)
        if whatsapp.baileys():  # linked number: no template gate, the voice note goes straight out
            await whatsapp.send_voice_note(recipient.phone_e164, ogg)
            await whatsapp.send_text(recipient.phone_e164, gift.intro_text + " 🙏")
            gift.intro_sent_at = now()
            return
        key = f"notes/{recipient.id}/gift-{gift.id}.ogg"
        await storage.put(key, ogg, "audio/ogg")
        s.add(PendingVoiceNote(user_id=recipient.id, audio_key=key))  # plays when they tap "Suniye"
        giver = f"{gift.giver_relation_word} {gift.giver_name}" if gift.giver_relation_word else gift.giver_name
        await whatsapp.send_template(recipient.phone_e164, settings.wa_template_gift_intro,
                                     [recipient.display_name or "ji", giver])
        gift.intro_sent_at = now()


@handler("gift_first_call")
async def gift_first_call(p: dict) -> None:
    async with session_scope() as s:
        gift = await s.get(Gift, p["gift_id"], with_for_update=True)
        if gift is None or gift.first_call_notified_at is not None:
            return
        recipient = await s.get(User, gift.recipient_user_id)
        assert recipient is not None
        # Only the fact of the call. Never content: "Unki baatein sirf unki rahengi."
        await whatsapp.send_template(gift.giver_phone_e164, get_settings().wa_template_gift_first_call,
                                     [gift.giver_name, recipient.display_name or gift.relation])
        gift.first_call_notified_at = now()


@handler("welcome_whatsapp")
async def welcome_whatsapp(p: dict) -> None:
    from vyasa.services import welcome

    async with session_scope() as s:
        user = await s.get(User, p["user_id"])
        if user is None or user.status != UserStatus.ACTIVE:
            return
        await welcome.send_welcome(s, user)


@handler("ops_alert")
async def ops_alert_job(p: dict) -> None:
    await ops_alert(p["text"])


@handler("wisdom_l2")
async def wisdom_l2(p: dict) -> None:
    """The L2 voice note: a personal katha within 24 h of the call (wisdom repository, INDEX.md)."""
    from vyasa.services import wisdom as wisdom_svc

    async with session_scope() as s:
        event = await s.get(WisdomEvent, p["event_id"], with_for_update=True)
        if event is None or event.l2_sent_at is not None:
            return
        user = await s.get(User, event.user_id)
        if user is None or user.status != UserStatus.ACTIVE:
            return
        memory = await wisdom_svc.load_memory(s, user, now())
        composed = await wisdom_svc.compose_l2(event, user, memory.faith, memory.recent_ids)
        if composed is None:
            return
        script, katha_id = composed
        await messaging.send_voice_note(s, user, script, now())
        event.l2_sent_at, event.katha_id = now(), katha_id


@handler("wa_inbound")
async def wa_inbound(p: dict) -> None:
    async with session_scope() as s:
        await inbound.handle(s, whatsapp.Inbound(**p), now())


@handler("delete_user_data")
async def delete_user_data(p: dict) -> None:
    """Hard delete on request (DPDP right to erasure). Cascades remove calls, transcripts,
    memories, reminders, blessings and sessions."""
    async with session_scope() as s:
        user = await s.get(User, p["user_id"])
        if user is not None:
            await s.delete(user)
