"""The WhatsApp welcome after onboarding: what they shared, when Vyasa Ji comes, and one tip from
the wisdom repository matched to what is on their mind. Nothing is sent before onboarding."""

from __future__ import annotations

import logging
from datetime import time

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.llm.claude import client, request_defaults
from vyasa.models import Memory, User, WisdomEvent
from vyasa.wisdom.catalog import Line, catalog
from vyasa.wisdom.engine import pick_line

log = logging.getLogger(__name__)


class Reading(BaseModel):
    code: str | None = Field(description="The closest problem code from the list, or null if nothing fits")
    summary: str = Field(description="One warm Roman-Hinglish sentence in Vyasa Ji's voice, using aap, "
                                     "reflecting what they shared. No advice, no exclamation marks.")


def _clock(t: time | None) -> str:
    if t is None:
        return "subah"
    return f"subah {t.hour % 12 or 12}:{t.minute:02d} baje"


async def read_onboarding(name: str, shared: list[str], faith: bool) -> Reading | None:
    cat = catalog()
    codes = "\n".join(f"- {sp.code} {sp.title}" for sp in cat.subproblems.values()
                      if faith or not sp.faith_only)
    prompt = (f"{name} just joined Vyasa Ji, a calm elder companion who calls every morning. During "
              f"onboarding they shared:\n" + "\n".join(f"- {s}" for s in shared) +
              f"\n\nPick the closest problem code (or null if it is light or happy news), and write the "
              f"one-sentence summary.\nProblems:\n{codes}")
    try:
        r = await client().beta.messages.parse(
            max_tokens=2048, messages=[{"role": "user", "content": prompt}], output_format=Reading,
            **request_defaults("low"),
        )
    except Exception:
        log.exception("welcome reading failed; sending the plain welcome")
        return None
    if r.stop_reason == "refusal" or r.parsed_output is None:
        return None
    reading = r.parsed_output
    if reading.code not in cat.subproblems:
        reading.code = None
    return reading


def compose(name: str, call_time: time | None, summary: str | None, line: Line | None,
            from_app_link: bool = True) -> str:
    """Short and warm (Varun, 30 Nov: the old one felt intrusive). It no longer repeats back what they
    shared (`summary` is kept for the record, not sent); the BAND opt-out goes in the first morning nudge.
    `from_app_link=False` is the relayed welcome for a copy of the app running elsewhere (a judge's
    `docker compose up`): this number will not send that copy's morning link or know replies."""
    parts = [f"Namaste {name} 🙏 Main Vyasa."]
    if from_app_link:
        parts.append(f"Kal {_clock(call_time)} milte hain. Main yahin ek link bhejunga, bas use dabaiye.")
    else:
        parts.append(f"Aapne mujhse judne ka samay nikala, dhanyavaad. Kal {_clock(call_time)} app mein milte hain.")
    if line is not None:
        parts.append(f"Aaj ke liye ek achhi baat:\n{line.meaning}")
    if from_app_link:
        parts.append("Kabhi kuch kehna ho, yahin likhiye ya voice note bhejiye.")
    return "\n\n".join(parts)


async def send_welcome(session: AsyncSession, user: User) -> str:
    """Compose and send. Returns the text sent."""
    name = user.display_name or "ji"
    if whatsapp.relay():  # a copy with no linked number: the live server sends its own welcome
        return await whatsapp.relay_welcome(user.phone_e164, name, user.call_time, user.language.value)
    shared = (
        await session.execute(select(Memory.text).where(Memory.user_id == user.id, Memory.source == "onboarding"))
    ).scalars().all()
    reading = await read_onboarding(name, list(shared), user.faith_opt_in) if shared else None
    line = None
    if reading and reading.code:
        sub = catalog().subproblems[reading.code]
        line = pick_line(sub, catalog(), user.faith_opt_in, set(), set(), get_settings().wisdom_include_unverified)
    text = compose(name, user.call_time, reading.summary if reading else None, line)
    await whatsapp.send_text(user.phone_e164, text)
    if reading and reading.code:
        # Remember what is on their mind: the first call's thought fits it, and this tip is not repeated.
        session.add(WisdomEvent(user_id=user.id, code=reading.code, slots={}, line_id=line.id if line else None))
    return text
