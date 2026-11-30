"""Judges type their number; Vyasa Ji messages a tap-to-join link. No QR, no OTP."""

import re
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from tests.test_baileys import REAL_SENDERS
from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.integrations import whatsapp
from vyasa.models import CallChannel, User
from vyasa.services import inbound, signin

JUDGE = "+919811100001"


@pytest.fixture
def wa(monkeypatch, fx):
    """Baileys on, number linked, and every number "on WhatsApp" unless a test says otherwise."""
    monkeypatch.setattr(get_settings(), "wa_provider", "baileys")
    monkeypatch.setattr(signin, "_per_ip", signin._Window())
    monkeypatch.setattr(signin, "_overall", signin._Window())
    sent: list[tuple[str, str]] = []
    state = {"exists": True}

    async def fake_sidecar(path, body):
        sent.append((body["to"], body.get("text", "")))
        return "id"

    async def on_wa(phone):
        return state["exists"]

    async def status():
        return {"connected": True, "number": "+917892249654"}

    monkeypatch.setattr(whatsapp, "_sidecar", fake_sidecar)
    monkeypatch.setattr(whatsapp, "on_whatsapp", on_wa)
    monkeypatch.setattr(whatsapp, "sidecar_status", status)
    for name, fn in REAL_SENDERS.items():
        monkeypatch.setattr(whatsapp, name, fn)
    return sent, state


def link_token(text: str) -> str:
    return re.search(r"/judiye/(\S+)", text).group(1)


async def test_tap_the_link_signs_in_both_devices(client, wa):
    sent, _ = wa
    start = await client.post("/v1/auth/phone", json={"phone": "98111 00001"})
    assert start.status_code == 200, start.text
    s = start.json()
    assert s["phone_masked"] == "+91 98111 00xxx"
    to, text = sent[-1]
    assert to == JUDGE and "https://vyasji.test/judiye/" in text and "Main Vyasa hoon" in text

    poll = {"code": s["code"], "poll_secret": s["poll_secret"]}
    assert (await client.post("/v1/auth/poll", json=poll)).json()["status"] == "pending"

    tapped = (await client.post("/v1/auth/confirm", json={"token": link_token(text)})).json()
    assert tapped["status"] == "verified" and tapped["needs_onboarding"] is True
    assert tapped["vyas_ji_number"] == "+919000000000"  # configured number wins over the linked one
    assert (await client.get("/v1/me", headers={"Authorization": f"Bearer {tapped['token']}"})).status_code == 200
    assert "Jud gaye" in sent[-1][1]

    asked = (await client.post("/v1/auth/poll", json=poll)).json()  # the laptop that asked
    assert asked["status"] == "verified" and asked["token"]
    async with session_scope() as s_:
        u = (await s_.execute(select(User))).scalar_one()
        assert u.phone_e164 == JUDGE and u.call_channel == CallChannel.PHONE and u.next_call_at


async def test_replying_on_whatsapp_also_signs_in(client, wa):
    sent, _ = wa
    s = (await client.post("/v1/auth/phone", json={"phone": JUDGE})).json()
    async with session_scope() as session:
        await inbound.handle(session, whatsapp.Inbound("m-haan", JUDGE, "text", text="Haan"), datetime.now(UTC))
    poll = (await client.post("/v1/auth/poll", json={"code": s["code"], "poll_secret": s["poll_secret"]})).json()
    assert poll["status"] == "verified" and "Jud gaye" in sent[-1][1]


async def test_errors(client, wa):
    sent, state = wa
    assert (await client.post("/v1/auth/phone", json={"phone": "1234567"})).json()["detail"] == "invalid_phone"
    state["exists"] = False
    r = await client.post("/v1/auth/phone", json={"phone": JUDGE})
    assert r.status_code == 422 and r.json()["detail"] == "not_on_whatsapp" and sent == []
    state["exists"] = True
    assert (await client.post("/v1/auth/phone", json={"phone": JUDGE})).status_code == 200
    again = await client.post("/v1/auth/phone", json={"phone": JUDGE})
    assert again.status_code == 429 and again.json()["detail"] == "too_soon" and len(sent) == 1
    assert (await client.post("/v1/auth/confirm", json={"token": "x" * 43})).status_code == 404


async def test_per_ip_limit(client, wa, monkeypatch):
    monkeypatch.setattr(signin, "PER_IP_PER_HOUR", 2)
    h = {"x-real-ip": "7.7.7.7"}
    for n in ("+919811100002", "+919811100003"):
        assert (await client.post("/v1/auth/phone", json={"phone": n}, headers=h)).status_code == 200
    r = await client.post("/v1/auth/phone", json={"phone": "+919811100004"}, headers=h)
    assert r.status_code == 429 and r.json()["detail"] == "rate_limited"


async def test_signup_link_uses_the_linked_number_when_none_is_configured(client, wa, monkeypatch):
    monkeypatch.setattr(get_settings(), "wa_business_number", "")
    link = (await client.post("/v1/auth/start", json={})).json()["wa_link"]
    assert link.startswith("https://wa.me/917892249654?text=Namaste%20Vyasa%20Ji%20")
