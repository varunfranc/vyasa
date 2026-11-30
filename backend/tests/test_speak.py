import json

import pytest

from vyasa.config import get_settings
from vyasa.models import Language
from vyasa.services import speak as speak_svc


@pytest.fixture
def voice(monkeypatch, fx):
    monkeypatch.setattr(get_settings(), "sarvam_api_key", "test-key")
    monkeypatch.setattr(speak_svc, "_per_ip", speak_svc._Window())
    monkeypatch.setattr(speak_svc, "_new_per_ip", speak_svc._Window())
    monkeypatch.setattr(speak_svc, "_global", speak_svc._Window())
    spoken: list[str] = []

    async def synth(text, language):
        spoken.append(text)
        return b"MP3:" + text.encode()

    async def devanagari(text):
        return "नमस्ते। आपको किस नाम से बुलाऊँ?"

    monkeypatch.setattr(speak_svc.speech, "synthesize_mp3", synth)
    monkeypatch.setattr(speak_svc, "to_devanagari", devanagari)
    return spoken


async def test_speaks_once_then_serves_from_cache(client, voice, fx):
    body = {"text": "Namaste. Aapko kis naam se bulaun?", "language": "hinglish"}
    first = (await client.post("/v1/public/speak", json=body)).json()
    second = (await client.post("/v1/public/speak", json=body)).json()
    assert voice == ["नमस्ते। आपको किस नाम से बुलाऊँ?"]  # synthesized once, in Devanagari
    assert first["audio_seconds"] == 4.2 and second["audio_seconds"] == 4.2
    key = speak_svc.cache_key(body["text"], Language.HINGLISH)
    assert f"{key}.mp3" in first["audio_url"] or "s3.test" in first["audio_url"]
    meta = json.loads(fx.blobs[f"{key}.json"])
    assert meta["spoken"].startswith("नमस्ते")


async def test_english_and_devanagari_are_not_rewritten(client, voice):
    await client.post("/v1/public/speak", json={"text": "Good morning.", "language": "en"})
    await client.post("/v1/public/speak", json={"text": "सुप्रभात।", "language": "hindi"})
    assert voice == ["Good morning.", "सुप्रभात।"]


async def test_guards(client, voice, monkeypatch):
    assert (await client.post("/v1/public/speak", json={"text": "x" * 301})).status_code == 422
    monkeypatch.setattr(speak_svc, "PER_IP_PER_HOUR", 2)
    h = {"x-real-ip": "1.2.3.4"}
    for _ in range(2):
        assert (await client.post("/v1/public/speak", json={"text": "Ji"}, headers=h)).status_code == 200
    assert (await client.post("/v1/public/speak", json={"text": "Ji"}, headers=h)).status_code == 429
    other = await client.post("/v1/public/speak", json={"text": "Ji"}, headers={"x-real-ip": "5.6.7.8"})
    assert other.status_code == 200  # limits are per caller


async def test_cached_lines_do_not_use_up_the_new_line_budget(client, voice, monkeypatch):
    """A venue of judges behind one IP replays the same ~30 prefetched lines many times."""
    monkeypatch.setattr(speak_svc, "NEW_PER_IP_PER_HOUR", 2)
    h = {"x-real-ip": "9.9.9.9"}
    for _ in range(10):  # the same line again and again: cached after the first time
        assert (await client.post("/v1/public/speak", json={"text": "Namaste"}, headers=h)).status_code == 200
    assert (await client.post("/v1/public/speak", json={"text": "Doosri line"}, headers=h)).status_code == 200
    assert (await client.post("/v1/public/speak", json={"text": "Teesri line"}, headers=h)).status_code == 429
    assert len(voice) == 2  # only two lines were ever synthesized


async def test_503_without_voice_key(client, fx, monkeypatch):
    monkeypatch.setattr(get_settings(), "sarvam_api_key", "")
    assert (await client.post("/v1/public/speak", json={"text": "Namaste"})).status_code == 503


def test_cache_key_changes_with_voice(monkeypatch):
    a = speak_svc.cache_key("Namaste", Language.HINGLISH)
    monkeypatch.setattr(get_settings(), "sarvam_tts_speaker", "other")
    assert speak_svc.cache_key("Namaste", Language.HINGLISH) != a


# ---------------------------------------------------------------- /v1/public/transcribe


@pytest.fixture
def stt(monkeypatch):
    from vyasa.api.routes import sharing
    from vyasa.integrations import speech

    monkeypatch.setattr(get_settings(), "sarvam_api_key", "test-key")
    monkeypatch.setattr(sharing, "_transcribe_window", speak_svc._Window())
    calls = []

    async def fake_transcribe(audio, mime, language, mode="transcribe", max_seconds=None):
        calls.append({"bytes": len(audio), "mime": mime, "language": language, "mode": mode, "max": max_seconds})
        return "mera naam Sunita hai, OTP 482913" if mode == "translit" else "मेरा नाम सुनीता है"

    monkeypatch.setattr(speech, "transcribe", fake_transcribe)
    return calls


async def test_transcribe_probe_without_key_is_503(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "sarvam_api_key", "")
    assert (await client.post("/v1/public/transcribe")).status_code == 503  # app falls back


async def test_transcribe_probe_with_key_is_422(client, stt):
    assert (await client.post("/v1/public/transcribe")).status_code == 422  # "the endpoint is there"


async def test_transcribe_hinglish_is_roman_and_scrubbed(client, stt):
    files = {"file": ("a.m4a", b"\x00" * 2000, "audio/mp4")}
    r = await client.post("/v1/public/transcribe", files=files, data={"language": "hinglish"})
    assert r.status_code == 200
    assert r.json()["text"].startswith("mera naam Sunita hai") and "482913" not in r.json()["text"]
    assert stt[-1] == {"bytes": 2000, "mime": "audio/mp4", "language": Language.HINGLISH, "mode": "translit",
                       "max": 30}


async def test_transcribe_hindi_is_devanagari(client, stt):
    files = {"file": ("a.webm", b"\x00" * 100, "audio/webm")}
    r = await client.post("/v1/public/transcribe", files=files, data={"language": "hindi"})
    assert r.json()["text"] == "मेरा नाम सुनीता है" and stt[-1]["mode"] == "transcribe"


async def test_transcribe_limits(client, stt, monkeypatch):
    from vyasa.api.routes import sharing

    big = {"file": ("a.webm", b"\x00" * (sharing.TRANSCRIBE_MAX_BYTES + 1), "audio/webm")}
    assert (await client.post("/v1/public/transcribe", files=big)).status_code == 413
    monkeypatch.setattr(sharing, "TRANSCRIBE_PER_IP_PER_HOUR", 1)
    small = {"file": ("a.webm", b"\x00" * 10, "audio/webm")}
    h = {"x-real-ip": "3.3.3.3"}
    assert (await client.post("/v1/public/transcribe", files=small, headers=h)).status_code == 200
    assert (await client.post("/v1/public/transcribe", files=small, headers=h)).status_code == 429
