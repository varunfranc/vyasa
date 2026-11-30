"""The guided breath that opens every call: scripted and counted, with real silence, so people
actually have time to breathe. Each phrase and count is spoken in Vyasa Ji's voice (Sarvam), decoded
to PCM and padded to a fixed beat; renders are cached on disk so later calls start at once."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path

from vyasa.config import get_settings
from vyasa.integrations import speech
from vyasa.models import Language

log = logging.getLogger(__name__)

RATE = 24000  # Hz, 16-bit mono
CACHE = Path("/tmp/vyasa-breath")
INHALE, HOLD, EXHALE = 4, 2, 6  # counts; the long out-breath calms
COUNT_BEAT = 1.2  # seconds per spoken count: unhurried, but not sleepy
PAUSE = 0.8  # silence after each instruction, so it lands before the counting starts

COUNTS = {
    Language.EN: ["one", "two", "three", "four", "five", "six"],
    Language.HINGLISH: ["एक", "दो", "तीन", "चार", "पाँच", "छह"],
    Language.HINDI: ["एक", "दो", "तीन", "चार", "पाँच", "छह"],
}
PHRASES = {
    "intro": {"hi": "पहले साथ में साँस लेते हैं। आराम से बैठिए, आँखें चाहें तो बंद कर लीजिए।",
              "en": "First, let us breathe together. Sit comfortably, and close your eyes if you like."},
    "in": {"hi": "साँस अंदर लीजिए।", "en": "Breathe in."},
    "hold": {"hi": "रोकिए।", "en": "Hold."},
    "out": {"hi": "अब धीरे-धीरे बाहर छोड़िए।", "en": "Now slowly breathe out."},
    "again": {"hi": "एक बार और।", "en": "Once more."},
}


def greeting(name: str | None, language: Language) -> str:
    if language == Language.EN:
        return f"Namaste {name}." if name else "Namaste."
    return f"नमस्ते {name}।" if name else "नमस्ते।"


def script(language: Language, rounds: int, name: str | None = None) -> list[tuple[str, float]]:
    """(text, beat seconds). Each count fills COUNT_BEAT; each instruction is followed by PAUSE."""
    lang = "en" if language == Language.EN else "hi"
    counts = COUNTS[language]
    segs: list[tuple[str, float]] = [(greeting(name, language), PAUSE), (PHRASES["intro"][lang], 1.2)]
    for r in range(rounds):
        if r:
            segs.append((PHRASES["again"][lang], PAUSE))
        segs.append((PHRASES["in"][lang], PAUSE))
        segs += [(c, COUNT_BEAT) for c in counts[:INHALE]]
        segs.append((PHRASES["hold"][lang], PAUSE))
        segs += [(c, COUNT_BEAT) for c in counts[:HOLD]]
        segs.append((PHRASES["out"][lang], PAUSE))
        segs += [(c, COUNT_BEAT) for c in counts[:EXHALE]]
        segs.append(("", 1.2))  # rest before the next round or the thought
    return segs


def transcript(language: Language, rounds: int, name: str | None = None) -> str:
    """What goes into the conversation record, so Vyasa Ji knows the greeting and breath are done."""
    lang = "en" if language == Language.EN else "hi"
    return (f"{greeting(name, language)} {PHRASES['intro'][lang]} ({rounds} round(s) of guided breathing: "
            f"in {INHALE}, hold {HOLD}, out {EXHALE})")


def _silence(seconds: float) -> bytes:
    return b"\x00\x00" * int(RATE * seconds)


async def _pcm(text: str, language: Language) -> bytes:
    s = get_settings()
    key = hashlib.sha256(f"{s.sarvam_tts_model}|{speech.speaker_for(language)}|{s.sarvam_tts_pace}|{s.sarvam_tts_temperature}|{language}|{text}"
                         .encode()).hexdigest()
    path = CACHE / f"{key}.pcm"
    if await asyncio.to_thread(path.exists):
        return await asyncio.to_thread(path.read_bytes)
    mp3 = await speech.synthesize_mp3(text, language)
    pcm = await speech._ffmpeg(mp3, ["-f", "s16le", "-ac", "1", "-ar", str(RATE)])
    await asyncio.to_thread(_save, path, pcm)
    return pcm


def _save(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fit(pcm: bytes, beat: float, is_count: bool) -> bytes:
    """A count fills exactly its beat (trimmed if the voice ran long); a phrase keeps its full
    length plus the beat as a pause after it."""
    if is_count:
        n = int(RATE * beat) * 2
        return pcm[:n] + b"\x00" * max(0, n - len(pcm))
    return pcm + _silence(beat)


async def render(language: Language, rounds: int, name: str | None = None) -> bytes:
    """The whole breath as one PCM buffer (16-bit mono, 24 kHz)."""
    segs = script(language, rounds, name)
    texts = sorted({t for t, _ in segs if t})
    audio = dict(zip(texts, await asyncio.gather(*(_pcm(t, language) for t in texts)), strict=True))
    counts = set(COUNTS[language])
    return b"".join(fit(audio[t], beat, t in counts) if t else _silence(beat) for t, beat in segs)
