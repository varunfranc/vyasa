from __future__ import annotations

import base64
import hmac
from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import db, internal_auth
from vyasa.api.schemas import FestivalIn
from vyasa.config import get_settings
from vyasa.integrations import storage, whatsapp
from vyasa.models import Festival
from vyasa.services import inbound, jobs

router = APIRouter(tags=["webhooks"])


@router.get("/v1/webhooks/whatsapp")
async def wa_verify(
    mode: str = Query(alias="hub.mode"), token: str = Query(alias="hub.verify_token"),
    challenge: str = Query(alias="hub.challenge"),
) -> Response:
    if mode == "subscribe" and token and token == get_settings().wa_verify_token:
        return Response(challenge, media_type="text/plain")
    raise HTTPException(403, "forbidden")


@router.post("/v1/webhooks/whatsapp")
async def wa_receive(request: Request, session: AsyncSession = Depends(db)) -> dict:
    raw = await request.body()
    if not whatsapp.verify_signature(raw, request.headers.get("x-hub-signature-256")):
        raise HTTPException(401, "bad signature")
    queued = await inbound.enqueue_from_webhook(session, await request.json())
    return {"queued": queued}


class BaileysInbound(BaseModel):
    message_id: str
    from_e164: str
    kind: str  # text | audio | other
    text: str | None = None
    audio_b64: str | None = None
    mime: str | None = None


@router.post("/v1/webhooks/baileys", include_in_schema=False)
async def baileys_receive(body: BaileysInbound, x_sidecar_token: str = Header(default=""),
                          session: AsyncSession = Depends(db)) -> dict:
    """Inbound messages from the whatsapp/ sidecar (Hooly's linked number)."""
    expected = get_settings().wa_sidecar_token
    if not expected or not hmac.compare_digest(expected, x_sidecar_token):
        raise HTTPException(401, "bad token")
    media_id = None
    if body.kind == "audio" and body.audio_b64:
        key = f"tmp/wa/{body.message_id}.ogg"  # tmp/ expires after a day
        await storage.put(key, base64.b64decode(body.audio_b64), body.mime or "audio/ogg")
        media_id = f"s3:{key}"
    msg = whatsapp.Inbound(body.message_id, body.from_e164, body.kind, text=body.text, media_id=media_id)
    await jobs.enqueue(session, "wa_inbound", msg.__dict__, dedupe_key=f"wa_in:{msg.message_id}")
    return {"queued": 1}


@router.put("/internal/festivals", dependencies=[Depends(internal_auth)])
async def upsert_festivals(items: list[FestivalIn], session: AsyncSession = Depends(db)) -> dict:
    """Festival dates are curated by the team (they vary by region and panchang tradition)."""
    for f in items:
        stmt = insert(Festival).values(on_date=date.fromisoformat(f.on_date), name=f.name,
                                       blessing_nudge=f.blessing_nudge)
        await session.execute(stmt.on_conflict_do_update(
            index_elements=["on_date"], set_={"name": f.name, "blessing_nudge": f.blessing_nudge}))
    return {"upserted": len(items)}
