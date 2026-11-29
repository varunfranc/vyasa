"""A small durable job queue on Postgres. Workers claim with FOR UPDATE SKIP LOCKED, so any number
of worker tasks can run without double-processing. Failed jobs back off exponentially and go to
`dead` after max_attempts."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.db import session_scope
from vyasa.models import Job, JobStatus

log = logging.getLogger(__name__)

Handler = Callable[[dict[str, Any]], Awaitable[None]]
HANDLERS: dict[str, Handler] = {}
LEASE = timedelta(minutes=5)


def handler(kind: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        HANDLERS[kind] = fn
        return fn

    return register


async def enqueue(
    session: AsyncSession,
    kind: str,
    payload: dict[str, Any],
    run_at: datetime | None = None,
    dedupe_key: str | None = None,
    max_attempts: int = 5,
) -> None:
    values: dict[str, Any] = {"kind": kind, "payload": payload, "max_attempts": max_attempts}
    if run_at is not None:
        values["run_at"] = run_at
    if dedupe_key is not None:
        values["dedupe_key"] = dedupe_key
    stmt = insert(Job).values(**values)
    if dedupe_key is not None:
        stmt = stmt.on_conflict_do_nothing(index_elements=["dedupe_key"])
    await session.execute(stmt)


async def claim(now: datetime, limit: int = 10) -> list[tuple[int, str, dict[str, Any], int]]:
    async with session_scope() as s:
        rows = (
            await s.execute(
                select(Job)
                .where(
                    ((Job.status == JobStatus.QUEUED) & (Job.run_at <= now))
                    | ((Job.status == JobStatus.RUNNING) & (Job.locked_until < now))  # crashed worker
                )
                .order_by(Job.run_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
        ).scalars().all()
        for job in rows:
            job.status = JobStatus.RUNNING
            job.locked_until = now + LEASE
            job.attempts += 1
        return [(j.id, j.kind, dict(j.payload), j.attempts) for j in rows]


async def finish(job_id: int) -> None:
    async with session_scope() as s:
        await s.execute(
            update(Job).where(Job.id == job_id).values(status=JobStatus.DONE, locked_until=None, last_error=None)
        )


async def fail(job_id: int, error: str, now: datetime) -> None:
    async with session_scope() as s:
        job = await s.get(Job, job_id, with_for_update=True)
        if job is None:
            return
        job.last_error = error[:2000]
        job.locked_until = None
        if job.attempts >= job.max_attempts:
            job.status = JobStatus.DEAD
            log.error("job %s (%s) is dead: %s", job.id, job.kind, error)
        else:
            job.status = JobStatus.QUEUED
            job.run_at = now + timedelta(seconds=min(30 * 2 ** (job.attempts - 1), 3600))


async def run_one(job_id: int, kind: str, payload: dict[str, Any], now: datetime) -> bool:
    fn = HANDLERS.get(kind)
    if fn is None:
        await fail(job_id, f"no handler for {kind}", now)
        return False
    try:
        await fn(payload)
    except Exception as exc:
        log.exception("job %s (%s) failed", job_id, kind)
        await fail(job_id, f"{type(exc).__name__}: {exc}", now)
        return False
    await finish(job_id)
    return True
