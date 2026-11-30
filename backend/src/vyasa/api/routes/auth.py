"""Signup with WhatsApp: "Koi password nahi, koi OTP nahi". Either the person sends a prefilled
message from their own WhatsApp (/start), or they type their number and Vyasa Ji messages them a
tap-to-join link (/phone). Both prove they hold the number. See services/signin.py."""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.api.deps import current_user, db, utcnow
from vyasa.api.routes.sharing import client_ip
from vyasa.api.schemas import AuthPollIn, AuthPollOut, AuthStartIn, AuthStartOut
from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.models import AuthSession, LinkCode, User
from vyasa.security import InvalidPhone, hash_token, mask_phone, new_link_code, new_token, normalize_phone
from vyasa.services import demo, signin

router = APIRouter(prefix="/v1/auth", tags=["auth"])

PHONE_ERRORS = {"not_on_whatsapp": 422, "too_soon": 429, "rate_limited": 429, "whatsapp_unavailable": 503}


class PhoneStartIn(BaseModel):
    phone: str = Field(min_length=6, max_length=20)
    ref: str | None = None  # blessing slug when arriving from a forwarded blessing
    # true: a new number goes straight to onboarding (status "verified"). false (older clients):
    # always the tap-to-join message (status "pending"), as before.
    instant: bool = False


class PhoneStartOut(BaseModel):
    """status "verified": a new number, signed in now (token) -> go to onboarding.
    status "pending": the number already has an account; Vyasa Ji messaged a tap-to-join link ->
    poll /v1/auth/poll with code + poll_secret, exactly as for /start."""

    status: str
    phone_masked: str
    token: str | None = None
    needs_onboarding: bool | None = None
    vyas_ji_number: str | None = None
    code: str | None = None
    poll_secret: str | None = None
    expires_at: str | None = None


class ConfirmIn(BaseModel):
    token: str = Field(min_length=20, max_length=100)


@router.post("/phone", response_model=PhoneStartOut)
async def start_with_phone(body: PhoneStartIn, request: Request,
                           session: AsyncSession = Depends(db)) -> PhoneStartOut:
    """The person types their number; Vyasa Ji messages them a tap-to-join link on WhatsApp.
    Errors: 422 invalid_phone | not_on_whatsapp, 429 too_soon | rate_limited, 503 whatsapp_unavailable."""
    try:
        phone = normalize_phone(body.phone)
    except InvalidPhone as exc:
        raise HTTPException(422, "invalid_phone") from exc
    try:
        opened = (await signin.open_new_account(session, phone, body.ref, client_ip(request), utcnow())
                  if body.instant else None)
        if opened is not None:  # new number: straight into onboarding, the welcome comes after it
            user, token = opened
            return PhoneStartOut(status="verified", token=token, needs_onboarding=user.onboarded_at is None,
                                 vyas_ji_number=(await business_number()) or None, phone_masked=mask_phone(phone))
        code, secret, expires = await signin.start_with_phone(session, phone, body.ref, client_ip(request), utcnow())
    except signin.SignInError as exc:
        raise HTTPException(PHONE_ERRORS.get(str(exc), 400), str(exc)) from exc
    return PhoneStartOut(status="pending", code=code, poll_secret=secret, expires_at=expires.isoformat(),
                         phone_masked=mask_phone(phone))


@router.post("/confirm", response_model=AuthPollOut)
async def confirm(body: ConfirmIn, session: AsyncSession = Depends(db)) -> AuthPollOut:
    """Called by the page the WhatsApp link opens (/judiye/<token>). Signs in this device; the page
    that asked for the message picks the sign-in up through /poll on its own."""
    result = await signin.confirm(session, body.token, utcnow())
    if result is None:
        raise HTTPException(404, "link expired")
    user, token = result
    return AuthPollOut(status="verified", token=token, phone_masked=mask_phone(user.phone_e164),
                       vyas_ji_number=(await business_number()) or None,
                       needs_onboarding=user.onboarded_at is None)


async def business_number() -> str:
    """Vyasa Ji's WhatsApp number in E.164. The configured one wins; otherwise, on Baileys, the number
    actually linked in the sidecar, so a missing setting can't produce a wa.me link to nobody."""
    s = get_settings()
    if s.wa_business_number:
        return s.wa_business_number
    if whatsapp.baileys():
        return (await whatsapp.sidecar_status()).get("number") or ""
    return ""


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
    number = (await business_number()).lstrip("+")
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
                       vyas_ji_number=(await business_number()) or None,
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
                       vyas_ji_number=(await business_number()) or None, needs_onboarding=True)


@router.post("/logout", status_code=204)
async def logout(
    authorization: str = Header(), user: User = Depends(current_user), session: AsyncSession = Depends(db)
) -> None:
    await session.execute(
        update(AuthSession).where(AuthSession.token_hash == hash_token(authorization[7:].strip()))
        .values(revoked_at=utcnow())
    )
