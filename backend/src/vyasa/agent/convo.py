"""Pure helpers for the voice agent (no LiveKit runtime needed, so they are unit-tested)."""

from __future__ import annotations

import math
from array import array
from typing import Any

from vyasa.agent.cadence import CLOSE, OPEN
from vyasa.llm.persona import STAGES

CALL_CONNECTED = "[Call connected. The person has picked up and is listening. Begin.]"
SILENCE = "[The person stayed silent.]"

_MAX_TAG = 600  # a [[ ... ]] longer than this is not a tag; speak it rather than swallow speech


class StageFilter:
    """Strips every [[...]] tag from a streamed turn before it reaches TTS. Records the first stage
    tag ([[vichaar]]) and the hidden control tag ([[ctl ...]]) that ends each reply. Tags can be
    split across chunks, so text from a "[" onwards is held back until the tag closes."""

    def __init__(self) -> None:
        self.stage: str | None = None
        self.control: str | None = None
        self._buf = ""
        self._spoken = False  # anything emitted yet (leading whitespace after a tag is dropped)
        self._stage_seen = False

    def _tag(self, body: str) -> str:
        """Records stage/control tags; returns the mark a verse tag becomes (else nothing to say)."""
        body = body.strip()
        if body.lower() == "shloka":
            return OPEN
        if body.lower() == "/shloka":
            return CLOSE
        if body.lower().startswith("ctl"):
            self.control = body[3:].strip()
        elif body in STAGES and not self._stage_seen:
            self.stage, self._stage_seen = body, True
        return ""

    def _emit(self, text: str) -> str:
        if not self._spoken:
            text = text.lstrip()
        if text:
            self._spoken = True
        return text

    def feed(self, chunk: str) -> str:
        self._buf += chunk
        out = []
        while True:
            start = self._buf.find("[[")
            if start == -1:
                if self._buf.endswith("["):  # could be the first half of "[["
                    out.append(self._buf[:-1])
                    self._buf = "["
                else:
                    out.append(self._buf)
                    self._buf = ""
                break
            out.append(self._buf[:start])
            end = self._buf.find("]]", start)
            if end == -1:
                if len(self._buf) - start > _MAX_TAG:
                    out.append(self._buf[start:])
                    self._buf = ""
                else:
                    self._buf = self._buf[start:]
                break
            out.append(self._tag(self._buf[start + 2 : end]))
            self._buf = self._buf[end + 2 :]
        return self._emit("".join(out))

    def flush(self) -> str:
        """End of stream: an unfinished tag is dropped, anything else is spoken."""
        rest, self._buf = self._buf, ""
        return "" if rest.lstrip().startswith("[") else self._emit(rest)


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


MUTED_NUDGE = (
    "The person has muted their microphone in the app, so you cannot hear them. In one short, warm "
    "sentence, tell them their mic is off and to tap the mic button when they want to speak. Then wait."
)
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
