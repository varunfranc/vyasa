"""The wisdom flow wired up: memory between calls, the L2 voice note, safety logging, turn steering."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from tests.test_flows import onboard, run_jobs, sign_in
from vyasa.db import session_scope
from vyasa.models import Job, SafetyEvent, User, WisdomEvent
from vyasa.services import wisdom as wisdom_svc
from vyasa.wisdom.engine import WisdomState


def utcnow():
    return datetime.now(UTC)


async def a_user(client):
    h = await sign_in(client)
    await onboard(client, h)
    async with session_scope() as s:
        return (await s.execute(select(User))).scalar_one().id


@pytest.fixture
def fake_claude(monkeypatch):
    seen = []

    class Messages:
        async def create(self, **kw):
            seen.append(kw["messages"][0]["content"])
            return SimpleNamespace(stop_reason="end_turn", content=[
                SimpleNamespace(type="text", text="Kal aapne bataya tha ki beta Dubai mein hai. Dhyan rakhiyega.")])

    monkeypatch.setattr(wisdom_svc, "client", lambda: SimpleNamespace(beta=SimpleNamespace(messages=Messages())))
    return seen


async def test_record_call_schedules_the_l2_note(client, fx):
    uid = await a_user(client)
    st = WisdomState(code="C1.1", slots={"who": "beta Amit", "trigger": "Dubai gaya"}, permission="yes",
                     shared_line="PURNAM")
    async with session_scope() as s:
        user = await s.get(User, uid)
        e = await wisdom_svc.record_call(s, user, None, st, utcnow())
    async with session_scope() as s:
        job = (await s.execute(select(Job).where(Job.kind == "wisdom_l2"))).scalar_one()
        assert job.payload == {"event_id": e.id} and job.run_at > utcnow() + timedelta(hours=2)
        assert (await s.get(WisdomEvent, e.id)).line_id == "PURNAM"


@pytest.mark.parametrize("state", [
    WisdomState(code="C2.1", slots={"who": "pati"}),  # fresh grief: no note
    WisdomState(code="C1.1", risk="self_harm"),  # safety: no note
])  # fmt: skip
async def test_no_l2_note_for_grief_or_safety(client, fx, state):
    uid = await a_user(client)
    async with session_scope() as s:
        await wisdom_svc.record_call(s, await s.get(User, uid), None, state, utcnow())
    async with session_scope() as s:
        assert (await s.execute(select(Job).where(Job.kind == "wisdom_l2"))).first() is None


async def test_l2_note_goes_out_only_when_it_can_be_personal(client, fx, fake_claude):
    uid = await a_user(client)
    complete = {"who": "beta Amit", "trigger": "Dubai gaya", "since": "do saal", "tried": "video call"}
    async with session_scope() as s:
        user = await s.get(User, uid)
        full = await wisdom_svc.record_call(s, user, None, WisdomState(code="C1.1", slots=complete), utcnow())
        part = await wisdom_svc.record_call(s, user, None, WisdomState(code="C1.1", slots={"who": "beta"}), utcnow())
    await run_jobs("wisdom_l2")
    async with session_scope() as s:
        sent, held = await s.get(WisdomEvent, full.id), await s.get(WisdomEvent, part.id)
        assert sent.l2_sent_at and sent.katha_id == "K_VYASA_SHUKA"
        assert held.l2_sent_at is None  # missing since/tried: asked on the next call instead
    assert len(fx.voice_notes) == 1 and "Vyas ji aur bete Shukdev" in fake_claude[0]
    assert "Kal aapne bataya tha" in fake_claude[0]


async def test_declined_story_gets_a_practical_note(client, fx, fake_claude):
    uid = await a_user(client)
    slots = {"who": "beta", "trigger": "x", "since": "y", "tried": "z"}
    async with session_scope() as s:
        e = await wisdom_svc.record_call(s, await s.get(User, uid), None,
                                         WisdomState(code="C1.1", slots=slots, permission="no"), utcnow())
    await run_jobs("wisdom_l2")
    async with session_scope() as s:
        assert (await s.get(WisdomEvent, e.id)).katha_id is None
    assert "keep it practical" in fake_claude[0]


async def test_memory_recent_promoted_and_status_check(client, fx):
    uid = await a_user(client)
    now = utcnow()
    async with session_scope() as s:
        for days_ago in (1, 3, 5):  # C3.2 on three different days in a week -> L2
            s.add(WisdomEvent(user_id=uid, code="C3.2", slots={"who": "beta"}, line_id="BG_2_47",
                              created_at=now - timedelta(days=days_ago)))
        s.add(WisdomEvent(user_id=uid, code="C1.1", slots={"who": "beta", "trigger": "Dubai"},
                          created_at=now - timedelta(hours=20)))
    async with session_scope() as s:
        mem = await wisdom_svc.load_memory(s, await s.get(User, uid), now)
    assert "BG_2_47" in mem.recent_ids and mem.promoted == {"C3.2"} and mem.faith is False
    assert "Children away" in mem.status_check and "Kab se aisa lag raha hai?" in mem.status_check


async def test_log_safety_records_and_alerts(client, fx):
    uid = await a_user(client)
    async with session_scope() as s:
        await wisdom_svc.log_safety(s, uid, None, "self_harm", "phrase", "ab jeene ka mann nahi, OTP 482913")
    async with session_scope() as s:
        ev = (await s.execute(select(SafetyEvent))).scalar_one()
        assert ev.kind == "self_harm" and "482913" not in ev.excerpt
        assert (await s.execute(select(Job).where(Job.kind == "ops_alert"))).scalar_one()


def test_agent_steering_safety_first_then_flow():
    from vyasa.agent.main import VyasJi
    from vyasa.llm.persona import PersonContext
    from vyasa.models import Language

    flagged = []
    ctx = PersonContext(name="Sunita ji", language=Language.HINGLISH, city=None, today=utcnow().date(),
                        local_time=utcnow())
    agent = VyasJi(ctx, 480, on_stage=lambda s: None, on_safety=lambda k, src, t: flagged.append((k, src)))
    assert agent._steer([("user", "Namaste")]) is None  # nothing heavy: normal call shape
    agent.wisdom.code = "C1.1"
    assert "Ek purani" not in agent._steer([("user", "ghar khaali lagta hai")])  # reflect and ask first
    note = agent._steer([("user", "सच कहूँ तो अब जीने का मन नहीं करता")])
    assert "SAFETY" in note and "14416" in note and flagged == [("self_harm", "phrase")]
    agent._steer([("user", "अब जीने का मन नहीं करता")])
    assert flagged == [("self_harm", "phrase")]  # logged once per call


def _agent():
    from vyasa.agent.main import VyasJi
    from vyasa.llm.persona import PersonContext
    from vyasa.models import Language

    ctx = PersonContext(name="Sunita ji", language=Language.HINGLISH, city=None, today=utcnow().date(),
                        local_time=utcnow())
    return VyasJi(ctx, 480, on_stage=lambda s: None)


def test_yes_to_sunaun_shares_a_repository_line_on_the_same_turn():
    """Seen live: "haan, sunaiye" arrived but the yes was only learned after the reply, so Vyasa Ji
    improvised a saying. The answer is now read from their words before steering."""
    agent = _agent()
    agent.wisdom = WisdomState(code="C1.1", slots={"who": "beta", "trigger": "Dubai gaya"}, reflected=True,
                               permission="asked")
    note = agent._steer([("user", "हाँ, सुनाइए।")])
    assert agent.wisdom.permission == "yes" and "Share this line (id PURNAM" in note


def test_questions_are_counted_by_the_agent_and_capped():
    agent = _agent()
    agent.wisdom.code = "C1.1"
    notes = [agent._steer([("user", "ghar khaali lagta hai")]) for _ in range(3)]
    assert agent.wisdom.questions_asked == 2
    assert "ask exactly one question" in notes[0] and "ask exactly one question" in notes[1]
    assert "do not guess" in notes[2]
