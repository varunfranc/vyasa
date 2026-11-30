"""Pure helpers for the voice agent (no LiveKit runtime needed, so they are unit-tested)."""

from __future__ import annotations

import math
import re
from array import array
from typing import Any

from vyasa.llm.persona import STAGES

CALL_CONNECTED = "[Call connected. The person has picked up and is listening. Begin.]"
SILENCE = "[The person stayed silent.]"

_TAG = re.compile(r"\[\[\s*([a-z]+)\s*\]\]")


class StageFilter:
    """Strips the leading [[stage]] tag from a streamed turn before it reaches TTS and records the
    stage. Tags can arrive split across chunks, so the start of the turn is buffered briefly."""

    def __init__(self) -> None:
        self.stage: str | None = None
        self._buf = ""
        self._resolved = False

    def feed(self, chunk: str) -> str:
        if self._resolved:
            return _TAG.sub("", chunk)
        self._buf += chunk
        head = self._buf.lstrip()
        if head.startswith("[[") or (head and "[[".startswith(head)):
            m = _TAG.match(head)
            if m is None and len(head) < 24:
                return ""  # wait for the rest of the tag
            if m is not None and m.group(1) in STAGES:
                self.stage = m.group(1)
            rest = head[m.end():].lstrip() if m else head
            self._resolved = True
            return _TAG.sub("", rest)
        self._resolved = True
        return _TAG.sub("", self._buf)

    def flush(self) -> str:
        """End of stream: anything still buffered (a turn that was only a partial tag) is dropped
        if it looks like a tag, else spoken."""
        if self._resolved:
            return ""
        self._resolved = True
        head = self._buf.strip()
        return "" if head.startswith("[") else head


def to_claude_messages(items: list[tuple[str, str]], pacing_note: str | None = None) -> list[dict[str, Any]]:
    """`items` are (role, text) from the LiveKit chat context, roles 'user' | 'assistant'.
    Claude needs alternating turns starting with the user: merge consecutive same-role turns, open
    with a connection marker, and end on a user turn (a silence marker if Vyasa Ji spoke last).
    A pacing note goes in as a mid-conversation system message, valid right after a user turn."""
    msgs: list[dict[str, Any]] = []
    for role, text in items:
        text = (text or "").strip()
        if role not in ("user", "assistant") or not text:
            continue
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n" + text
        else:
            msgs.append({"role": role, "content": text})
    if not msgs or msgs[0]["role"] != "user":
        msgs.insert(0, {"role": "user", "content": CALL_CONNECTED})
    if msgs[-1]["role"] == "assistant":
        msgs.append({"role": "user", "content": SILENCE})
    if pacing_note:
        msgs.append({"role": "system", "content": pacing_note})
    return msgs


SILENCE_NUDGE = (
    "The person has been quiet for a few seconds. Do not repeat your question. In one short, warm "
    "sentence, make it easy: offer a simpler prompt or say there is no hurry."
)
SILENCE_WAY_OUT = "Koi baat nahin. Aaj rehne dijiye. Kal phir milte hain. Dhanyavaad."
REFUSAL_LINE = "Is par main kuch nahin kahunga. Aap apne din ke baare mein bataiye."


def bell_pcm(sample_rate: int = 24000, seconds: float = 2.6) -> bytes:
    """A soft temple-bell strike: a few inharmonic partials with exponential decay, as 16-bit mono
    PCM. Generated, so there is no audio asset to license or ship."""
    base = 523.0
    partials = [(0.5, 0.35, 1.2), (1.0, 1.0, 1.6), (1.19, 0.45, 2.2), (1.51, 0.3, 2.8), (2.0, 0.25, 3.4),
                (2.51, 0.12, 4.0)]  # (ratio, amplitude, decay rate)
    n = int(sample_rate * seconds)
    out = array("h")
    peak = sum(a for _, a, _ in partials)
    for i in range(n):
        t = i / sample_rate
        attack = min(1.0, t / 0.004)
        v = sum(a * math.exp(-d * t) * math.sin(2 * math.pi * base * r * t) for r, a, d in partials)
        out.append(int(0.35 * 32767 * attack * v / peak))
    return out.tobytes()
