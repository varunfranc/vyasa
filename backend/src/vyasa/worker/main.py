"""Background worker: a scheduler tick plus job consumers, all in one process. Run several replicas
freely: every claim uses SKIP LOCKED."""

from __future__ import annotations

import asyncio
import logging
import signal
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.integrations import storage
from vyasa.models import CallTurn, Job, JobStatus, LinkCode, ProcessedWebhook, Reminder, ReminderStatus, User
from vyasa.security import DEMO_PREFIX
from vyasa.services import calls, jobs
from vyasa.worker import handlers  # noqa: F401  (registers job handlers)

log = logging.getLogger("vyasa.worker")
TICK_S = 20
CONSUMERS = 8


def utcnow() -> datetime:
    return datetime.now(UTC)


async def queue_due_reminders(now: datetime) -> int:
    async with session_scope() as s:
        due = (
            await s.execute(
                select(Reminder)
                .where(Reminder.status == ReminderStatus.PENDING, Reminder.remind_at <= now)
                .order_by(Reminder.remind_at)
                .limit(200)
                .with_for_update(skip_locked=True)
            )
        ).scalars().all()
        for r in due:
            if r.due_at < now - timedelta(hours=1):
                r.status = ReminderStatus.FAILED  # too late to be useful; never send stale nudges
                continue
            await jobs.enqueue(s, "reminder", {"reminder_id": r.id}, dedupe_key=f"reminder:{r.id}", max_attempts=3)
        return len(due)


async def purge(now: datetime) -> None:
    s_ = get_settings()
    async with session_scope() as s:
        await s.execute(delete(CallTurn).where(CallTurn.created_at < now - timedelta(days=s_.transcript_retention_days)))
        await s.execute(delete(LinkCode).where(LinkCode.expires_at < now - timedelta(days=1)))
        await s.execute(delete(ProcessedWebhook).where(ProcessedWebhook.created_at < now - timedelta(days=7)))
        await s.execute(delete(Job).where(Job.status == JobStatus.DONE, Job.created_at < now - timedelta(days=7)))
        # Demo logins are throwaway: each judge gets a fresh seeded user, removed after two days.
        await s.execute(delete(User).where(User.phone_e164.like(f"{DEMO_PREFIX}%"),
                                           User.created_at < now - timedelta(days=2)))
    await asyncio.to_thread(storage.purge_local, now.timestamp())


async def tick(now: datetime, do_purge: bool) -> None:
    async with session_scope() as s:
        n = await calls.schedule_due(s, now)
        stale = await calls.sweep_stale(s, now)
    r = await queue_due_reminders(now)
    if n or stale or r:
        log.info("tick: scheduled=%s stale=%s reminders=%s", n, stale, r)
    if do_purge:
        await purge(now)


async def scheduler_loop(stop: asyncio.Event) -> None:
    last_purge = datetime.min.replace(tzinfo=UTC)
    while not stop.is_set():
        now = utcnow()
        try:
            do_purge = now - last_purge > timedelta(hours=1)
            await tick(now, do_purge)
            if do_purge:
                last_purge = now
        except Exception:
            log.exception("scheduler tick failed")
        try:
            await asyncio.wait_for(stop.wait(), timeout=TICK_S)
        except TimeoutError:
            pass


async def consumer_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            batch = await jobs.claim(utcnow(), limit=1)
        except Exception:
            log.exception("claim failed")
            batch = []
        if not batch:
            try:
                await asyncio.wait_for(stop.wait(), timeout=2)
            except TimeoutError:
                pass
            continue
        for job_id, kind, payload, _ in batch:
            await jobs.run_one(job_id, kind, payload, utcnow())


async def main() -> None:
    logging.basicConfig(level=get_settings().log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    log.info("worker starting")
    await asyncio.gather(scheduler_loop(stop), *(consumer_loop(stop) for _ in range(CONSUMERS)))


def run() -> None:
    asyncio.run(main())
