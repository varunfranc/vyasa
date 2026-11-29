from __future__ import annotations

import hmac
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.models import AuthSession, User, UserStatus
from vyasa.security import hash_token


async def db() -> AsyncIterator[AsyncSession]:
    async with session_scope() as s:
        yield s


def utcnow() -> datetime:
    return datetime.now(UTC)


async def current_user(
    authorization: str | None = Header(default=None), session: AsyncSession = Depends(db)
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing token")
    token_hash = hash_token(authorization[7:].strip())
    row = (
        await session.execute(
            select(AuthSession, User)
            .join(User, User.id == AuthSession.user_id)
            .where(AuthSession.token_hash == token_hash, AuthSession.revoked_at.is_(None))
        )
    ).first()
    if row is None or row.User.status == UserStatus.DELETED:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
    row.AuthSession.last_seen_at = utcnow()
    return row.User


def internal_auth(authorization: str | None = Header(default=None)) -> None:
    expected = get_settings().internal_api_token
    given = (authorization or "").removeprefix("Bearer ").strip()
    if not expected or not hmac.compare_digest(expected, given):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "forbidden")
