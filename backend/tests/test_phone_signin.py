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


async def onboarded_account(phone: str = JUDGE) -> None:
    """A number that already has a finished account: signing in to it must be proven on WhatsApp."""
    async with session_scope() as s:
        s.add(User(phone_e164=phone, display_name="Sunita ji", onboarded_at=datetime.now(UTC)))


async def test_new_number_goes_straight_to_onboarding_without_a_message(client, wa):
    sent, _ = wa
    r = (await client.post("/v1/auth/phone", json={"phone": "98111 00001", "instant": True})).json()
    assert r["status"] == "verified" and r["needs_onboarding"] is True and r["token"] and sent == []
    assert r["phone_masked"] == "+91 98111 00xxx" and r["code"] is None
    me = await client.get("/v1/me", headers={"Authorization": f"Bearer {r['token']}"})
    assert me.status_code == 200 and me.json()["onboarded"] is False


async def test_unfinished_account_also_goes_straight_in(client, wa):
    sent, _ = wa
    first = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()
    again = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()  # left before onboarding
    assert first["status"] == again["status"] == "verified" and sent == []


async def test_tap_the_link_signs_in_both_devices(client, wa):
    sent, _ = wa
    await onboarded_account()
    start = await client.post("/v1/auth/phone", json={"phone": "98111 00001"})
    assert start.status_code == 200, start.text
    s = start.json()
    assert s["status"] == "pending" and s["phone_masked"] == "+91 98111 00xxx"
    to, text = sent[-1]
    assert to == JUDGE and "https://vyasji.test/judiye/" in text and "main Vyasa" in text

    poll = {"code": s["code"], "poll_secret": s["poll_secret"]}
    assert (await client.post("/v1/auth/poll", json=poll)).json()["status"] == "pending"

    tapped = (await client.post("/v1/auth/confirm", json={"token": link_token(text)})).json()
    assert tapped["status"] == "verified" and tapped["needs_onboarding"] is False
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
    await onboarded_account()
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
    await onboarded_account()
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


# ---------------------------------------------------------------- after onboarding: the WhatsApp welcome


async def test_welcome_after_onboarding_has_summary_time_and_a_repository_tip(client, wa, monkeypatch):
    from tests.test_flows import run_jobs
    from vyasa.services import welcome

    sent, _ = wa

    async def reading(name, shared, faith):
        assert any("Bachchon ki chinta" in s for s in shared)
        return welcome.Reading(code="C3.5", summary="Aap bachchon ki fikar mann mein rakhte hain.")

    monkeypatch.setattr(welcome, "read_onboarding", reading)
    token = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    r = await client.post("/v1/me/onboarding", headers=h, json={
        "name": "Varun.", "on_mind": "Bachchon ki chinta", "comfort": "Subah ki sair", "call_time": "06:30",
        "wants_panchang": False})
    assert r.json()["display_name"] == "Varun"  # "Varun." from speech-to-text, trimmed
    assert sent == []  # nothing before onboarding is done
    await run_jobs("welcome_whatsapp")
    to, text = sent[-1]
    assert to == JUDGE and text.startswith("Namaste Varun 🙏 Main Vyasa.")
    assert "subah 6:30 baje" in text
    # Gentler (Varun, 30 Nov): what they shared is not repeated back, and no opt-out in the first hello.
    assert "bachchon ki fikar" not in text and "BAND" not in text
    assert "Aapka haq sirf karm par hai" in text  # BG_2_47: the first allowed line for C3.5 without faith
    await client.post("/v1/me/onboarding", headers=h, json={"name": "Varun", "call_time": "07:00"})
    await run_jobs("welcome_whatsapp")
    assert len(sent) == 1  # sent once, not on every edit


async def test_welcome_still_goes_out_when_claude_is_unavailable(client, wa, monkeypatch):
    from tests.test_flows import run_jobs
    from vyasa.services import welcome

    sent, _ = wa

    async def down(*a):
        return None

    monkeypatch.setattr(welcome, "read_onboarding", down)
    token = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()["token"]
    await client.post("/v1/me/onboarding", headers={"Authorization": f"Bearer {token}"},
                      json={"name": "Varun", "on_mind": "kuch nahi", "call_time": "07:00"})
    await run_jobs("welcome_whatsapp")
    assert "Namaste Varun" in sent[-1][1] and "Aaj ke liye ek baat" not in sent[-1][1]


async def test_no_ring_channel_means_a_whatsapp_nudge_at_call_time(client, wa):
    from datetime import timedelta

    from tests.test_flows import run_jobs
    from vyasa.models import Call, CallStatus
    from vyasa.services import calls

    sent, _ = wa
    token = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()["token"]
    await client.post("/v1/me/onboarding", headers={"Authorization": f"Bearer {token}"},
                      json={"name": "Varun", "call_time": "07:00"})
    await run_jobs("welcome_whatsapp")
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        u.next_call_at = datetime.now(UTC) + timedelta(minutes=1)
        await calls.schedule_due(s, datetime.now(UTC))
    await run_jobs("dispatch_call")
    to, text = sent[-1]
    assert to == JUDGE and "Baat karne ka samay ho gaya" in text and "https://vyasji.test/home" in text
    assert "BAND" in text  # the first nudge says how to stop
    async with session_scope() as s:
        c = (await s.execute(select(Call))).scalar_one()
        assert c.status == CallStatus.CANCELLED and c.end_reason == "whatsapp_nudge"
        u = (await s.execute(select(User))).scalar_one()
        u.next_call_at = datetime.now(UTC) + timedelta(minutes=1)
        await calls.schedule_due(s, datetime.now(UTC))
    await run_jobs("dispatch_call")
    assert "Baat karne ka samay ho gaya" in sent[-1][1] and "BAND" not in sent[-1][1]  # only once


async def test_older_clients_without_instant_keep_the_message_flow(client, wa):
    sent, _ = wa
    r = (await client.post("/v1/auth/phone", json={"phone": JUDGE})).json()
    assert r["status"] == "pending" and r["code"] and r["poll_secret"] and len(sent) == 1


async def test_onboarding_keeps_days_and_comfort_as_memories(client, wa):
    from vyasa.models import Memory

    token = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()["token"]
    await client.post("/v1/me/onboarding", headers={"Authorization": f"Bearer {token}"}, json={
        "name": "Varun", "on_mind": "Achhe beet rahe hain", "comfort": "Bhajan, sangeet", "call_time": "06:30"})
    async with session_scope() as s:
        texts = set((await s.execute(select(Memory.text))).scalars())
    assert {"Aajkal din: Achhe beet rahe hain", "Sukoon milta hai: Bhajan, sangeet"} <= texts


async def test_time_comes_after_the_first_call_and_triggers_the_welcome(client, wa):
    """Onboarding no longer asks the time; it is chosen after the first call, and only then does the
    WhatsApp welcome (which names the time) go out, once."""
    from tests.test_flows import run_jobs

    sent, _ = wa
    token = (await client.post("/v1/auth/phone", json={"phone": JUDGE, "instant": True})).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    me = (await client.post("/v1/me/onboarding", headers=h, json={"name": "Varun", "on_mind": "Achhe beet rahe"})).json()
    assert me["call_time"] is None and me["next_call_at"] is None  # no daily calls until a time is chosen
    await run_jobs("welcome_whatsapp")
    assert sent == []  # no welcome yet

    me = (await client.patch("/v1/me/settings", headers=h, json={"call_time": "07:30"})).json()
    assert me["call_time"].startswith("07:30") and me["next_call_at"] is not None
    await run_jobs("welcome_whatsapp")
    assert len(sent) == 1 and "subah 7:30 baje" in sent[-1][1]

    await client.patch("/v1/me/settings", headers=h, json={"call_time": "06:00"})
    await run_jobs("welcome_whatsapp")
    assert len(sent) == 1  # changing the time later sends nothing new
