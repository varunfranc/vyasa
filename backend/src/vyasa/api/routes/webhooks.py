from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import db, internal_auth
from vyasa.api.schemas import FestivalIn
from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.models import Festival
from vyasa.services import inbound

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


@router.put("/internal/festivals", dependencies=[Depends(internal_auth)])
async def upsert_festivals(items: list[FestivalIn], session: AsyncSession = Depends(db)) -> dict:
    """Festival dates are curated by the team (they vary by region and panchang tradition)."""
    for f in items:
        stmt = insert(Festival).values(on_date=date.fromisoformat(f.on_date), name=f.name,
                                       blessing_nudge=f.blessing_nudge)
        await session.execute(stmt.on_conflict_do_update(
            index_elements=["on_date"], set_={"name": f.name, "blessing_nudge": f.blessing_nudge}))
    return {"upserted": len(items)}
