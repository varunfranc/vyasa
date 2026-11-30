"""Vyasa Ji on WhatsApp: a reply to one inbound message, with three tools. The caller supplies the
tool implementations so this module stays free of database code."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from vyasa.llm.claude import client, request_defaults
from vyasa.llm.persona import PersonContext, chat_system

TOOLS: list[dict[str, Any]] = [
    {
        "name": "set_reminder",
        "description": "Schedule a WhatsApp voice-note reminder for the person.",
        "input_schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "What to remind, short"},
                "due_local": {"type": "string", "description": "When it happens, YYYY-MM-DDTHH:MM local"},
                "remind_local": {
                    "type": "string",
                    "description": "Only if the person named a specific reminder time, YYYY-MM-DDTHH:MM",
                },
            },
            "required": ["text", "due_local"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "send_blessing",
        "description": (
            "Create a blessing voice note from the person to someone else (e.g. a birthday or a "
            "festival). The person will receive it to forward."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "recipient_name": {"type": "string"},
                "occasion": {"type": "string"},
            },
            "required": ["recipient_name"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "forget",
        "description": "Forget something Vyasa Ji remembers about the person.",
        "input_schema": {
            "type": "object",
            "properties": {"about": {"type": "string", "description": "What to forget, in their words"}},
            "required": ["about"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

ToolFn = Callable[[dict[str, Any]], Awaitable[str]]


@dataclass
class ChatReply:
    text: str
    actions: list[str]


async def reply(
    ctx: PersonContext, history: list[dict[str, Any]], tools: dict[str, ToolFn], max_steps: int = 3
) -> ChatReply:
    """`history` ends with the person's new message. Runs the tool loop to a final text reply."""
    messages = list(history)
    actions: list[str] = []
    for _ in range(max_steps):
        response = await client().beta.messages.create(
            max_tokens=4096,
            system=chat_system(ctx),
            messages=messages,
            tools=TOOLS,
            tool_choice={"type": "auto"},
            **request_defaults("low"),
        )
        if response.stop_reason == "refusal":
            return ChatReply("Is par main kuch nahin kahunga. Aap apne din ke baare mein bataiye.", actions)
        if response.stop_reason != "tool_use":
            text = "".join(b.text for b in response.content if b.type == "text").strip()
            return ChatReply(text, actions)

        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            fn = tools.get(block.name)
            try:
                if fn is None:
                    raise ValueError(f"unknown tool {block.name}")
                out = await fn(dict(block.input))
                actions.append(block.name)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": out})
            except Exception as exc:  # report to the model; it apologises gently and moves on
                results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps({"error": str(exc)}),
                        "is_error": True,
                    }
                )
        messages.append({"role": "user", "content": results})
    return ChatReply("Theek hai. Main dhyan rakhunga.", actions)
