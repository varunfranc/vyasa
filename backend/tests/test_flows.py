"""End-to-end flows through the API, services and job handlers, on a real Postgres.
External services (WhatsApp, LiveKit, Sarvam, Claude) are faked by the `fx` fixture."""

import hashlib
import hmac
import json
from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy import func, select

from vyasa.db import session_scope
from vyasa.integrations import whatsapp
from vyasa.llm.extraction import CallExtraction, NewMemory, NewReminder
from vyasa.models import (
    Call,
    CallChannel,
    CallKind,
    CallStatus,
    Gift,
    Job,
    JobStatus,
    Memory,
    PendingVoiceNote,
    Reminder,
    ReminderStatus,
    User,
    UserStatus,
)
from vyasa.services import calls, inbound, jobs
from vyasa.worker import handlers
from vyasa.worker import main as worker

PHONE = "+919839012345"


def utcnow():
    return datetime.now(UTC)


async def wa_in(text=None, phone=PHONE, kind="text", mid=None):
    msg = whatsapp.Inbound(mid or f"m{utcnow().timestamp()}", phone, kind, text=text)
    async with session_scope() as s:
        await inbound.handle(s, msg, utcnow())


async def sign_in(client, phone=PHONE) -> dict:
    start = (await client.post("/v1/auth/start", json={})).json()
    assert start["wa_link"].startswith("https://wa.me/919000000000?text=Namaste%20Vyasa%20Ji%20")
    pending = (await client.post("/v1/auth/poll", json={"code": start["code"], "poll_secret": start["poll_secret"]})).json()
    assert pending["status"] == "pending"
    await wa_in(f"Namaste Vyasa Ji {start['code']}", phone=phone)
    done = (await client.post("/v1/auth/poll", json={"code": start["code"], "poll_secret": start["poll_secret"]})).json()
    assert done["status"] == "verified"
    return {"Authorization": f"Bearer {done['token']}"}


async def onboard(client, h, call_time="06:30"):
    r = await client.post("/v1/me/onboarding", headers=h, json={
        "name": "Sunita ji", "city": "Lucknow", "household": "Pati aur beti", "morning": "Chai aur puja",
        "on_mind": "Kuch khaas nahi", "call_time": call_time, "wants_panchang": True})
    assert r.status_code == 200, r.text
    await run_jobs("welcome_whatsapp")  # the welcome goes out right after onboarding
    return r.json()


async def run_jobs(kind=None):
    ran = []
    while batch := await jobs.claim(utcnow() + timedelta(days=1), limit=20):
        for job_id, k, payload, _ in batch:
            if kind and k != kind:
                await jobs.finish(job_id)
                continue
            ran.append((k, await jobs.run_one(job_id, k, payload, utcnow())))
    return ran


# ---------------------------------------------------------------- signup


async def test_whatsapp_signup_and_poll_is_single_use(client, fx):
    start = (await client.post("/v1/auth/start", json={})).json()
    await wa_in(f"namaste vyas ji {start['code'].lower()}")
    body = {"code": start["code"], "poll_secret": start["poll_secret"]}
    first = (await client.post("/v1/auth/poll", json=body)).json()
    assert first["status"] == "verified" and first["phone_masked"] == "+91 98390 12xxx"
    assert first["needs_onboarding"] is True
    assert (await client.post("/v1/auth/poll", json=body)).json()["status"] == "expired"
    assert "Jud gaye" in fx.texts[-1][1]
    wrong = await client.post("/v1/auth/poll", json={"code": start["code"], "poll_secret": "nope"})
    assert wrong.json()["status"] == "expired"


async def test_whatsapp_only_signup_gets_a_phone_call_by_default(client, fx):
    await sign_in(client)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        assert u.call_time == time(7, 0) and u.call_channel == CallChannel.PHONE and u.next_call_at


async def test_unknown_sender_gets_welcome_not_an_account(client, fx):
    await wa_in("hello", phone="+919811111111")
    async with session_scope() as s:
        assert (await s.execute(select(func.count(User.id)))).scalar() == 0
    assert "judiye" in fx.texts[-1][1]


async def test_requires_auth(client):
    assert (await client.get("/v1/me")).status_code == 401
    assert (await client.get("/v1/me", headers={"Authorization": "Bearer junk"})).status_code == 401


# ---------------------------------------------------------------- onboarding, settings, memories


async def test_onboarding_saves_memories_and_schedules(client, fx):
    h = await sign_in(client)
    me = await onboard(client, h)
    assert me["display_name"] == "Sunita ji" and me["onboarded"] and me["next_call_at"]
    mems = (await client.get("/v1/me/memories", headers=h)).json()["groups"]
    texts = [i["text"] for g in mems for i in g["items"]]
    assert "Ghar mein: Pati aur beti" in texts and not any("Kuch khaas" in t for t in texts)

    r = await client.patch("/v1/me/settings", headers=h, json={"days": [False] * 7})
    assert r.json()["next_call_at"] is None
    r = await client.patch("/v1/me/settings", headers=h, json={"days": [True] * 7, "call_time": "07:30",
                                                              "include_rahu_kaal": True})
    assert r.json()["call_time"] == "07:30:00" and r.json()["next_call_at"]


async def test_forget_one_and_all(client, fx):
    h = await sign_in(client)
    await onboard(client, h)
    groups = (await client.get("/v1/me/memories", headers=h)).json()["groups"]
    first = groups[0]["items"][0]["id"]
    assert (await client.delete(f"/v1/me/memories/{first}", headers=h)).status_code == 204
    assert (await client.delete(f"/v1/me/memories/{first}", headers=h)).status_code == 404
    assert (await client.delete("/v1/me/memories", headers=h)).status_code == 204
    assert (await client.get("/v1/me/memories", headers=h)).json()["groups"] == []


async def test_home(client, fx):
    h = await sign_in(client)
    await onboard(client, h)
    await client.patch("/v1/me/settings", headers=h, json={"include_rahu_kaal": True})
    await client.put("/internal/festivals", headers={"Authorization": "Bearer internal-token"},
                     json=[{"on_date": (utcnow() + timedelta(days=2)).astimezone().date().isoformat(), "name": "Diwali"}])
    home = (await client.get("/v1/home", headers=h)).json()
    kinds = [t["kind"] for t in home["today"]]
    assert "tithi" in kinds and "rahu_kaal" in kinds
    assert home["greeting"].endswith("Sunita ji") and home["next_call_label"].endswith("par milte hain")
    assert home["festival_nudge"] and "Diwali" in home["festival_nudge"]
    assert (await client.put("/internal/festivals", json=[])).status_code == 403


# ---------------------------------------------------------------- scheduling and the call lifecycle


async def make_due_user(client, fx, push=True):
    h = await sign_in(client)
    await onboard(client, h)
    if push:
        await client.put("/v1/me/push-token", headers=h, json={"token": "fcm-token-123456"})
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        u.next_call_at = utcnow() + timedelta(minutes=2)
    return h


async def test_scheduler_creates_one_call_and_dispatch_rings_the_app(client, fx):
    h = await make_due_user(client, fx)
    async with session_scope() as s:
        assert await calls.schedule_due(s, utcnow()) == 1
    async with session_scope() as s:
        assert await calls.schedule_due(s, utcnow()) == 0  # idempotent: next slot is tomorrow
        user = (await s.execute(select(User))).scalar_one()
        assert user.next_call_at > utcnow() + timedelta(hours=12)
    assert await run_jobs() == [("dispatch_call", True)]
    async with session_scope() as s:
        call = (await s.execute(select(Call))).scalar_one()
        assert call.status == CallStatus.RINGING and call.channel == CallChannel.APP and call.room_name
    assert fx.rooms[0][0] == call.id and fx.pushes == [call.id]

    joined = (await client.post(f"/v1/calls/{call.id}/answer", headers=h)).json()
    assert joined["room"] == call.room_name and joined["token"]


async def test_no_push_token_falls_back_to_phone(client, fx):
    await make_due_user(client, fx, push=False)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        u.call_channel = CallChannel.APP
        await calls.schedule_due(s, utcnow())
    await run_jobs()
    async with session_scope() as s:
        assert (await s.execute(select(Call))).scalar_one().channel == CallChannel.PHONE
    assert fx.pushes == []


async def test_trial_over_stops_scheduling(client, fx):
    await make_due_user(client, fx)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        u.trial_started_at = utcnow() - timedelta(days=30)
        assert await calls.schedule_due(s, utcnow()) == 0
        assert u.next_call_at is None


async def test_missed_call_retries_once(client, fx):
    await make_due_user(client, fx)
    async with session_scope() as s:
        await calls.schedule_due(s, utcnow())
    await run_jobs()
    async with session_scope() as s:
        call = (await s.execute(select(Call))).scalar_one()
        await calls.mark_missed(s, call.id, utcnow(), "no_answer")
    async with session_scope() as s:
        retry = (await s.execute(select(Call).where(Call.kind == CallKind.RETRY))).scalar_one()
        assert retry.attempt == 2
    await run_jobs()
    async with session_scope() as s:
        await calls.mark_missed(s, retry.id, utcnow(), "no_answer")
    async with session_scope() as s:
        assert (await s.execute(select(func.count(Call.id)))).scalar() == 2  # no third attempt


async def test_snooze_once(client, fx):
    h = await make_due_user(client, fx)
    async with session_scope() as s:
        await calls.schedule_due(s, utcnow())
    await run_jobs()
    async with session_scope() as s:
        call = (await s.execute(select(Call))).scalar_one()
    r = await client.post(f"/v1/calls/{call.id}/snooze", headers=h)
    assert r.status_code == 200, r.text
    retry_id = r.json()["retry_call_id"]
    await run_jobs()
    r2 = await client.post(f"/v1/calls/{retry_id}/snooze", headers=h)
    assert r2.status_code == 409


async def test_on_demand_call_is_not_duplicated(client, fx):
    h = await sign_in(client)
    await onboard(client, h)
    a = (await client.post("/v1/calls", headers=h)).json()
    b = (await client.post("/v1/calls", headers=h)).json()
    assert a["call_id"] == b["call_id"] and len(fx.rooms) == 1
    home = (await client.get("/v1/home", headers=h)).json()
    assert home["live_call_id"] == a["call_id"]


async def test_stuck_call_is_replaced_not_reused(client, fx):
    """A deploy restarted the agent mid-call; the call stayed in_progress with nobody in the room.
    "Abhi baat kijiye" must start a fresh call, not rejoin the empty room (seen live, 30 Nov)."""
    h = await sign_in(client)
    first = (await client.post("/v1/calls", headers=h)).json()
    async with session_scope() as s:
        c = await s.get(Call, first["call_id"])
        c.status, c.started_at = CallStatus.IN_PROGRESS, utcnow() - timedelta(minutes=8)
        c.ringing_at = utcnow() - timedelta(minutes=8)
    second = (await client.post("/v1/calls", headers=h)).json()
    assert second["call_id"] != first["call_id"] and len(fx.rooms) == 2
    async with session_scope() as s:
        old = await s.get(Call, first["call_id"])
        assert old.status == CallStatus.FAILED and old.end_reason == "superseded"


def test_agent_session_has_an_llm_for_livekit():
    """LiveKit 1.9 refuses generate_reply() and skips user turns without an LLM on the session,
    even though llm_node does the real work (the agent stayed silent live, 30 Nov)."""
    import inspect

    from livekit.agents import llm

    from vyasa.agent import main as agent_main

    assert issubclass(agent_main.ClaudeViaLLMNode, llm.LLM)
    agent_main.ClaudeViaLLMNode()  # constructible: chat() is the only abstract method
    assert "llm=ClaudeViaLLMNode()" in inspect.getsource(agent_main.entrypoint)


async def test_cannot_touch_someone_elses_call(client, fx):
    h1 = await sign_in(client)
    call_id = (await client.post("/v1/calls", headers=h1)).json()["call_id"]
    h2 = await sign_in(client, phone="+919811122233")
    assert (await client.post(f"/v1/calls/{call_id}/answer", headers=h2)).status_code == 404
    assert (await client.get(f"/v1/calls/{call_id}", headers=h2)).status_code == 404


async def test_completed_call_runs_post_call(client, fx, monkeypatch):
    h = await sign_in(client)
    await onboard(client, h)
    call_id = (await client.post("/v1/calls", headers=h)).json()["call_id"]
    async with session_scope() as s:
        mem_id = (await s.execute(select(Memory.id).limit(1))).scalar()
        await calls.mark_in_progress(s, call_id, utcnow())
    tomorrow = (utcnow() + timedelta(days=1)).astimezone().strftime("%Y-%m-%d")
    seen = {}

    async def fake_extract(turns, mems, language, local_now):
        seen["turns"] = turns
        return CallExtraction(
            preferred_name=None, city=None, thought_of_day="Purani aadatein ghar ki neev hoti hain.",
            evening_prompt="Maa ke haath ka kaunsa khaana yaad aata hai?",
            new_memories=[NewMemory(category="parivar", text="Beti Riya, 12 saal, roz chaar baje tuition")],
            forget_memory_ids=[mem_id], reminders=[NewReminder(text="Riya ko tuition se lena", due_local=f"{tomorrow}T16:00")],
            asked_rahu_kaal=True, wants_calls_stopped=False, wellbeing="ok",
        )

    monkeypatch.setattr(handlers, "extract_call", fake_extract)
    async with session_scope() as s:
        await calls.mark_completed(s, call_id, [("vyas", "Suprabhat Sunita ji."),
                                                 ("user", "Mera OTP 482913 hai")], utcnow(), "complete")
    assert await run_jobs() == [("post_call", True)]
    assert "482913" not in seen["turns"][1][1]  # scrubbed before storage

    after = (await client.get("/v1/calls/latest", headers=h)).json()
    assert after["thought"].startswith("Purani") and after["reminders"][0]["remind_at"] == "15:30"
    assert after["day_number"] == 1
    async with session_scope() as s:
        user = (await s.execute(select(User))).scalar_one()
        assert user.trial_started_at is not None and user.rahu_kaal_asks == 1
        assert await s.get(Memory, mem_id) is None
        assert (await s.execute(select(Reminder))).scalar_one().status == ReminderStatus.PENDING


async def test_crisis_flag_alerts_ops(client, fx, monkeypatch):
    h = await sign_in(client)
    call_id = (await client.post("/v1/calls", headers=h)).json()["call_id"]
    alerts = []

    async def fake_extract(*a):
        return CallExtraction(preferred_name="Ramesh ji", city="Kanpur", thought_of_day=None, evening_prompt=None,
                              new_memories=[], forget_memory_ids=[], reminders=[], asked_rahu_kaal=False,
                              wants_calls_stopped=True, wellbeing="crisis")

    async def fake_alert(text):
        alerts.append(text)

    monkeypatch.setattr(handlers, "extract_call", fake_extract)
    monkeypatch.setattr(handlers, "ops_alert", fake_alert)
    async with session_scope() as s:
        await calls.mark_completed(s, call_id, [("user", "...")], utcnow(), "complete")
    await run_jobs()
    assert alerts and "BAND" in fx.texts[-1][1]
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        assert u.display_name == "Ramesh ji" and u.city == "Kanpur" and u.status == UserStatus.ACTIVE


# ---------------------------------------------------------------- reminders and the WhatsApp window


async def test_reminder_outside_window_waits_for_suniye(client, fx):
    await sign_in(client)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        u.wa_last_inbound_at = utcnow() - timedelta(days=2)
        s.add(Reminder(user_id=u.id, text="Riya ko lena", due_at=utcnow() + timedelta(minutes=30),
                       remind_at=utcnow() - timedelta(seconds=1), source="app"))
    await worker.queue_due_reminders(utcnow())
    await worker.queue_due_reminders(utcnow())  # dedupe: still one job
    assert await run_jobs() == [("reminder", True)]
    assert fx.templates[-1][1] == "vyasji_sandesh" and fx.voice_notes == []
    await wa_in("Suniye", kind="button")
    assert fx.voice_notes == [PHONE]
    async with session_scope() as s:
        assert (await s.execute(select(PendingVoiceNote))).scalar_one().delivered_at is not None


async def test_stale_reminder_is_dropped(client, fx):
    await sign_in(client)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        s.add(Reminder(user_id=u.id, text="x", due_at=utcnow() - timedelta(hours=3),
                       remind_at=utcnow() - timedelta(hours=4), source="app"))
    await worker.queue_due_reminders(utcnow())
    async with session_scope() as s:
        assert (await s.execute(select(Reminder))).scalar_one().status == ReminderStatus.FAILED


async def test_band_and_shuru(client, fx):
    await sign_in(client)
    await wa_in("BAND")
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        assert u.status == UserStatus.PAUSED and u.next_call_at is None
    await wa_in("shuru")
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        assert u.status == UserStatus.ACTIVE and u.next_call_at is not None


async def test_duplicate_webhook_message_handled_once(client, fx):
    await sign_in(client)
    await wa_in("BAND", mid="dup-1")
    await wa_in("shuru", mid="dup-1")  # same id: ignored
    async with session_scope() as s:
        assert (await s.execute(select(User))).scalar_one().status == UserStatus.PAUSED


# ---------------------------------------------------------------- blessings and gifts


async def test_blessing_and_public_landing(client, fx, monkeypatch):
    from vyasa.services import blessings

    async def fake_write(sender, recipient, occasion, language, extra):
        return f"{recipient}, aapka har din sukoon se shuru ho."

    monkeypatch.setattr(blessings, "write_blessing", fake_write)
    h = await sign_in(client)
    await onboard(client, h)
    b = (await client.post("/v1/blessings", headers=h, json={"recipient_name": "Gupta ji", "occasion": "janamdin"})).json()
    assert b["share_url"] == f"https://vyasji.test/b/{b['slug']}"
    await run_jobs()
    assert fx.voice_notes == [PHONE] and b["share_url"] in fx.texts[-1][1]
    pub = await client.get(f"/v1/public/blessings/{b['slug']}")
    assert pub.status_code == 200
    assert pub.json()["sender_name"] == "Sunita ji" and "98390" not in pub.text
    assert (await client.get("/v1/public/blessings/nope")).status_code == 404


async def test_gift_to_parent(client, fx, monkeypatch):
    h = await sign_in(client)
    body = {"relation": "Mummy", "recipient_name": "Kamla", "recipient_phone": "98111 22233",
            "giver_name": "Rahul", "giver_relation_word": "bete", "consent": True}
    assert (await client.post("/v1/gifts", headers=h, json=body | {"consent": False})).status_code == 422
    r = await client.post("/v1/gifts", headers=h, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["intro_text"].startswith("Namaste Kamla ji. Aapke bete Rahul ne mujhe")
    await run_jobs()
    assert fx.templates[-1][0] == "+919811122233" and fx.templates[-1][1] == "vyasji_gift_intro"
    async with session_scope() as s:
        mom = (await s.execute(select(User).where(User.phone_e164 == "+919811122233"))).scalar_one()
        assert mom.status == UserStatus.INVITED and mom.call_channel == CallChannel.PHONE
        assert mom.call_time == time(7, 0) and mom.next_call_at
        call = Call(user_id=mom.id, kind=CallKind.SCHEDULED, channel=CallChannel.PHONE,
                    status=CallStatus.IN_PROGRESS, scheduled_for=utcnow(), started_at=utcnow())
        s.add(call)
        await s.flush()
        await calls.mark_completed(s, call.id, [], utcnow(), "complete")
    ran = await run_jobs()
    assert ("gift_first_call", True) in ran
    assert fx.templates[-1][0] == PHONE and fx.templates[-1][1] == "vyasji_gift_first_call"
    async with session_scope() as s:
        assert (await s.execute(select(Gift))).scalar_one().first_call_notified_at is not None


async def test_gift_cap(client, fx, monkeypatch):
    monkeypatch.setattr("vyasa.api.routes.sharing.get_settings",
                        lambda: type("S", (), {"gifts_per_day": 1, "trial_days": 21})())
    h = await sign_in(client)
    body = {"relation": "Papa", "recipient_name": "Ram", "recipient_phone": "9811122233", "giver_name": "R",
            "consent": True}
    assert (await client.post("/v1/gifts", headers=h, json=body)).status_code == 200
    assert (await client.post("/v1/gifts", headers=h, json=body | {"recipient_phone": "9811122244"})).status_code == 429


# ---------------------------------------------------------------- webhooks and the job queue


def signed(body: bytes) -> dict:
    return {"x-hub-signature-256": "sha256=" + hmac.new(b"test-secret", body, hashlib.sha256).hexdigest(),
            "content-type": "application/json"}


async def test_whatsapp_webhook(client, fx):
    v = await client.get("/v1/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me",
                                                          "hub.challenge": "42"})
    assert v.text == "42"
    payload = {"entry": [{"changes": [{"value": {"messages": [
        {"from": "919839012345", "id": "wamid.1", "type": "text", "text": {"body": "hi"}}]}}]}]}
    raw = json.dumps(payload).encode()
    assert (await client.post("/v1/webhooks/whatsapp", content=raw, headers={"content-type": "application/json"})).status_code == 401
    r = await client.post("/v1/webhooks/whatsapp", content=raw, headers=signed(raw))
    assert r.json() == {"queued": 1}
    r = await client.post("/v1/webhooks/whatsapp", content=raw, headers=signed(raw))
    async with session_scope() as s:
        assert (await s.execute(select(func.count(Job.id)))).scalar() == 1  # retried delivery deduped


async def test_job_backoff_then_dead(fx):
    calls_made = []

    @jobs.handler("boom")
    async def boom(p):
        calls_made.append(p)
        raise RuntimeError("nope")

    async with session_scope() as s:
        await jobs.enqueue(s, "boom", {"x": 1}, max_attempts=2)
    for _ in range(2):
        batch = await jobs.claim(utcnow() + timedelta(hours=2))
        assert len(batch) == 1
        await jobs.run_one(*batch[0][:3], utcnow())
    async with session_scope() as s:
        job = (await s.execute(select(Job))).scalar_one()
        assert job.status == JobStatus.DEAD and "nope" in job.last_error and len(calls_made) == 2


async def test_delete_account(client, fx):
    h = await sign_in(client)
    await onboard(client, h)
    assert (await client.delete("/v1/me", headers=h)).status_code == 202
    assert (await client.get("/v1/me", headers=h)).status_code == 401
    await run_jobs()
    async with session_scope() as s:
        assert (await s.execute(select(func.count(User.id)))).scalar() == 0
        assert (await s.execute(select(func.count(Memory.id)))).scalar() == 0


@pytest.mark.parametrize("stale_status", [CallStatus.RINGING, CallStatus.IN_PROGRESS])
async def test_sweep_stale_calls(client, fx, stale_status):
    await sign_in(client)
    async with session_scope() as s:
        u = (await s.execute(select(User))).scalar_one()
        old = utcnow() - timedelta(hours=1)
        s.add(Call(user_id=u.id, kind=CallKind.ON_DEMAND, channel=CallChannel.APP, status=stale_status,
                   scheduled_for=old, ringing_at=old, started_at=old))
    async with session_scope() as s:
        assert await calls.sweep_stale(s, utcnow()) == 1


async def test_status_reports_booleans_only(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = (await client.get("/v1/status")).json()
    assert r == {"llm": False, "stt": False, "tts": False, "whatsapp": False, "livekit": True}
