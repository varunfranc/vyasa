"""The call opening: counted breath, then a repository thought, then a question about their day."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from tests.test_flows import onboard, sign_in
from vyasa.agent import breath
from vyasa.db import session_scope
from vyasa.models import Language, User, WisdomEvent
from vyasa.services import wisdom as wisdom_svc
from vyasa.wisdom.catalog import catalog
from vyasa.wisdom.opening import GENERAL_LINES, opening_directive, pick_daily_line

CAT = catalog()


class TestBreathScript:
    def test_counts_are_four_two_six_at_an_elders_pace(self):
        segs = breath.script(Language.HINGLISH, rounds=1, name="Varun जी")
        texts = [t for t, _ in segs]
        assert texts[0] == "नमस्ते Varun जी।" and "साँस लेते हैं" in texts[1]
        i_in, i_hold, i_out = texts.index("साँस अंदर लीजिए।"), texts.index("रोकिए।"), texts.index("अब धीरे-धीरे बाहर छोड़िए।")
        assert texts[i_in + 1:i_hold] == ["एक", "दो", "तीन", "चार"]
        assert texts[i_hold + 1:i_out] == ["एक", "दो"]
        assert texts[i_out + 1:i_out + 7] == ["एक", "दो", "तीन", "चार", "पाँच", "छह"]
        assert all(beat == breath.COUNT_BEAT for t, beat in segs if t in breath.COUNTS[Language.HINGLISH])
        assert all(beat >= breath.PAUSE for t, beat in segs if t and t not in breath.COUNTS[Language.HINGLISH])

    def test_rounds(self):
        one = [t for t, _ in breath.script(Language.HINDI, 1)].count("साँस अंदर लीजिए।")
        two = breath.script(Language.HINDI, 2)
        assert one == 1 and [t for t, _ in two].count("साँस अंदर लीजिए।") == 2 and ("एक बार और।", breath.PAUSE) in two

    def test_english(self):
        texts = [t for t, _ in breath.script(Language.EN, 1, "Varun")]
        assert texts[0] == "Namaste Varun." and "one" in texts and "एक" not in texts

    def test_first_call_welcomes_before_the_breath(self):
        texts = [t for t, _ in breath.script(Language.HINGLISH, 2, "Varun जी", first_call=True)]
        assert texts[0] == "नमस्ते Varun जी।" and texts[1] == "मैं व्यास हूँ।"
        welcome_end = texts.index(breath.BEGIN["hi"])
        assert any("धन्यवाद" in t for t in texts[:welcome_end])  # thanks
        assert any("शांति" in t for t in texts[:welcome_end])  # a blessing
        assert any("हर सुबह" in t for t in texts[:welcome_end])  # how the calls go
        assert welcome_end < texts.index("साँस अंदर लीजिए।")  # then the breath
        assert breath.PHRASES["intro"]["hi"] not in texts  # no second "let us breathe" intro

    def test_later_calls_have_no_welcome(self):
        texts = [t for t, _ in breath.script(Language.HINGLISH, 2, "Varun जी")]
        assert "मैं व्यास हूँ।" not in texts and breath.BEGIN["hi"] not in texts

    def test_first_call_transcript_records_the_welcome(self):
        t = breath.transcript(Language.EN, 2, "Varun", first_call=True)
        assert t.startswith("Namaste Varun. I am Vyasa.") and "how our talks will go" in t
        assert "I am Vyasa" not in breath.transcript(Language.EN, 2, "Varun")

    def test_a_count_fills_exactly_its_beat(self):
        second = breath.RATE * 2  # bytes in one second of 16-bit mono
        assert len(breath.fit(b"\x01\x00" * 100, 1.0, is_count=True)) == second  # padded
        assert len(breath.fit(b"\x01\x00" * (breath.RATE * 2), 1.0, is_count=True)) == second  # trimmed
        assert len(breath.fit(b"\x01\x00" * 100, 0.5, is_count=False)) == 200 + second // 2  # phrase + pause


async def test_render_builds_the_timeline(monkeypatch):
    rendered = []

    async def fake_pcm(text, language):
        rendered.append(text)
        return b"\x01\x00" * 4800  # 0.2 s of "voice"

    monkeypatch.setattr(breath, "_pcm", fake_pcm)
    pcm = await breath.render(Language.HINGLISH, 1, "Varun जी")
    seconds = len(pcm) / (breath.RATE * 2)
    # 12 counts of 1.2 s + 5 phrases of 0.2 s fake voice + their pauses (0.8+1.2+0.8+0.8+0.8) + 1.2 s rest
    assert abs(seconds - 21.0) < 1e-6
    assert len(rendered) == len(set(rendered))  # each distinct phrase/count synthesized once


class TestDailyLine:
    def test_focus_problem_wins(self):
        assert pick_daily_line(CAT, "C3.5", faith=False, recent=set()).id == "BG_2_47"

    def test_general_pool_when_nothing_is_known(self):
        assert pick_daily_line(CAT, None, faith=False, recent=set()).id == GENERAL_LINES[0]
        assert pick_daily_line(CAT, None, faith=False, recent={GENERAL_LINES[0]}).id == GENERAL_LINES[1]

    def test_all_used_recently_falls_back_to_general(self):
        sub = CAT.subproblems["C3.5"]
        line = pick_daily_line(CAT, "C3.5", faith=False, recent=set(sub.lines))
        assert line.id in GENERAL_LINES

    def test_faith_only_focus_without_faith_uses_general(self):
        assert pick_daily_line(CAT, "C9.1", faith=False, recent=set()).id in GENERAL_LINES

    def test_general_pool_is_safe(self):
        for lid in GENERAL_LINES:
            line = CAT.lines[lid]
            assert not line.devotional and not line.verify


def test_opening_directive():
    line = CAT.lines["BG_6_5"]
    d = opening_directive(line, "scheduled")
    assert "Bahut achha" in d and line.text in d and "shared=BG_6_5" in d and "Aaj din kaisa" in d
    assert "Do not invent" in d and "[[vichaar]]" in d
    assert "what made them call" in opening_directive(line, "on_demand")
    assert "no scripture" in opening_directive(None, "scheduled")


async def test_welcome_sets_the_first_calls_focus(client, fx, monkeypatch):
    from vyasa.services import welcome

    async def reading(*a):
        return welcome.Reading(code="C3.5", summary="Aap bachchon ki fikar karti hain.")

    monkeypatch.setattr(welcome, "read_onboarding", reading)
    await onboard(client, await sign_in(client))  # runs the welcome job
    async with session_scope() as s:
        user = (await s.execute(select(User))).scalar_one()
        ev = (await s.execute(select(WisdomEvent))).scalar_one()
        mem = await wisdom_svc.load_memory(s, user, datetime.now(UTC))
    assert ev.code == "C3.5" and ev.line_id == "BG_2_47"  # the welcome's tip
    assert mem.focus_code == "C3.5" and "BG_2_47" in mem.recent_ids
    # so the first call's thought fits the same worry (C3.5's next line) but is not the welcome's tip
    assert pick_daily_line(CAT, mem.focus_code, False, mem.recent_ids).id == "KABIR_DHEERE"


async def test_daily_entries_do_not_become_focus_or_status_checks(client, fx):
    await onboard(client, await sign_in(client))
    async with session_scope() as s:
        user = (await s.execute(select(User))).scalar_one()
        s.add(WisdomEvent(user_id=user.id, code="DAILY", slots={}, line_id="BG_6_5",
                          created_at=datetime.now(UTC) - timedelta(hours=2)))
    async with session_scope() as s:
        mem = await wisdom_svc.load_memory(s, await s.get(User, user.id), datetime.now(UTC))
    assert mem.focus_code is None and mem.status_check is None and "BG_6_5" in mem.recent_ids
