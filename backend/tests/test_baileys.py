"""WhatsApp through Hooly's linked number (the whatsapp/ sidecar): no templates, no 24h window."""

import base64
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from tests.test_flows import PHONE, run_jobs, sign_in
from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.integrations import whatsapp
from vyasa.models import Job, PendingVoiceNote, Reminder, User


@pytest.fixture
def sidecar(monkeypatch, fx):
    """Switch to Baileys and record what would be POSTed to the sidecar."""
    monkeypatch.setattr(get_settings(), "wa_provider", "baileys")
    sent: list[tuple[str, dict]] = []

    async def fake_sidecar(path, body):
        sent.append((path, body))
        return "BAE5"

    monkeypatch.setattr(whatsapp, "_sidecar", fake_sidecar)
    # fx stubs the high-level senders; put the real ones back so the provider switch is exercised
    for name, fn in REAL_SENDERS.items():
        monkeypatch.setattr(whatsapp, name, fn)
    return sent


# Captured at import, before any fixture patches them.
REAL_SENDERS = {n: getattr(whatsapp, n) for n in ("send_text", "send_voice_note", "send_template")}


def utcnow():
    return datetime.now(UTC)


async def test_reminder_goes_straight_out_as_a_voice_note(client, sidecar):
    await sign_in(client)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        u.wa_last_inbound_at = utcnow() - timedelta(days=5)  # would be a closed window on the Cloud API
        s.add(Reminder(user_id=u.id, text="Riya ko lena", due_at=utcnow() + timedelta(minutes=30),
                       remind_at=utcnow() - timedelta(seconds=1), source="app"))
    from vyasa.worker import main as worker

    await worker.queue_due_reminders(utcnow())
    await run_jobs()
    voice = [b for p, b in sidecar if p == "/send/voice"]
    assert voice and voice[0]["to"] == PHONE and base64.b64decode(voice[0]["audio_b64"]).startswith(b"OGG:")
    async with session_scope() as s:
        assert (await s.execute(select(PendingVoiceNote))).first() is None


async def test_template_becomes_plain_text(sidecar):
    await whatsapp.send_template(PHONE, "vyasji_gift_first_call", ["Rahul", "Kamla ji"])
    assert sidecar == [("/send/text", {"to": PHONE, "text": "Rahul ji, Kamla ji ne aaj Vyasa Ji se pehli baar "
                                                         "baat ki. Unki baatein sirf unki rahengi. 🙏"})]


async def test_gift_intro_is_sent_directly(client, sidecar):
    h = await sign_in(client)
    r = await client.post("/v1/gifts", headers=h, json={
        "relation": "Mummy", "recipient_name": "Kamla", "recipient_phone": "9811122233",
        "giver_name": "Rahul", "giver_relation_word": "bete", "consent": True})
    assert r.status_code == 200
    await run_jobs()
    paths = [(p, b["to"]) for p, b in sidecar]
    assert ("/send/voice", "+919811122233") in paths and ("/send/text", "+919811122233") in paths


async def test_sidecar_webhook(client, fx):
    audio = base64.b64encode(b"OggS-fake").decode()
    bad = await client.post("/v1/webhooks/baileys", headers={"x-sidecar-token": "nope"},
                            json={"message_id": "m1", "from_e164": PHONE, "kind": "text", "text": "hi"})
    assert bad.status_code == 401
    ok = await client.post("/v1/webhooks/baileys", headers={"x-sidecar-token": "sidecar-token"},
                           json={"message_id": "m2", "from_e164": PHONE, "kind": "audio", "audio_b64": audio})
    assert ok.json() == {"queued": 1}
    assert fx.blobs["tmp/wa/m2.ogg"] == b"OggS-fake"
    async with session_scope() as s:
        job = (await s.execute(select(Job))).scalar_one()
        assert job.payload["media_id"] == "s3:tmp/wa/m2.ogg"
    assert await whatsapp.download_media("s3:tmp/wa/m2.ogg") == (b"OggS-fake", "audio/ogg")


async def test_status_reflects_sidecar_link(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "wa_provider", "baileys")

    async def linked():
        return {"connected": True}

    monkeypatch.setattr(whatsapp, "sidecar_status", linked)
    assert (await client.get("/v1/status")).json()["whatsapp"] is True


# ---------------------------------------------------------------- demo login (judges, no WhatsApp)


async def _unlinked():
    return {"connected": False}


async def test_demo_login_seeds_every_screen(client, fx, monkeypatch):
    monkeypatch.setattr(get_settings(), "wa_provider", "baileys")
    monkeypatch.setattr(whatsapp, "sidecar_status", _unlinked)
    r = (await client.post("/v1/auth/demo")).json()
    h = {"Authorization": f"Bearer {r['token']}"}
    assert r["status"] == "verified" and r["needs_onboarding"] is True

    home = (await client.get("/v1/home", headers=h)).json()
    assert home["day_number"] == 4 and home["greeting"].endswith("Sunita ji")
    assert {"tithi", "rahu_kaal", "reminder"} <= {t["kind"] for t in home["today"]}
    assert home["notice"] and "rahu kaal" in home["notice"]
    after = (await client.get("/v1/calls/latest", headers=h)).json()
    assert after["thought"] and after["evening_prompt"] and after["reminders"]
    groups = (await client.get("/v1/me/memories", headers=h)).json()["groups"]
    assert sum(len(g["items"]) for g in groups) == 7

    other = (await client.post("/v1/auth/demo")).json()  # each judge gets their own user
    me1 = (await client.get("/v1/me", headers=h)).json()
    me2 = (await client.get("/v1/me", headers={"Authorization": f"Bearer {other['token']}"})).json()
    assert me1["id"] != me2["id"]


async def test_demo_login_closed_while_whatsapp_is_linked(client, monkeypatch):
    async def linked():
        return {"connected": True}

    monkeypatch.setattr(get_settings(), "wa_provider", "baileys")
    monkeypatch.setattr(whatsapp, "sidecar_status", linked)
    assert (await client.post("/v1/auth/demo")).status_code == 404
    monkeypatch.setattr(get_settings(), "demo_login", True)
    assert (await client.post("/v1/auth/demo")).status_code == 200


async def test_demo_users_are_never_messaged_or_rung(client, sidecar, monkeypatch):
    from vyasa.models import Call, CallStatus
    from vyasa.services import calls

    monkeypatch.setattr(whatsapp, "sidecar_status", _unlinked)
    assert (await client.post("/v1/auth/demo")).status_code == 200
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        assert u.phone_e164.startswith("+999")
        await whatsapp.send_text(u.phone_e164, "hi")
        await whatsapp.send_voice_note(u.phone_e164, b"OGG")
        u.next_call_at = utcnow() + timedelta(minutes=1)
        await calls.schedule_due(s, utcnow())
    await run_jobs()
    assert sidecar == []  # nothing reached the WhatsApp sidecar
    async with session_scope() as s:
        cancelled = (await s.execute(select(Call).where(Call.end_reason == "demo_user"))).scalars().all()
        assert cancelled and all(c.status == CallStatus.CANCELLED for c in cancelled)
