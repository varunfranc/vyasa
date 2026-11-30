"""Speech for voice notes (outside live calls): Sarvam text-to-speech and speech-to-text over REST,
plus conversion to the OGG/Opus format WhatsApp plays as a voice note. Live calls use the LiveKit
Sarvam plugin instead (agent/main.py)."""

from __future__ import annotations

import asyncio
import base64
import tempfile

import httpx

from vyasa.config import get_settings
from vyasa.models import Language

TTS_URL = "https://api.sarvam.ai/text-to-speech"
STT_URL = "https://api.sarvam.ai/speech-to-text"

LANGUAGE_CODES = {Language.HINGLISH: "hi-IN", Language.HINDI: "hi-IN", Language.EN: "en-IN"}


class SpeechError(RuntimeError):
    pass


def speaker_for(language: Language) -> str:
    """Vyasa Ji's voice in this language (v4-flash voice names are per language)."""
    s = get_settings()
    return s.sarvam_tts_speaker_en if language == Language.EN else s.sarvam_tts_speaker


async def synthesize_mp3(text: str, language: Language) -> bytes:
    s = get_settings()
    payload = {
        "text": text,
        "target_language_code": LANGUAGE_CODES[language],
        "speaker": speaker_for(language),
        "model": s.sarvam_tts_model,
        "pace": s.sarvam_tts_pace,
        "temperature": s.sarvam_tts_temperature,
        "speech_sample_rate": 24000,
        "output_audio_codec": "mp3",
    }
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post(TTS_URL, json=payload, headers={"api-subscription-key": s.sarvam_api_key})
    if r.status_code >= 400:
        raise SpeechError(f"tts failed {r.status_code}: {r.text[:200]}")
    audios = r.json().get("audios") or []
    if not audios:
        raise SpeechError("tts returned no audio")
    return b"".join(base64.b64decode(a) for a in audios)


async def transcribe(audio: bytes, mime: str, language: Language, mode: str = "transcribe",
                     max_seconds: int | None = None) -> str:
    """Speech to text (WhatsApp voice notes, onboarding answers). Any input format: it is written to a
    temp file first, because MP4 from iOS Safari cannot be decoded from a pipe. `mode="translit"`
    returns Roman script."""
    s = get_settings()
    limit = ["-t", str(max_seconds)] if max_seconds else []
    with tempfile.NamedTemporaryFile(suffix=".input") as f:
        f.write(audio)
        f.flush()
        wav = await _ffmpeg_file(f.name, [*limit, "-f", "wav", "-ar", "16000", "-ac", "1"])
    files = {"file": ("note.wav", wav, "audio/wav")}
    data = {"model": s.sarvam_stt_model, "language_code": LANGUAGE_CODES[language], "mode": mode}
    async with httpx.AsyncClient(timeout=60) as http:
        r = await http.post(
            STT_URL, files=files, data=data, headers={"api-subscription-key": s.sarvam_api_key}
        )
    if r.status_code >= 400:
        raise SpeechError(f"stt failed {r.status_code}: {r.text[:200]}")
    return (r.json().get("transcript") or "").strip()


async def to_ogg_opus(audio: bytes) -> bytes:
    return await _ffmpeg(audio, ["-c:a", "libopus", "-b:a", "32k", "-ac", "1", "-f", "ogg"])


async def audio_seconds(audio: bytes) -> float | None:
    """Duration in seconds. ffprobe needs a seekable file: from a pipe it reports N/A for MP3."""
    with tempfile.NamedTemporaryFile(suffix=".audio") as f:
        f.write(audio)
        f.flush()
        proc = await asyncio.create_subprocess_exec(
            "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f.name,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )  # fmt: skip
        out, _ = await proc.communicate()
    try:
        return round(float(out.decode().strip()), 1)
    except ValueError:
        return None


async def _ffmpeg_file(path: str, out_args: list[str]) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, *out_args, "pipe:1",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    out, err = await proc.communicate()
    if proc.returncode != 0:
        raise SpeechError(f"ffmpeg failed: {err.decode()[:200]}")
    return out


async def _ffmpeg(audio: bytes, out_args: list[str]) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", "pipe:0", *out_args, "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )  # fmt: skip
    out, err = await proc.communicate(audio)
    if proc.returncode != 0:
        raise SpeechError(f"ffmpeg failed: {err.decode()[:200]}")
    return out
