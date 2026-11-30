"""Signing in with a WhatsApp number, no OTP and no QR.

Two ways in, both proving the person holds the number:
1. The person sends "Namaste Vyasa Ji <CODE>" to Vyasa Ji (the wa.me link on the signup screen).
2. The person types their number on the site; Vyasa Ji messages them a sign-in link. Tapping it,
   or simply replying on WhatsApp, signs them in. The page that asked keeps polling and continues
   by itself, even when the link is tapped on another device.

Path 2 messages a number that has not written first, which is what gets a linked (Baileys) number
flagged by WhatsApp, so it is rate-limited per number, per IP and overall.
"""

from __future__ import annotations

import logging
import time as _time
from collections import defaultdict, deque
from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.models import AuthSession, Blessing, CallChannel, LinkCode, User
from vyasa.security import hash_token, mask_phone, new_link_code, new_token
from vyasa.services import users

log = logging.getLogger(__name__)

DEFAULT_CALL_TIME = time(7, 0)
PHONE_COOLDOWN = timedelta(minutes=10)  # at most one sign-in message per number per 10 minutes
PER_IP_PER_HOUR = 10
OVERALL_PER_HOUR = 100


class SignInError(Exception):
    """str(e) is the API error code: not_on_whatsapp | too_soon | rate_limited | whatsapp_unavailable"""


class _Window:
    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float) -> bool:
        q = self.hits[key]
        while q and q[0] < now - 3600:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


_per_ip = _Window()
_overall = _Window()


async def verify_link(session: AsyncSession, link: LinkCode, phone_e164: str, now: datetime) -> User:
    """Bind a pending sign-in to the person who proved they hold `phone_e164`."""
    user, created = await users.get_or_create_by_phone(session, phone_e164)
    user.wa_last_inbound_at = user.wa_last_inbound_at or now
    if user.call_time is None:
        # Until they choose a time in onboarding: call the number at 7:00.
        user.call_time = DEFAULT_CALL_TIME
        user.call_channel = CallChannel.PHONE
        users.refresh_next_call(user, now)
    if created and link.referral_slug:
        ref = (await session.execute(select(Blessing.id).where(Blessing.slug == link.referral_slug))).scalar()
        user.referred_by_blessing_id = ref
    link.user_id = user.id
    link.verified_at = now
    return user


def joined_text(phone_e164: str) -> str:
    return (f"Jud gaye. {mask_phone(phone_e164)}\nIs number ko \"Vyasa Ji\" naam se save kar lijiye, "
            "taaki subah ki call pehchaan sakein. Ab app mein laut aaiye. 🙏")


async def open_new_account(
    session: AsyncSession, phone_e164: str, ref: str | None, client_ip: str, now: datetime
) -> tuple[User, str] | None:
    """Straight into onboarding, no message first, for a number with no onboarded account.
    Returns (user, session_token), or None when the number already has an onboarded account: that
    one must still be proven over WhatsApp (start_with_phone), or anyone could type a number and
    walk into someone else's memories."""
    existing = (await session.execute(select(User).where(User.phone_e164 == phone_e164))).scalar_one_or_none()
    if existing is not None and existing.onboarded_at is not None:
        return None
    t = _time.time()
    if not _per_ip.allow(client_ip, PER_IP_PER_HOUR, t) or not _overall.allow("all", OVERALL_PER_HOUR, t):
        raise SignInError("rate_limited")
    try:  # a typo or a landline would never get the welcome message or the calls
        if not await whatsapp.on_whatsapp(phone_e164):
            raise SignInError("not_on_whatsapp")
    except whatsapp.WhatsAppError:
        log.warning("WhatsApp check unavailable; opening the account anyway")
    user, created = await users.get_or_create_by_phone(session, phone_e164)
    if created and ref:
        user.referred_by_blessing_id = (
            await session.execute(select(Blessing.id).where(Blessing.slug == ref))
        ).scalar()
    token = new_token()
    session.add(AuthSession(user_id=user.id, token_hash=hash_token(token), last_seen_at=now))
    return user, token


async def start_with_phone(
    session: AsyncSession, phone_e164: str, ref: str | None, client_ip: str, now: datetime
) -> tuple[str, str, datetime]:
    """Message the number a sign-in link. Returns (code, poll_secret, expires_at)."""
    s = get_settings()
    recent = (
        await session.execute(
            select(func.count(LinkCode.id)).where(
                LinkCode.phone_e164 == phone_e164,
                LinkCode.expires_at > now + timedelta(minutes=s.link_code_ttl_minutes) - PHONE_COOLDOWN,
            )
        )
    ).scalar_one()
    if recent:
        raise SignInError("too_soon")
    t = _time.time()
    if not _per_ip.allow(client_ip, PER_IP_PER_HOUR, t) or not _overall.allow("all", OVERALL_PER_HOUR, t):
        raise SignInError("rate_limited")
    try:
        if not await whatsapp.on_whatsapp(phone_e164):
            raise SignInError("not_on_whatsapp")
    except whatsapp.WhatsAppError as exc:
        raise SignInError("whatsapp_unavailable") from exc

    code, secret, confirm = new_link_code(), new_token(), new_token()
    expires = now + timedelta(minutes=s.link_code_ttl_minutes)
    session.add(LinkCode(code=code, poll_secret_hash=hash_token(secret), referral_slug=ref,
                         expires_at=expires, phone_e164=phone_e164, confirm_token_hash=hash_token(confirm)))
    await session.flush()
    link = f"{s.public_base_url.rstrip('/')}/judiye/{confirm}"
    try:
        await whatsapp.send_text(
            phone_e164,
            "Namaste. Main Vyasa hoon. Aapne roz subah ki baatcheet ke liye apna number diya hai.\n\n"
            f"Judne ke liye yahan tap kijiye:\n{link}\n\n"
            "Ya bas is sandesh ka jawaab \"Haan\" likh kar bhej dijiye.\n"
            "Agar aapne yeh nahi maanga, to ise chhod dijiye. 🙏",
        )
    except whatsapp.WhatsAppError as exc:
        raise SignInError("whatsapp_unavailable") from exc
    return code, secret, expires


async def confirm(session: AsyncSession, token: str, now: datetime) -> tuple[User, str] | None:
    """The person tapped the link in the WhatsApp message. Signs in *this* device too."""
    link = (
        await session.execute(
            select(LinkCode).where(LinkCode.confirm_token_hash == hash_token(token), LinkCode.expires_at > now)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if link is None or link.phone_e164 is None:
        return None
    if link.verified_at is None:
        user = await verify_link(session, link, link.phone_e164, now)
        await whatsapp.send_text(link.phone_e164, joined_text(link.phone_e164))
    else:
        user = await session.get(User, link.user_id)
        if user is None:
            return None
    session_token = new_token()
    session.add(AuthSession(user_id=user.id, token_hash=hash_token(session_token), last_seen_at=now))
    return user, session_token


async def pending_for_phone(session: AsyncSession, phone_e164: str, now: datetime) -> LinkCode | None:
    """A sign-in message we sent this number that is still waiting (a reply on WhatsApp confirms it)."""
    return (
        await session.execute(
            select(LinkCode).where(LinkCode.phone_e164 == phone_e164, LinkCode.verified_at.is_(None),
                                   LinkCode.expires_at > now)
            .order_by(LinkCode.expires_at.desc()).limit(1).with_for_update()
        )
    ).scalar_one_or_none()
