"""Signup with WhatsApp: "Koi password nahi, koi OTP nahi". The person sends a prefilled message
from their own WhatsApp; receiving it proves they hold the number."""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import current_user, db, utcnow
from vyasa.api.schemas import AuthPollIn, AuthPollOut, AuthStartIn, AuthStartOut
from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.models import AuthSession, LinkCode, User
from vyasa.security import hash_token, mask_phone, new_link_code, new_token
from vyasa.services import demo

router = APIRouter(prefix="/v1/auth", tags=["auth"])


@router.post("/start", response_model=AuthStartOut)
async def start(body: AuthStartIn, session: AsyncSession = Depends(db)) -> AuthStartOut:
    s = get_settings()
    secret = new_token()
    expires = utcnow() + timedelta(minutes=s.link_code_ttl_minutes)
    for _ in range(5):  # retry on the rare code collision
        code = new_link_code()
        exists = (await session.execute(select(LinkCode.id).where(LinkCode.code == code))).first()
        if not exists:
            break
    session.add(LinkCode(code=code, poll_secret_hash=hash_token(secret), referral_slug=body.ref, expires_at=expires))
    text = quote(f"Namaste Vyasa Ji {code}")
    number = s.wa_business_number.lstrip("+")
    return AuthStartOut(code=code, poll_secret=secret, wa_link=f"https://wa.me/{number}?text={text}",
                        expires_at=expires)


@router.post("/poll", response_model=AuthPollOut)
async def poll(body: AuthPollIn, session: AsyncSession = Depends(db)) -> AuthPollOut:
    link = (
        await session.execute(
            select(LinkCode).where(LinkCode.code == body.code.upper(),
                                   LinkCode.poll_secret_hash == hash_token(body.poll_secret)).with_for_update()
        )
    ).scalar_one_or_none()
    now = utcnow()
    if link is None or (link.verified_at is None and link.expires_at < now) or link.consumed_at is not None:
        return AuthPollOut(status="expired")
    if link.verified_at is None or link.user_id is None:
        return AuthPollOut(status="pending")
    user = await session.get(User, link.user_id)
    assert user is not None
    token = new_token()
    session.add(AuthSession(user_id=user.id, token_hash=hash_token(token), last_seen_at=now))
    link.consumed_at = now
    return AuthPollOut(status="verified", token=token, phone_masked=mask_phone(user.phone_e164),
                       vyas_ji_number=get_settings().wa_business_number,
                       needs_onboarding=user.onboarded_at is None)


@router.post("/demo", response_model=AuthPollOut)
async def demo_login(session: AsyncSession = Depends(db)) -> AuthPollOut:
    """Judges' path: no WhatsApp linked means the real signup cannot finish. Signs into a fresh,
    seeded demo user (+999 number: nothing is ever sent to it). Available only while WhatsApp is
    not linked, or with VYASA_DEMO_LOGIN=1."""
    s = get_settings()
    if whatsapp.baileys():
        linked = bool((await whatsapp.sidecar_status()).get("connected"))
    else:
        linked = bool(s.wa_access_token)
    if not s.demo_login and linked:
        raise HTTPException(404, "not found")
    try:
        user, token = await demo.create_demo_user(session, utcnow())
    except demo.DemoLimit as exc:
        raise HTTPException(429, "too many demo logins, try again later") from exc
    return AuthPollOut(status="verified", token=token, phone_masked="Demo",
                       vyas_ji_number=s.wa_business_number or None, needs_onboarding=True)


@router.post("/logout", status_code=204)
async def logout(
    authorization: str = Header(), user: User = Depends(current_user), session: AsyncSession = Depends(db)
) -> None:
    await session.execute(
        update(AuthSession).where(AuthSession.token_hash == hash_token(authorization[7:].strip()))
        .values(revoked_at=utcnow())
    )
