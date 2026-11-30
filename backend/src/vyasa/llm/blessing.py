"""Aashirvaad text for a blessing voice note."""

from __future__ import annotations

from vyasa.llm.claude import client, request_defaults
from vyasa.llm.persona import CORE, LANGUAGE_RULES
from vyasa.models import Language

BLESSING_TASK = """\
Write a short blessing (aashirvaad) that Vyasa Ji will speak in a WhatsApp voice note, sent on \
behalf of {sender} to {recipient}{occasion}.

Rules: address {recipient} by name. Two or three short sentences, under 25 seconds when spoken. \
Warm and specific to everyday life (health, laughter at home, family together, a good cup of chai), \
never grand or religious-preachy. No health claims, no money, no exclamation marks. Do not mention \
that you are an AI. Output only the words to be spoken.
Language: {language}
"""


async def write_blessing(
    sender_name: str, recipient_name: str, occasion: str | None, language: Language, extra: str | None
) -> str:
    occasion_part = f" for {occasion}" if occasion else ""
    task = BLESSING_TASK.format(
        sender=sender_name, recipient=recipient_name, occasion=occasion_part, language=LANGUAGE_RULES[language]
    )
    if extra:
        task += f"\nThe sender asked to include: {extra}"
    response = await client().beta.messages.create(
        max_tokens=2048,
        system=[{"type": "text", "text": CORE, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": task}],
        **request_defaults("low"),
    )
    if response.stop_reason == "refusal":
        # A plain, always-safe blessing rather than nothing.
        return f"{recipient_name}, aapka har din sukoon se shuru ho, aur ghar mein hansi bani rahe."
    return "".join(b.text for b in response.content if b.type == "text").strip()
