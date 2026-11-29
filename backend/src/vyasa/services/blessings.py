from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.integrations import speech, storage
from vyasa.llm.blessing import write_blessing
from vyasa.models import Blessing, User
from vyasa.security import new_slug
from vyasa.services import jobs


def first_name(display_name: str | None) -> str:
    return (display_name or "Aapke apne").strip()


async def create_blessing(
    session: AsyncSession, user: User, recipient_name: str, occasion: str | None, extra: str | None,
    now: datetime, send_to_sender: bool = True,
) -> Blessing:
    sender = first_name(user.display_name)
    text = await write_blessing(sender, recipient_name.strip(), occasion, user.language, extra)
    mp3 = await speech.synthesize_mp3(text, user.language)
    slug = new_slug()
    key = f"blessings/{slug}.mp3"
    await storage.put(key, mp3, "audio/mpeg")
    blessing = Blessing(
        slug=slug, sender_user_id=user.id, sender_name=sender, recipient_name=recipient_name.strip()[:80],
        occasion=occasion, language=user.language, text=text, audio_key=key,
        audio_seconds=await speech.audio_seconds(mp3),
    )
    session.add(blessing)
    await session.flush()
    if send_to_sender:
        # The person forwards it themselves: the note plus the landing link.
        await jobs.enqueue(session, "blessing_to_sender", {"blessing_id": blessing.id})
    return blessing


def share_url(slug: str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/b/{slug}"


async def public_view(session: AsyncSession, slug: str) -> Blessing | None:
    b = (await session.execute(select(Blessing).where(Blessing.slug == slug))).scalar_one_or_none()
    if b is not None:
        await session.execute(update(Blessing).where(Blessing.id == b.id).values(plays=Blessing.plays + 1))
    return b
