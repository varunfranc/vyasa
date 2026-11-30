"""Vyasa Ji's voice for fixed app lines (intro, onboarding questions and replies), outside a call.

Unauthenticated, so it is guarded three ways: text length, a per-IP rate limit, and a global
hourly cap on *new* syntheses. Every line is cached by sha256(voice, language, text), so the fixed
set the app uses is synthesized once and served from storage afterwards.

Roman Hinglish is converted to Devanagari before synthesis: a round trip through Sarvam showed
Devanagari is pronounced exactly while Roman text drifts ("halka" came back as "halwa").
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections import defaultdict, deque

from vyasa.config import get_settings
from vyasa.integrations import speech, storage
from vyasa.llm.claude import client, request_defaults
from vyasa.models import Language

log = logging.getLogger(__name__)

MAX_CHARS = 300
# The app prefetches ~30 lines per new visitor, and judges at one venue may share an IP, so
# cached replies (free) get a generous limit and only new syntheses (which spend credits) a tight one.
PER_IP_PER_HOUR = 600
NEW_PER_IP_PER_HOUR = 60
NEW_SYNTHESES_PER_HOUR = 1500  # bounds Sarvam/Claude spend even across many IPs


class SpeakLimited(Exception):
    pass


class SpeakUnavailable(Exception):
    pass


class _Window:
    """In-process sliding hour. One api replica in the demo; use Redis or a table if it scales out."""

    def __init__(self) -> None:
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, now: float) -> bool:
        q = self.hits[key]
        while q and q[0] < now - 3600:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


_per_ip = _Window()
_new_per_ip = _Window()
_global = _Window()


def cache_key(text: str, language: Language) -> str:
    s = get_settings()
    voice = f"{s.sarvam_tts_model}|{speech.speaker_for(language)}|{s.sarvam_tts_pace}|{s.sarvam_tts_temperature}|{language.value}|{text}"
    return "tts/" + hashlib.sha256(voice.encode()).hexdigest()


_LATIN = re.compile(r"[A-Za-z]")
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")

TO_DEVANAGARI = """\
Rewrite this Roman-script Hindi/Hinglish line for a Hindi text-to-speech voice. Write the Hindi \
words in Devanagari and keep the English words people really use (phone, doctor, call, WhatsApp, \
time, tuition, walk) in Latin script. Keep names, the meaning and the punctuation exactly. Output \
only the rewritten line.

Line: {text}"""


def needs_script_change(text: str, language: Language) -> bool:
    return language != Language.EN and bool(_LATIN.search(text)) and not _DEVANAGARI.search(text)


async def to_devanagari(text: str) -> str:
    try:
        r = await client().beta.messages.create(
            max_tokens=1024,
            messages=[{"role": "user", "content": TO_DEVANAGARI.format(text=text)}],
            **request_defaults("low"),
        )
        if r.stop_reason == "refusal":
            return text
        out = "".join(b.text for b in r.content if b.type == "text").strip()
        return out if out and len(out) < 3 * len(text) + 50 else text
    except Exception:
        log.exception("devanagari conversion failed; speaking the Roman text")
        return text


async def speak(text: str, language: Language, client_ip: str) -> tuple[str, float | None]:
    """Returns (storage key of the mp3, seconds)."""
    s = get_settings()
    if not s.sarvam_api_key:
        raise SpeakUnavailable()
    now = time.time()
    if not _per_ip.allow(client_ip, PER_IP_PER_HOUR, now):
        raise SpeakLimited()

    key = cache_key(text, language)
    mp3_key, meta_key = f"{key}.mp3", f"{key}.json"
    if await storage.exists(mp3_key):
        try:
            return mp3_key, json.loads(await storage.get(meta_key)).get("seconds")
        except storage.StorageError:
            return mp3_key, None

    if not _new_per_ip.allow(client_ip, NEW_PER_IP_PER_HOUR, now):
        raise SpeakLimited()
    if not _global.allow("all", NEW_SYNTHESES_PER_HOUR, now):
        raise SpeakLimited()
    spoken = await to_devanagari(text) if needs_script_change(text, language) else text
    mp3 = await speech.synthesize_mp3(spoken, language)
    seconds = await speech.audio_seconds(mp3)
    await storage.put(mp3_key, mp3, "audio/mpeg")
    await storage.put(meta_key, json.dumps({"seconds": seconds, "spoken": spoken}).encode(), "application/json")
    return mp3_key, seconds
