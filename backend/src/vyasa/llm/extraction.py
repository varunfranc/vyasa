"""After a call: turn the transcript into the after-call screen, new memories, forgotten
memories and reminders. One structured-output request per call, off the hot path."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from vyasa.config import get_settings
from vyasa.llm.claude import client, request_defaults
from vyasa.llm.persona import CHAT_SCRIPT_RULES
from vyasa.models import Language

Category = Literal["parivar", "sehat", "pasand", "dincharya", "other"]


class NewMemory(BaseModel):
    category: Category
    text: str = Field(description="One short line, third person, e.g. 'Beti Riya, 12 saal, roz chaar baje tuition'")


class NewReminder(BaseModel):
    text: str = Field(description="What to remind, short, e.g. 'Riya ko tuition se lena'")
    due_local: str = Field(description="When it happens, local time, format YYYY-MM-DDTHH:MM")
    remind_local: str | None = Field(
        default=None,
        description="Only if the person named a specific reminder time; format YYYY-MM-DDTHH:MM",
    )


class CallExtraction(BaseModel):
    preferred_name: str | None = Field(
        description="How the person asked to be addressed, with 'ji' if they used it; null if not said"
    )
    city: str | None = Field(description="The city they live in, if they said it; else null")
    thought_of_day: str | None = Field(description="The thought Vyasa Ji shared, max two short lines")
    evening_prompt: str | None = Field(description="The question left for the evening, one line")
    new_memories: list[NewMemory]
    forget_memory_ids: list[int] = Field(
        description="IDs of existing memories the person asked to forget, or that are now plainly wrong"
    )
    reminders: list[NewReminder]
    asked_rahu_kaal: bool = Field(description="Did the person ask about rahu kaal?")
    wants_calls_stopped: bool = Field(description="Did the person clearly ask for the daily calls to stop?")
    wellbeing: Literal["ok", "low_mood", "crisis"] = Field(
        description="crisis only for talk of self-harm, wanting to die, or an emergency"
    )


INSTRUCTIONS = """\
You are reviewing a finished morning conversation between Vyasa Ji (an AI companion) and a person. \
Extract only what the person actually said or clearly agreed to.

Memories: keep things that will help Vyasa Ji care for them later: family members and their names, \
routines, likes, health context they chose to share (no diagnoses, no medicine names), important \
dates. Do not duplicate existing memories. Never store OTPs, PINs, account, card or Aadhaar numbers, \
addresses or anything about third parties beyond names and relationships. If the person said "yeh \
baat bhool jaiye" about something, put the matching existing memory IDs in forget_memory_ids and do \
not re-add it.

Reminders: only things the person wants to be reminded of today or on a specific date. Resolve times \
against the current local time given below. Skip anything already in the past.

Write all text fields in this script: {script}
"""


def _render(turns: list[tuple[str, str]]) -> str:
    return "\n".join(f"{'Vyasa Ji' if who == 'vyas' else 'Person'}: {text}" for who, text in turns)


async def extract_call(
    turns: list[tuple[str, str]],
    existing_memories: list[tuple[int, str]],
    language: Language,
    local_now: datetime,
) -> CallExtraction | None:
    """Returns None if the model refused; the caller keeps the call without a summary."""
    s = get_settings()
    memories = "\n".join(f"[{mid}] {text}" for mid, text in existing_memories) or "(none)"
    user_content = (
        f"Current local time: {local_now.strftime('%Y-%m-%dT%H:%M')} ({local_now.strftime('%A')})\n\n"
        f"Existing memories:\n{memories}\n\nTranscript:\n{_render(turns)}"
    )
    response = await client().beta.messages.parse(
        max_tokens=16000,
        system=INSTRUCTIONS.format(script=CHAT_SCRIPT_RULES[language]),
        messages=[{"role": "user", "content": user_content}],
        output_format=CallExtraction,
        **request_defaults(s.claude_offline_effort),
    )
    if response.stop_reason == "refusal":
        return None
    return response.parsed_output
