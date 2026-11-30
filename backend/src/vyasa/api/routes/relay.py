"""WhatsApp welcome relay, so a judge's `docker compose up` sends from Vyasa Ji's real number.

A fresh copy of the app has no linked WhatsApp number, and Varun wants judges to link nothing:
when they finish onboarding on their own machine, that copy (VYASA_WA_PROVIDER=relay) asks the
live server to send the welcome. The live server holds the linked number (Baileys) and sends it.

The key ships in the public repo, so it only keeps out casual noise. What makes the endpoint safe
to leave open is what it will do: send this server's own fixed welcome text (the caller supplies
a name and a time, never a message or a link), to a real number, at most a few times per number
and a fixed number of times per day.
"""

from __future__ import annotations

import hmac
import logging
import re
import time as clock
from collections import defaultdict, deque
from datetime import time

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.models import Language
from vyasa.security import InvalidPhone, is_demo_phone, mask_phone, normalize_phone
from vyasa.services.welcome import compose
from vyasa.wisdom.catalog import catalog
from vyasa.wisdom.opening import pick_daily_line

log = logging.getLogger(__name__)
router = APIRouter(prefix="/v1", tags=["relay"])

DAY = 24 * 3600


class _DayWindow:
    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float) -> bool:
        q = self.hits[key]
        while q and q[0] < now - DAY:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


_per_phone = _DayWindow()
_overall = _DayWindow()


class RelayWelcomeIn(BaseModel):
    phone: str = Field(max_length=24)
    name: str = Field(default="", max_length=60)
    call_time: time | None = None
    language: Language | None = None


def clean_name(raw: str) -> str:
    """Letters, spaces, apostrophes and hyphens only (no digits, dots, links), at most 40 characters."""
    name = re.sub(r"[^A-Za-zऀ-ॿ '-]", "", raw).strip()
    name = re.sub(r"\s+", " ", name)[:40].strip()
    return name or "ji"


@router.post("/relay/welcome", status_code=202)
async def relay_welcome(body: RelayWelcomeIn, x_relay_key: str | None = Header(default=None)) -> dict:
    s = get_settings()
    if whatsapp.relay() or not s.wa_relay_key:
        raise HTTPException(404, "not_a_relay")  # a relaying copy never relays onwards
    if not hmac.compare_digest((x_relay_key or "").encode(), s.wa_relay_key.encode()):
        raise HTTPException(401, "bad_relay_key")
    try:
        phone = normalize_phone(body.phone)
    except InvalidPhone as exc:
        raise HTTPException(422, "invalid_phone") from exc
    if is_demo_phone(phone):
        return {"status": "skipped"}
    now = clock.time()
    if not _per_phone.allow(phone, s.wa_relay_per_phone_per_day, now):
        raise HTTPException(429, "too_many_for_number")
    if not _overall.allow("all", s.wa_relay_per_day, now):
        raise HTTPException(429, "daily_limit")
    line = pick_daily_line(catalog(), None, False, set(), s.wisdom_include_unverified)
    text = compose(clean_name(body.name), body.call_time, None, line, from_app_link=False)
    try:
        await whatsapp.send_text(phone, text)
    except whatsapp.WhatsAppError as exc:
        log.warning("relay welcome to %s failed: %s", mask_phone(phone), exc)
        raise HTTPException(502, "send_failed") from exc
    log.info("relayed a welcome to %s", mask_phone(phone))
    return {"status": "sent"}
