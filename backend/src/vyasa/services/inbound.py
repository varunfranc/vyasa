"""Inbound WhatsApp messages (processed as jobs so the webhook can return 200 immediately)."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.integrations import speech, whatsapp
from vyasa.llm import chat
from vyasa.models import LinkCode, Memory, ProcessedWebhook, User, UserStatus
from vyasa.security import scrub_sensitive
from vyasa.services import blessings, jobs, messaging, signin, users
from vyasa.services.reminders import add_reminder

log = logging.getLogger(__name__)

CODE_RE = re.compile(r"\b([2-9A-HJKMNP-Z]{6})\b")
STOP_WORDS = {"stop", "band", "band karo", "band kijiye", "बंद"}
START_WORDS = {"start", "shuru", "shuru karo", "शुरू"}


async def already_processed(session: AsyncSession, message_id: str) -> bool:
    inserted = (
        await session.execute(
            insert(ProcessedWebhook).values(external_id=f"wa:{message_id}")
            .on_conflict_do_nothing().returning(ProcessedWebhook.external_id)
        )
    ).scalar_one_or_none()
    return inserted is None


async def _bind_link_code(session: AsyncSession, msg: whatsapp.Inbound, now: datetime) -> bool:
    candidates = CODE_RE.findall((msg.text or "").upper())
    if not candidates:
        return False
    link = (
        await session.execute(
            select(LinkCode).where(LinkCode.code.in_(candidates), LinkCode.verified_at.is_(None),
                                   LinkCode.expires_at > now).limit(1).with_for_update()
        )
    ).scalar_one_or_none()
    if link is None:
        return False
    user = await signin.verify_link(session, link, msg.from_e164, now)
    user.wa_last_inbound_at = now
    await whatsapp.send_text(msg.from_e164, signin.joined_text(msg.from_e164))
    return True


async def _confirm_pending_phone(session: AsyncSession, msg: whatsapp.Inbound, now: datetime) -> bool:
    """We messaged this number a sign-in link; any reply from it ("Haan") proves it is theirs."""
    link = await signin.pending_for_phone(session, msg.from_e164, now)
    if link is None:
        return False
    user = await signin.verify_link(session, link, msg.from_e164, now)
    user.wa_last_inbound_at = now
    await whatsapp.send_text(msg.from_e164, signin.joined_text(msg.from_e164))
    return True


def _keyword(text: str | None) -> str:
    return (text or "").strip().lower().rstrip(".!।")


async def handle(session: AsyncSession, msg: whatsapp.Inbound, now: datetime) -> None:
    if await already_processed(session, msg.message_id):
        return
    if msg.kind == "text" and await _bind_link_code(session, msg, now):
        return
    if await _confirm_pending_phone(session, msg, now):
        return

    user = (await session.execute(select(User).where(User.phone_e164 == msg.from_e164))).scalar_one_or_none()
    if user is None or user.status == UserStatus.DELETED:
        await whatsapp.send_text(
            msg.from_e164,
            "Namaste. Main Vyasa hoon. Roz subah paanch minute ki baatcheet ke liye yahan se judiye: "
            f"{get_settings().public_base_url.rstrip('/')} 🙏",
        )
        return

    user.wa_last_inbound_at = now
    if user.status == UserStatus.INVITED:
        user.status = UserStatus.ACTIVE  # a gifted parent replied: they are in
    delivered = await messaging.deliver_pending(session, user, now)
    if msg.kind == "button" and delivered:
        return  # the "Suniye" tap: the note itself is the answer

    word = _keyword(msg.text)
    if word in STOP_WORDS:
        user.status = UserStatus.PAUSED
        users.refresh_next_call(user, now)
        await whatsapp.send_text(user.phone_e164, "Theek hai. Roz ki call band kar di hai. Jab mann ho, "
                                 "\"SHURU\" likh dijiyega. Dhanyavaad. 🙏")
        return
    if word in START_WORDS:
        user.status = UserStatus.ACTIVE
        users.refresh_next_call(user, now)
        await whatsapp.send_text(user.phone_e164, "Bahut achha. Kal subah phir milte hain. 🙏")
        return

    text = msg.text
    if msg.kind == "audio" and msg.media_id:
        audio, mime = await whatsapp.download_media(msg.media_id)
        text = await speech.transcribe(audio, mime, user.language)
    if not text:
        return
    text = scrub_sensitive(text)

    ctx = await users.build_context(session, user, now)
    tools = _tools(session, user, now)
    result = await chat.reply(ctx, [{"role": "user", "content": text}], tools)
    if not result.text:
        return
    if msg.kind == "audio":
        await messaging.send_voice_note(session, user, result.text, now)
    else:
        await whatsapp.send_text(user.phone_e164, result.text)


def _tools(session: AsyncSession, user: User, now: datetime) -> dict[str, chat.ToolFn]:
    async def set_reminder(args: dict) -> str:
        r = add_reminder(session, user, args["text"], args["due_local"], args.get("remind_local"), now, "whatsapp")
        if r is None:
            return json.dumps({"ok": False, "reason": "time already passed or unclear"})
        await session.flush()
        return json.dumps({"ok": True, "remind_at": r.remind_at.isoformat()})

    async def send_blessing(args: dict) -> str:
        b = await blessings.create_blessing(session, user, args["recipient_name"], args.get("occasion"), None, now)
        return json.dumps({"ok": True, "text": b.text, "note": "The voice note is on its way for them to forward."})

    async def forget(args: dict) -> str:
        words = [w for w in re.findall(r"\w+", args["about"].lower()) if len(w) >= 4]
        rows = (await session.execute(select(Memory).where(Memory.user_id == user.id))).scalars().all()
        gone = [m for m in rows if words and any(w in m.text.lower() for w in words)]
        for m in gone:
            await session.delete(m)
        return json.dumps({"ok": True, "forgotten": len(gone)})

    return {"set_reminder": set_reminder, "send_blessing": send_blessing, "forget": forget}


async def enqueue_from_webhook(session: AsyncSession, payload: dict) -> int:
    msgs = whatsapp.parse_webhook(payload)
    for m in msgs:
        await jobs.enqueue(session, "wa_inbound", m.__dict__, dedupe_key=f"wa_in:{m.message_id}")
    return len(msgs)
