"""The wisdom flow's memory between calls, and the L2 voice note.

- Status check: an open problem from the last 7 days whose slots are still missing is asked about
  on the next call ("Kal aapne bataya tha..." first, then the missing slot's question).
- No repeats: a line or katha used in the last 14 days is not used again.
- Promotion: a problem raised on 3 different days in 7 becomes L2 even if its default is L1.
- L2 voice note within 24 h of the call, only when MUST and L2 slots are all known; a katha tied to
  their life, one question and one step. If they declined a story on the call, the note is practical.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.llm.claude import client, request_defaults
from vyasa.llm.persona import CORE, LANGUAGE_RULES
from vyasa.models import Language, SafetyEvent, User, WisdomEvent
from vyasa.security import scrub_sensitive
from vyasa.services import jobs
from vyasa.wisdom.catalog import catalog
from vyasa.wisdom.engine import (
    REPEAT_WINDOW_DAYS,
    WisdomState,
    is_fresh_grief,
    l2_score,
    missing_question,
    pick_katha,
)

log = logging.getLogger(__name__)
PROMOTE_DAYS, PROMOTE_WINDOW = 3, timedelta(days=7)


@dataclass
class WisdomMemory:
    faith: bool
    recent_ids: set[str] = field(default_factory=set)
    promoted: set[str] = field(default_factory=set)
    status_check: str | None = None  # a line for the person block of the system prompt
    status_event_id: int | None = None
    focus_code: str | None = None  # what is on their mind lately (onboarding or a recent call)


async def load_memory(session: AsyncSession, user: User, now: datetime) -> WisdomMemory:
    cat = catalog()
    events = (
        await session.execute(
            select(WisdomEvent).where(WisdomEvent.user_id == user.id,
                                      WisdomEvent.created_at > now - timedelta(days=REPEAT_WINDOW_DAYS))
            .order_by(WisdomEvent.created_at.desc())
        )
    ).scalars().all()
    mem = WisdomMemory(faith=user.faith_opt_in)
    tz = ZoneInfo(user.timezone)
    days_by_code: dict[str, set] = {}
    for e in events:
        mem.recent_ids |= {i for i in (e.line_id, e.katha_id) if i}
        if e.created_at > now - PROMOTE_WINDOW:
            days_by_code.setdefault(e.code, set()).add(e.created_at.astimezone(tz).date())
    mem.promoted = {c for c, days in days_by_code.items() if len(days) >= PROMOTE_DAYS}

    mem.focus_code = next((e.code for e in events if e.code in cat.subproblems), None)
    for e in events:  # newest open item from the last week
        sub = cat.subproblems.get(e.code)
        if sub is None or e.status_checked_at or e.created_at < now - PROMOTE_WINDOW:
            continue
        known = "; ".join(f"{k}: {v}" for k, v in (e.slots or {}).items() if v)
        gap = missing_question(sub, e.slots or {}, cat, include_l2=True)
        follow = f'then ask gently: "{gap[1]}"' if gap else "then ask how it has been since"
        mem.status_check = (f"Open from a recent conversation: {sub.title} ({known or 'few details'}). Early in "
                            f'this call, bring it up with care ("Pichhli baar aapne bataya tha..."), {follow}.')
        mem.status_event_id = e.id
        break
    return mem


async def mark_status_checked(session: AsyncSession, event_id: int, now: datetime) -> None:
    e = await session.get(WisdomEvent, event_id)
    if e is not None:
        e.status_checked_at = now


async def log_safety(session: AsyncSession, user_id: int, call_id: int | None, kind: str, source: str,
                     excerpt: str) -> None:
    session.add(SafetyEvent(user_id=user_id, call_id=call_id, kind=kind, source=source,
                            excerpt=scrub_sensitive(excerpt)[:300]))
    log.warning("SAFETY L3 (%s, %s) user %s call %s", kind, source, user_id, call_id)
    await jobs.enqueue(session, "ops_alert", {"text": f"L3 safety ({kind}, {source}): user {user_id}, call "
                                                      f"{call_id}. Review in safety_events."})


async def record_call(session: AsyncSession, user: User, call_id: int | None, state: WisdomState,
                      now: datetime) -> WisdomEvent | None:
    """Save the problem worked through on this call, and schedule the L2 note if it may be due."""
    if not state.code:
        return None
    event = WisdomEvent(user_id=user.id, call_id=call_id, code=state.code, slots=dict(state.slots),
                        permission=state.permission, line_id=state.shared_line)
    session.add(event)
    await session.flush()
    if not is_fresh_grief(state) and not state.risk:
        # Within 24 h, at a gentle hour: three hours from now, never between 21:00 and 07:00.
        local = (now + timedelta(hours=3)).astimezone(ZoneInfo(user.timezone))
        if local.hour >= 21 or local.hour < 7:
            local = (local + timedelta(days=1 if local.hour >= 21 else 0)).replace(hour=9, minute=0)
        await jobs.enqueue(session, "wisdom_l2", {"event_id": event.id}, run_at=local,
                           dedupe_key=f"wisdom_l2:{event.id}", max_attempts=3)
    return event


L2_TASK = """\
Write the words of a short WhatsApp voice note from Vyasa Ji to {name}, sent the day after a call.
In the call they talked about: {title}. What they shared: {known}.
{body}
Rules: open with "Kal aapne bataya tha..." and their specifics; under 60 seconds spoken; warm and plain; \
one question only; one small step only; no exclamation marks; end with "Dhyan rakhiyega."
Language: {language}
Output only the words to be spoken."""


async def compose_l2(event: WisdomEvent, user: User, faith: bool, recent: set[str]) -> tuple[str, str | None] | None:
    """(script, katha_id), or None when the note should not go out."""
    cat = catalog()
    sub = cat.subproblems.get(event.code)
    if sub is None or (sub.faith_only and not faith):
        return None
    if l2_score(sub, event.slots or {}, cat) < 1.0:
        return None  # a slot is missing: it is asked in the next call's status check instead
    known = "; ".join(f"{k}: {v}" for k, v in (event.slots or {}).items() if v)
    katha = None
    if event.permission == "no":
        body = f"They did not want a story, so keep it practical: one gentle step ({sub.step})."
    else:
        katha = pick_katha(sub, cat, faith, set(), recent, get_settings().wisdom_include_unverified)
        if katha is None:
            body = f"No story this time; keep it practical: one gentle step ({sub.step})."
        else:
            body = (f"Tell this katha briefly in simple spoken words ({katha.title}): {katha.story}\n"
                    f"Its lesson: {katha.lesson}\nBridge it to their life in one sentence, ask one question, "
                    f"and offer one small step ({sub.step}).")
    task = L2_TASK.format(name=user.display_name or "ji", title=sub.title, known=known or "a little",
                          body=body, language=LANGUAGE_RULES[user.language or Language.HINGLISH])
    r = await client().beta.messages.create(
        max_tokens=2048, system=[{"type": "text", "text": CORE, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": task}], **request_defaults("low"),
    )
    if r.stop_reason == "refusal":
        return None
    script = "".join(b.text for b in r.content if b.type == "text").strip()
    return (script, katha.id if katha else None) if script else None
