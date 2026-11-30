"""Tests run against a real Postgres (SKIP LOCKED, ON CONFLICT and JSONB matter here).
Set VYASA_TEST_DATABASE_URL, or use the default that `make test-db` / docker compose provides."""

import asyncio
import os

TEST_DB = os.environ.get("VYASA_TEST_DATABASE_URL", "postgresql+asyncpg://vyasa:vyasa@localhost:55432/vyasa_test")
os.environ.update(
    VYASA_DATABASE_URL=TEST_DB,
    VYASA_ENV="test",
    VYASA_WA_APP_SECRET="test-secret",
    VYASA_WA_VERIFY_TOKEN="verify-me",
    VYASA_WA_BUSINESS_NUMBER="+919000000000",
    VYASA_INTERNAL_API_TOKEN="internal-token",
    VYASA_PUBLIC_BASE_URL="https://vyasji.test",
    LIVEKIT_URL="wss://lk.test",
    LIVEKIT_API_KEY="lk-key",
    LIVEKIT_API_SECRET="lk-secret-lk-secret-lk-secret-lk-secret",
    ANTHROPIC_API_KEY="test",
    VYASA_WA_PROVIDER="cloud",  # the Baileys path is switched on per test (test_baileys.py)
    VYASA_WA_SIDECAR_TOKEN="sidecar-token",
)

import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from vyasa import db  # noqa: E402
from vyasa.models import Base  # noqa: E402


def pytest_sessionstart(session):
    async def create():
        engine = create_async_engine(TEST_DB, poolclass=NullPool)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(create())


@pytest.fixture(autouse=True)
async def clean_db():
    engine = create_async_engine(TEST_DB, poolclass=NullPool)
    db.set_engine(engine)
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    yield
    await engine.dispose()


class Recorder:
    """Captures outbound side effects (WhatsApp, LiveKit, push, storage)."""

    def __init__(self):
        self.texts: list[tuple[str, str]] = []
        self.templates: list[tuple[str, str, list[str]]] = []
        self.voice_notes: list[str] = []
        self.rooms: list[tuple[int, str]] = []
        self.pushes: list[int] = []
        self.blobs: dict[str, bytes] = {}
        self.deleted_rooms: list[str] = []


@pytest.fixture
def fx(monkeypatch):
    from vyasa.integrations import livekit, push, speech, storage, whatsapp
    from vyasa.services import messaging

    r = Recorder()

    async def send_text(phone, text):
        r.texts.append((phone, text))
        return "wamid.t"

    async def send_template(phone, name, params, lang=None):
        r.templates.append((phone, name, params))
        return "wamid.tpl"

    async def send_voice_note(phone, ogg):
        r.voice_notes.append(phone)
        return "wamid.v"

    async def render_voice_note(text, language):
        return b"OGG:" + text.encode(), 3.0

    async def put(key, data, content_type):
        r.blobs[key] = data

    async def get(key):
        if key not in r.blobs:
            raise storage.StorageError(f"missing {key}")
        return r.blobs[key]

    async def exists(key):
        return key in r.blobs

    async def open_call_room(call_id, room):
        r.rooms.append((call_id, room))

    async def send_incoming_call(token, call_id, ttl):
        r.pushes.append(call_id)

    async def synth(text, language):
        return b"MP3"

    async def seconds(audio):
        return 4.2

    async def to_ogg(audio):
        return b"OGG"

    monkeypatch.setattr(whatsapp, "send_text", send_text)
    monkeypatch.setattr(whatsapp, "send_template", send_template)
    monkeypatch.setattr(whatsapp, "send_voice_note", send_voice_note)
    monkeypatch.setattr(messaging, "render_voice_note", render_voice_note)
    monkeypatch.setattr(storage, "put", put)
    monkeypatch.setattr(storage, "get", get)
    monkeypatch.setattr(storage, "exists", exists)
    monkeypatch.setattr(storage, "presigned_url", lambda key, expires_s=3600: f"https://s3.test/{key}")
    monkeypatch.setattr(livekit, "open_call_room", open_call_room)
    monkeypatch.setattr(push, "send_incoming_call", send_incoming_call)
    monkeypatch.setattr(speech, "synthesize_mp3", synth)
    monkeypatch.setattr(speech, "audio_seconds", seconds)
    monkeypatch.setattr(speech, "to_ogg_opus", to_ogg)

    from vyasa.services import welcome

    async def no_reading(*a):
        return None  # the welcome's Claude step; tests that need it patch their own

    monkeypatch.setattr(welcome, "read_onboarding", no_reading)
    return r


@pytest.fixture
async def client():
    import httpx

    from vyasa.api.app import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://api") as c:
        yield c
