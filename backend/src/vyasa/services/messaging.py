"""Outbound WhatsApp in Vyasa Ji's voice, respecting the 24-hour service window."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.integrations import speech, storage, whatsapp
from vyasa.models import Language, PendingVoiceNote, User

log = logging.getLogger(__name__)

# Leave a margin: a note composed at 23h59m must not be sent after the window closes.
WINDOW = timedelta(hours=23, minutes=30)


def window_open(user: User, now: datetime) -> bool:
    if whatsapp.baileys():
        return True  # a linked number has no service window
    return user.wa_last_inbound_at is not None and now - user.wa_last_inbound_at < WINDOW


async def render_voice_note(text: str, language: Language) -> tuple[bytes, float | None]:
    mp3 = await speech.synthesize_mp3(text, language)
    return await speech.to_ogg_opus(mp3), await speech.audio_seconds(mp3)


async def send_voice_note(session: AsyncSession, user: User, text: str, now: datetime,
                          caption: str | None = None, ogg: bytes | None = None) -> None:
    """Speak `text` to the person on WhatsApp. If the window is closed, queue the note and send
    the approved "Vyasa Ji ka sandesh aaya hai" template; the reply delivers it."""
    if ogg is None:
        ogg, _ = await render_voice_note(text, user.language)
    if window_open(user, now):
        await whatsapp.send_voice_note(user.phone_e164, ogg)
        if caption:
            await whatsapp.send_text(user.phone_e164, caption)
        return
    key = f"notes/{user.id}/{uuid.uuid4().hex}.ogg"
    await storage.put(key, ogg, "audio/ogg")
    session.add(PendingVoiceNote(user_id=user.id, audio_key=key, caption=caption))
    await whatsapp.send_template(
        user.phone_e164, get_settings().wa_template_voice_note, [user.display_name or "ji"]
    )


async def deliver_pending(session: AsyncSession, user: User, now: datetime) -> int:
    notes = (
        await session.execute(
            select(PendingVoiceNote)
            .where(PendingVoiceNote.user_id == user.id, PendingVoiceNote.delivered_at.is_(None),
                   PendingVoiceNote.created_at > now - timedelta(days=7))
            .order_by(PendingVoiceNote.created_at)
            .with_for_update(skip_locked=True)
        )
    ).scalars().all()
    for note in notes:
        ogg = await storage.get(note.audio_key)
        await whatsapp.send_voice_note(user.phone_e164, ogg)
        if note.caption:
            await whatsapp.send_text(user.phone_e164, note.caption)
        note.delivered_at = now
    return len(notes)
