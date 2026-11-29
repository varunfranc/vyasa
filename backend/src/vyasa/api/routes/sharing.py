"""Blessings (aashirvaad) and gifts: the two growth loops on the mockups."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import current_user, db, utcnow
from vyasa.api.schemas import BlessingIn, BlessingOut, GiftIn, GiftOut, PublicBlessingOut
from vyasa.config import get_settings
from vyasa.integrations import storage
from vyasa.models import Gift, User
from vyasa.security import InvalidPhone, normalize_phone
from vyasa.services import blessings, gifts

router = APIRouter(prefix="/v1", tags=["sharing"])


@router.post("/blessings", response_model=BlessingOut)
async def create_blessing(body: BlessingIn, user: User = Depends(current_user),
                          session: AsyncSession = Depends(db)) -> BlessingOut:
    """"Aashirvaad bhejiye": Claude writes it, Sarvam speaks it, WhatsApp delivers it to the sender
    to forward along with the landing link."""
    b = await blessings.create_blessing(session, user, body.recipient_name, body.occasion, body.note, utcnow())
    assert b.audio_key is not None
    return BlessingOut(slug=b.slug, text=b.text, audio_url=storage.presigned_url(b.audio_key),
                       audio_seconds=b.audio_seconds, share_url=blessings.share_url(b.slug))


@router.get("/public/blessings/{slug}", response_model=PublicBlessingOut)
async def public_blessing(slug: str, session: AsyncSession = Depends(db)) -> PublicBlessingOut:
    """Unauthenticated: the forwarded-blessing landing page."""
    b = await blessings.public_view(session, slug)
    if b is None or b.audio_key is None:
        raise HTTPException(404, "not found")
    return PublicBlessingOut(
        sender_name=b.sender_name, recipient_name=b.recipient_name, occasion=b.occasion, text=b.text,
        language=b.language, audio_url=storage.presigned_url(b.audio_key, expires_s=6 * 3600),
        audio_seconds=b.audio_seconds, trial_days=get_settings().trial_days,
    )


MEDIA_TYPES = {".mp3": "audio/mpeg", ".ogg": "audio/ogg"}


@router.get("/media/{key:path}", include_in_schema=False)
async def media(key: str, exp: int, sig: str) -> Response:
    """Local storage backend: serves blessing audio and notes behind an expiring signed link."""
    if not storage.verify(key, exp, sig):
        raise HTTPException(403, "link expired")
    media_type = MEDIA_TYPES.get(key[key.rfind("."):], "application/octet-stream")
    headers = {"Cache-Control": "private, max-age=3600"}
    local = storage.local_path(key)
    if local is not None:
        # FileResponse answers Range requests with 206: Safari will not play audio without it.
        if not local.is_file():
            raise HTTPException(404, "not found")
        return FileResponse(local, media_type=media_type, headers=headers)
    try:
        data = await storage.get(key)
    except storage.StorageError as exc:
        raise HTTPException(404, "not found") from exc
    return Response(data, media_type=media_type, headers=headers)


@router.post("/gifts", response_model=GiftOut)
async def create_gift(body: GiftIn, user: User = Depends(current_user),
                      session: AsyncSession = Depends(db)) -> GiftOut:
    """The giver signs in with WhatsApp first: their number is verified, and it is where we tell
    them the first call happened. This also stops the endpoint being used to message strangers."""
    now = utcnow()
    sent_today = (
        await session.execute(
            select(func.count(Gift.id)).where(Gift.giver_user_id == user.id, Gift.created_at > now - timedelta(days=1))
        )
    ).scalar_one()
    if sent_today >= get_settings().gifts_per_day:
        raise HTTPException(429, "too many gifts today")
    try:
        recipient_phone = normalize_phone(body.recipient_phone)
    except InvalidPhone as exc:
        raise HTTPException(422, "invalid recipient phone") from exc
    try:
        gift = await gifts.create_gift(
            session, giver_user=user, giver_name=body.giver_name, giver_phone_e164=user.phone_e164,
            giver_relation_word=body.giver_relation_word, recipient_name=body.recipient_name,
            recipient_phone_e164=recipient_phone, relation=body.relation, consent=body.consent, now=now,
        )
    except gifts.GiftError as exc:
        raise HTTPException(422, str(exc)) from exc
    return GiftOut(gift_id=gift.id, intro_text=gift.intro_text)
