"""Judges' copies send the welcome from Vyasa Ji's real number through the live server (relay)."""

from datetime import time

import pytest

from vyasa.api.routes import relay as relay_route
from vyasa.config import get_settings
from vyasa.integrations import whatsapp
from vyasa.services import welcome

KEY = get_settings().wa_relay_key
JUDGE = "+919811100002"


@pytest.fixture
def live(monkeypatch):
    """This server holds the linked number (baileys); sends are captured, limits reset."""
    monkeypatch.setattr(get_settings(), "wa_provider", "baileys")
    monkeypatch.setattr(relay_route, "_per_phone", relay_route._DayWindow())
    monkeypatch.setattr(relay_route, "_overall", relay_route._DayWindow())
    sent: list[tuple[str, str]] = []

    async def fake_sidecar(path, body):
        sent.append((body["to"], body.get("text", "")))
        return "id"

    monkeypatch.setattr(whatsapp, "_sidecar", fake_sidecar)
    return sent


def post(client, key=KEY, **body):
    payload = {"phone": JUDGE, "name": "Sunita", "call_time": "06:30", "language": "hinglish"} | body
    return client.post("/v1/relay/welcome", json=payload, headers={"x-relay-key": key} if key else {})


async def test_sends_its_own_fixed_welcome(client, live):
    r = await post(client)
    assert r.status_code == 202 and r.json() == {"status": "sent"}
    to, text = live[-1]
    assert to == JUDGE and text.startswith("Namaste Sunita 🙏 Main Vyasa.")
    assert "subah 6:30 baje app mein milte hain" in text and "Aaj ke liye ek achhi baat" in text
    assert "link bhejunga" not in text  # the live server will not send a judge's copy its morning link


async def test_name_cannot_smuggle_links_or_numbers(client, live):
    await post(client, name="Sunita http://spam.example 9999 <b>")
    text = live[-1][1]
    assert "://" not in text and "spam.example" not in text and "9999" not in text and "<b>" not in text


async def test_key_and_targets_are_checked(client, live):
    assert (await post(client, key=None)).status_code == 401
    assert (await post(client, key="wrong")).status_code == 401
    assert (await post(client, phone="12")).status_code == 422
    r = await post(client, phone="+999000000123")  # demo numbers (no such country) are never messaged
    assert r.status_code == 422 and live == []


async def test_capped_per_number_and_per_day(client, live, monkeypatch):
    assert (await post(client)).status_code == 202
    assert (await post(client)).status_code == 202
    assert (await post(client)).status_code == 429  # third welcome to the same number in a day
    monkeypatch.setattr(get_settings(), "wa_relay_per_day", 3)
    assert (await post(client, phone="+919811100003")).status_code == 202
    assert (await post(client, phone="+919811100004")).status_code == 429  # daily cap across numbers


async def test_a_relaying_copy_never_relays_onwards(client, live, monkeypatch):
    monkeypatch.setattr(get_settings(), "wa_provider", "relay")
    assert (await post(client)).status_code == 404


async def test_relay_mode_sends_only_the_welcome(monkeypatch):
    monkeypatch.setattr(get_settings(), "wa_provider", "relay")
    calls = []

    async def no_sidecar(path, body):
        calls.append(path)
        return "id"

    monkeypatch.setattr(whatsapp, "_sidecar", no_sidecar)
    assert await whatsapp.send_text(JUDGE, "reminder") == ""
    assert await whatsapp.send_voice_note(JUDGE, b"ogg") == ""
    assert await whatsapp.send_template(JUDGE, "vyasji_sandesh", ["Sunita"]) == ""
    assert calls == []

    asked = {}

    class FakeResponse:
        status_code = 202

        def json(self):
            return {"status": "sent"}

    class FakeClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, json, headers):
            asked.update(url=url, json=json, headers=headers)
            return FakeResponse()

    monkeypatch.setattr(whatsapp.httpx, "AsyncClient", FakeClient)
    note = await whatsapp.relay_welcome(JUDGE, "Sunita ji", time(6, 30), "hinglish")
    assert note == "relayed: sent"
    assert asked["url"] == get_settings().wa_relay_url and asked["headers"] == {"x-relay-key": KEY}
    assert asked["json"] == {"phone": JUDGE, "name": "Sunita ji", "language": "hinglish", "call_time": "06:30"}


def test_relayed_text_differs_from_the_live_welcome():
    live_text = welcome.compose("Sunita", time(7, 0), None, None)
    relayed = welcome.compose("Sunita", time(7, 0), None, None, from_app_link=False)
    assert "link bhejunga" in live_text and "link bhejunga" not in relayed
    assert "dhanyavaad" in relayed and "app mein milte hain" in relayed
