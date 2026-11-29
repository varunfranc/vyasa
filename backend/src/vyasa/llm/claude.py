"""Shared Claude client and request defaults.

All requests go through the beta namespace because they carry the server-side refusal fallback
(`fallbacks="default"`): if a safety classifier declines, the API re-runs the request on a
fallback model inside the same call instead of the person hearing silence.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import anthropic

from vyasa.config import get_settings

FALLBACK_BETA = "server-side-fallback-2026-07-01"

_client: anthropic.AsyncAnthropic | None = None


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        # Live turns must not hang: a short read timeout, the SDK retries 429/5xx itself.
        _client = anthropic.AsyncAnthropic(
            timeout=anthropic.Timeout(30.0, connect=5.0), max_retries=2
        )
    return _client


def request_defaults(effort: str) -> dict[str, Any]:
    s = get_settings()
    kwargs: dict[str, Any] = {
        "model": s.claude_model,
        "output_config": {"effort": effort},
    }
    if s.claude_fallbacks:
        kwargs["betas"] = [FALLBACK_BETA]
        kwargs["fallbacks"] = "default"
    return kwargs


END_CALL_TOOL = {
    "name": "end_call",
    "description": (
        "End the phone call. Call this in the same turn as the closing words, after saying them. "
        "Use when the conversation is complete, the person wants to stop, or there is an emergency."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "reason": {
                "type": "string",
                "enum": ["complete", "user_ended", "emergency", "time_up"],
            }
        },
        "required": ["reason"],
        "additionalProperties": False,
    },
    "strict": True,
}


@dataclass
class LiveTurn:
    """Result of one spoken turn, filled in as the stream completes."""

    end_call: bool = False
    end_reason: str | None = None
    refused: bool = False
    text_parts: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join(self.text_parts)


async def stream_live_turn(
    system: list[dict[str, Any]], messages: list[dict[str, Any]], turn: LiveTurn
) -> AsyncIterator[str]:
    """Stream the spoken reply text chunk by chunk (fed straight into TTS). Sets `turn.end_call`
    when the model calls end_call."""
    s = get_settings()
    async with client().beta.messages.stream(
        max_tokens=1024,  # a spoken turn is two to four sentences; this is a hard ceiling only
        system=system,
        messages=messages,
        tools=[END_CALL_TOOL],
        tool_choice={"type": "auto"},
        **request_defaults(s.claude_live_effort),
    ) as stream:
        async for text in stream.text_stream:
            turn.text_parts.append(text)
            yield text
        final = await stream.get_final_message()

    if final.stop_reason == "refusal":
        turn.refused = True
        return
    for block in final.content:
        if block.type == "tool_use" and block.name == "end_call":
            turn.end_call = True
            turn.end_reason = (block.input or {}).get("reason", "complete")
