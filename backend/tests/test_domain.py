from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from vyasa.agent.convo import CALL_CONNECTED, SILENCE, bell_pcm, to_claude_messages
from vyasa.api.labels import next_call_label
from vyasa.domain import panchang, schedule
from vyasa.domain.hindi_time import time_in_words
from vyasa.llm.persona import CORE, PersonContext, live_system, pacing_note
from vyasa.models import Language
from vyasa.security import InvalidPhone, mask_phone, normalize_phone, scrub_sensitive
from vyasa.services.reminders import resolve_times

IST = ZoneInfo("Asia/Kolkata")
LUCKNOW = (26.85, 80.95)


class TestPanchang:
    def test_purnima_on_known_full_moon(self):
        assert panchang.panchang_for(date(2025, 3, 14), *LUCKNOW, "Asia/Kolkata").tithi.name == "Purnima"

    def test_amavasya_on_diwali_2025(self):
        assert panchang.panchang_for(date(2025, 10, 21), *LUCKNOW, "Asia/Kolkata").tithi.name == "Amavasya"

    def test_paksha_and_label(self):
        t = panchang.tithi_at(datetime(2026, 11, 27, 6, 30, tzinfo=IST))
        assert t.paksha == "Krishna" and t.label.startswith("Krishna ")

    @pytest.mark.parametrize("day,part", [(date(2026, 11, 23), 2), (date(2026, 11, 27), 4), (date(2026, 11, 29), 8)])
    def test_rahu_kaal_is_the_weekday_eighth(self, day, part):
        p = panchang.panchang_for(day, *LUCKNOW, "Asia/Kolkata")
        eighth = (p.sunset - p.sunrise) / 8
        assert p.rahu_kaal_start == p.sunrise + eighth * (part - 1)
        assert p.rahu_kaal_end - p.rahu_kaal_start == eighth

    def test_sunrise_is_morning_local(self):
        p = panchang.panchang_for(date(2026, 6, 21), 28.61, 77.21, "Asia/Kolkata")
        assert time(5, 0) < p.sunrise.time() < time(6, 0)  # Delhi, solstice ~5:24

    def test_round_to_5min(self):
        assert panchang.round_to_5min(datetime(2026, 1, 1, 10, 33, tzinfo=IST)).minute == 35


class TestSchedule:
    def test_mask_round_trip_in_settings_order(self):
        days = [False, True, True, True, True, True, False]  # weekdays only, Ravivaar first
        mask = schedule.mask_from_days(days)
        assert schedule.days_from_mask(mask) == days
        assert not schedule.day_enabled(mask, 6) and schedule.day_enabled(mask, 0)

    def test_next_call_same_day_and_rollover(self):
        t = time(6, 30)
        before = datetime(2026, 11, 30, 0, 0, tzinfo=UTC)  # 05:30 IST Monday
        assert schedule.next_call_at(t, 0b1111111, "Asia/Kolkata", before) == datetime(2026, 11, 30, 6, 30, tzinfo=IST)
        after = datetime(2026, 11, 30, 1, 30, tzinfo=UTC)  # 07:00 IST
        assert schedule.next_call_at(t, 0b1111111, "Asia/Kolkata", after) == datetime(2026, 12, 1, 6, 30, tzinfo=IST)

    def test_next_call_skips_disabled_days(self):
        sat = datetime(2026, 11, 28, 8, 0, tzinfo=IST)
        mask = schedule.mask_from_days([False, True, True, True, True, True, False])
        assert schedule.next_call_at(time(6, 30), mask, "Asia/Kolkata", sat) == datetime(2026, 11, 30, 6, 30, tzinfo=IST)

    def test_no_days_means_no_call(self):
        assert schedule.next_call_at(time(6, 30), 0, "Asia/Kolkata", datetime.now(UTC)) is None

    def test_trial_day_counts_local_days(self):
        start = datetime(2026, 11, 26, 1, 0, tzinfo=UTC)  # 06:30 IST
        assert schedule.trial_day(start, "Asia/Kolkata", datetime(2026, 11, 29, 2, 0, tzinfo=UTC)) == 4
        assert schedule.trial_day(None, "Asia/Kolkata", datetime.now(UTC)) is None

    def test_entitlement(self):
        start = datetime(2026, 11, 1, 1, 0, tzinfo=UTC)
        now = datetime(2026, 11, 21, 2, 0, tzinfo=UTC)  # day 21
        assert schedule.is_entitled(start, None, 21, "Asia/Kolkata", now)
        later = datetime(2026, 11, 22, 2, 0, tzinfo=UTC)  # day 22
        assert not schedule.is_entitled(start, None, 21, "Asia/Kolkata", later)
        assert schedule.is_entitled(start, datetime(2027, 1, 1, tzinfo=UTC), 21, "Asia/Kolkata", later)


class TestHindiTime:
    @pytest.mark.parametrize("t,words", [
        (time(6, 30), "साढ़े छह बजे"), (time(13, 30), "डेढ़ बजे"), (time(2, 30), "ढाई बजे"),
        (time(16, 0), "चार बजे"), (time(10, 15), "सवा दस बजे"), (time(6, 45), "पौने सात बजे"),
        (time(12, 0), "बारह बजे"),
    ])  # fmt: skip
    def test_spoken_forms(self, t, words):
        assert time_in_words(t) == words


class TestSecurity:
    def test_scrub_otp_aadhaar_card(self):
        s = scrub_sensitive("Mera OTP 482913 hai, aadhaar 1234 5678 9012, card 4111 1111 1111 1111")
        assert "482913" not in s and "9012" not in s and "4111" not in s

    def test_scrub_keeps_ordinary_numbers(self):
        assert scrub_sensitive("Riya 12 saal ki hai, 4 baje tuition") == "Riya 12 saal ki hai, 4 baje tuition"

    def test_phone(self):
        assert normalize_phone("98390 12345") == "+919839012345"
        assert mask_phone("+919839012345") == "+91 98390 12xxx"
        with pytest.raises(InvalidPhone):
            normalize_phone("12345")


class TestConversation:
    def test_starts_with_connection_marker_and_merges(self):
        msgs = to_claude_messages([("assistant", "Namaste."), ("assistant", "Saans lijiye."), ("user", "Ji")])
        assert msgs[0] == {"role": "user", "content": CALL_CONNECTED}
        assert msgs[1] == {"role": "assistant", "content": "Namaste.\nSaans lijiye."}
        assert msgs[-1]["role"] == "user"

    def test_ends_on_user_and_pacing_note_is_system(self):
        msgs = to_claude_messages([("user", "Haan"), ("assistant", "Aur?")], pacing_note="wrap up")
        assert msgs[-2] == {"role": "user", "content": SILENCE}
        assert msgs[-1] == {"role": "system", "content": "wrap up"}

    def test_drops_system_items(self):
        assert to_claude_messages([("system", "x"), ("user", "hi")]) == [{"role": "user", "content": "hi"}]

    def test_pacing(self):
        assert pacing_note(60, 480) is None
        assert "five minutes" in pacing_note(280, 480)
        assert "must end" in pacing_note(430, 480)

    def test_bell_is_pcm(self):
        pcm = bell_pcm(8000, 0.5)
        assert len(pcm) == 8000  # 0.5 s * 8000 Hz * 2 bytes


class TestPersona:
    def ctx(self, **kw):
        base = dict(name="Sunita ji", language=Language.HINGLISH, city="Lucknow", today=date(2026, 11, 29),
                    local_time=datetime(2026, 11, 29, 6, 30, tzinfo=IST))
        return PersonContext(**(base | kw))

    def test_core_is_cacheable_and_person_free(self):
        blocks = live_system(self.ctx())
        assert blocks[0]["cache_control"] == {"type": "ephemeral"}
        assert "Sunita" not in blocks[0]["text"] and "Sunita ji" in blocks[1]["text"]

    def test_core_carries_the_never_list(self):
        for rule in ("OTP", "Doctor sahab", "Tele-MANAS", "aap", "Dhyan rakhiyega. Dhanyavaad"):
            assert rule in CORE or rule in live_system(self.ctx())[0]["text"]

    def test_never_volunteers_being_an_ai_but_never_claims_to_be_human(self):
        """Varun, 30 Nov: he should not mention being an AI. Kept: if sincerely asked, no lying."""
        first = live_system(self.ctx(first_call=True))
        assert "Do not mention being an AI" in first[1]["text"] and "AI companion" not in first[1]["text"]
        core = first[0]["text"]
        assert "Never bring up on your own that you are an AI" in core and "never claim to be human" in core

    def test_missed_day_has_no_guilt(self):
        assert "No guilt" in live_system(self.ctx(missed_yesterday=True))[1]["text"]


class TestReminderTimes:
    def test_lead_time(self):
        now = datetime(2026, 11, 29, 6, 40, tzinfo=IST)
        due, remind = resolve_times("2026-11-29T16:00", None, "Asia/Kolkata", now, 30)
        assert remind.hour == 15 and remind.minute == 30 and due.hour == 16

    def test_explicit_time_and_past(self):
        now = datetime(2026, 11, 29, 6, 40, tzinfo=IST)
        _, remind = resolve_times("2026-11-29T18:00", "2026-11-29T17:00", "Asia/Kolkata", now, 30)
        assert remind.hour == 17
        assert resolve_times("2026-11-29T06:00", None, "Asia/Kolkata", now, 30) is None
        assert resolve_times("kal shaam", None, "Asia/Kolkata", now, 30) is None


def test_next_call_label():
    now = datetime(2026, 11, 29, 8, 0, tzinfo=IST)
    nxt = datetime(2026, 11, 30, 6, 30, tzinfo=IST)
    assert next_call_label(nxt, "Asia/Kolkata", now) == "Kal subah 6:30 par milte hain"


class TestStageFilter:
    def run(self, chunks):
        from vyasa.agent.convo import StageFilter

        f = StageFilter()
        out, stages = [], []
        for c in chunks:
            out.append(f.feed(c))
            if f.stage:
                stages.append(f.stage)
                f.stage = None
        out.append(f.flush())
        return "".join(out), stages

    def test_tag_split_across_chunks(self):
        assert self.run(["[", "[vich", "aar]] Purani", " aadatein."]) == ("Purani aadatein.", ["vichaar"])

    def test_no_tag_passes_through(self):
        assert self.run(["Namaste ", "Sunita ji."]) == ("Namaste Sunita ji.", [])

    def test_unknown_tag_is_stripped_but_not_published(self):
        assert self.run(["[[foo]] Theek hai."]) == ("Theek hai.", [])

    def test_stray_tag_later_is_removed(self):
        assert self.run(["[[aaj]] Aaj ekadashi hai. ", "[[shaam]]Dhanyavaad."]) == (
            "Aaj ekadashi hai. Dhanyavaad.", ["aaj"])

    def test_bare_partial_tag_is_dropped(self):
        assert self.run(["[[saa"]) == ("", [])

    def test_control_tag_at_the_end_is_captured_not_spoken(self):
        from vyasa.agent.convo import StageFilter

        f = StageFilter()
        chunks = ["[[baatcheet]] Ghar khaali lagta hai. ", "Kis ki kami? [", "[ctl c=C1.1; who=", "beta; asked=1]]"]
        spoken = "".join(f.feed(c) for c in chunks) + f.flush()
        assert spoken == "Ghar khaali lagta hai. Kis ki kami? "
        assert f.stage == "baatcheet" and f.control == "c=C1.1; who=beta; asked=1"

    def test_a_lone_bracket_in_speech_is_kept(self):
        from vyasa.agent.convo import StageFilter

        f = StageFilter()
        assert "".join(f.feed(c) for c in ["Aaj [shayad] ", "dhoop hai."]) + f.flush() == "Aaj [shayad] dhoop hai."


def test_first_call_without_a_time_points_to_the_screen():
    base = dict(name="Sunita ji", language=Language.HINGLISH, city=None, today=date(2026, 11, 30),
                local_time=datetime(2026, 11, 30, 18, 0, tzinfo=IST), first_call=True)
    text = live_system(PersonContext(**base, needs_call_time=True))[1]["text"]
    assert "Abhi screen par samay chun lijiye" in text and "Do not ask them for a time yourself" in text
    assert "screen par samay" not in live_system(PersonContext(**base))[1]["text"]
