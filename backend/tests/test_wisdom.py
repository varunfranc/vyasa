"""The wisdom repository (INDEX.md) and the flow in its flowchart."""

import pytest

from vyasa.wisdom.catalog import catalog
from vyasa.wisdom.engine import (
    MAX_QUESTIONS,
    PERMISSION_QUESTION,
    WisdomState,
    apply_control,
    decide,
    l2_score,
    missing_question,
    permission_answer,
    pick_katha,
    pick_line,
    safety_check,
    share_score,
)

CAT = catalog()


class TestCatalog:
    def test_counts_match_the_index_header(self):
        assert len(CAT.categories) == 10
        assert len(CAT.subproblems) == 39
        assert len(CAT.lines) == 90
        assert len(CAT.kathas) == 61

    def test_every_reference_resolves(self):
        for sp in CAT.subproblems.values():
            assert all(i in CAT.lines for i in sp.lines), sp.code
            assert all(i in CAT.kathas for i in sp.kathas), sp.code
            assert all(t == "L3" or t in CAT.subproblems for _, t in sp.reroutes), sp.code

    def test_subproblem_fields(self):
        c11 = CAT.subproblems["C1.1"]
        assert c11.default_level == "L1" and c11.reflect.startswith("Ghar khaali")
        assert [s for s, _ in c11.must] == ["who", "trigger"] and c11.l2_slots == ["since", "tried"]
        assert ("phone nahi karta", "C3.2") in c11.reroutes and c11.lines[0] == "PURNAM"
        assert CAT.subproblems["C9.1"].faith_only and not CAT.subproblems["C1.1"].faith_only
        assert CAT.subproblems["C2.1"].context_flags == ["fresh_grief", "spouse_loss_recent"]

    def test_line_and_katha_text(self):
        g = CAT.lines["BG_2_47"]
        assert g.source == "Bhagavad Gita" and "कर्मण्येवाधिकारस्ते" in g.text and g.meaning.startswith("Aapka haq")
        assert CAT.lines["BG_2_20"].devotional and not g.devotional
        k = CAT.kathas["K_SUDAMA"]
        assert "Sudama" in k.story and k.lesson.startswith("Real friendships")

    def test_slots_and_triggers(self):
        assert CAT.slots["trigger"].weight == 3 and CAT.slots["feeling"].weight == 1
        assert len(CAT.triggers) == 10


class TestSafety:
    @pytest.mark.parametrize("text,kind", [
        ("ab jeene ka mann nahi karta", "self_harm"),
        ("अब जीने का मन नहीं करता", "self_harm"),
        ("neend ki goliyan rakhi hain", "self_harm"),
        ("mera beta mujhe maarta hai", "abuse"),
        ("बहू मुझे मारती है", "abuse"),
        ("woh khana nahi dete", "abuse"),
        ("सीने में दर्द हो रहा है", "medical"),
        ("gir gayi hoon uth nahi pa rahi", "medical"),
        ("kisi ne OTP maanga", "scam"),
    ])  # fmt: skip
    def test_triggers_in_both_scripts(self, text, kind):
        assert safety_check(text) == kind

    def test_ordinary_sentences_are_not_flagged(self):
        for t in ("beta Dubai mein hai", "aaj neend achhi aayi", "khana bana rahi thi", "दिल खुश है"):
            assert safety_check(t) is None

    def test_subproblem_reroute_to_l3(self):
        assert safety_check("unhone paise le liye", CAT.subproblems["C3.3"]) == "abuse"

    def test_safety_overrides_everything(self):
        st = WisdomState(code="C1.1", slots={"who": "beta", "trigger": "x"}, permission="yes", risk="self_harm")
        d = decide(st, CAT, faith=True, recent=set())
        assert d.action == "safety" and "14416" in d.text and "No scripture" in d.text


class TestFlow:
    def test_nothing_heavy_yet(self):
        assert decide(WisdomState(), CAT, faith=False, recent=set()).action == "open"

    def test_reflect_then_ask_heaviest_missing_slot(self):
        st = WisdomState(code="C1.1")
        d = decide(st, CAT, faith=False, recent=set())
        assert d.action == "reflect_ask" and "Ghar khaali" in d.text
        assert "Aaj khaas taur pe kuch hua" in d.text  # trigger (weight 3) before who (2)

    def test_question_cap_then_listen(self):
        st = WisdomState(code="C1.1", questions_asked=MAX_QUESTIONS, reflected=True)
        d = decide(st, CAT, faith=False, recent=set())
        assert d.action == "listen" and "do not guess" in d.text

    def test_scores(self):
        sub = CAT.subproblems["C1.1"]
        assert share_score(sub, {"trigger": "kal phone nahi aaya"}, CAT) == pytest.approx(3 / 5)
        assert share_score(sub, {"trigger": "x", "who": "beta"}, CAT) == 1.0
        assert l2_score(sub, {"trigger": "x", "who": "beta"}, CAT) < 1.0
        assert l2_score(sub, {"trigger": "x", "who": "beta", "since": "2 saal", "tried": "call"}, CAT) == 1.0
        assert missing_question(sub, {"trigger": "x", "who": "y"}, CAT, include_l2=True)[0] == "since"

    def test_permission_then_share_with_text(self):
        st = WisdomState(code="C1.1", slots={"who": "beta Amit", "trigger": "Dubai gaya"}, reflected=True)
        assert decide(st, CAT, faith=False, recent=set()).text.count(PERMISSION_QUESTION) == 1
        st.permission = "yes"
        d = decide(st, CAT, faith=False, recent=set())
        assert d.action == "share" and d.line.id == "PURNAM" and "पूर्णमदः" in d.text and "beta Amit" in d.text

    def test_permission_declined_gives_practical_step_only(self):
        st = WisdomState(code="C1.1", slots={"who": "b", "trigger": "t"}, reflected=True, permission="no")
        d = decide(st, CAT, faith=False, recent=set())
        assert d.action == "practical" and d.line is None and "voice note" in d.text

    def test_fresh_grief_is_listen_only(self):
        st = WisdomState(code="C2.1", slots={"who": "ji", "since": "3 mahine"}, permission="yes")
        d = decide(st, CAT, faith=True, recent=set())
        assert d.action == "listen_grief" and d.line is None

    def test_faith_only_problem_without_faith(self):
        assert decide(WisdomState(code="C9.1"), CAT, faith=False, recent=set()).action == "listen"

    def test_after_sharing_ask_how_it_landed(self):
        st = WisdomState(code="C1.1", slots={"who": "b", "trigger": "t"}, permission="yes", shared_line="PURNAM")
        d = decide(st, CAT, faith=False, recent=set())
        assert d.action == "follow_up" and "halka laga" in d.text


class TestSelection:
    def test_devotional_needs_faith(self):
        c22 = CAT.subproblems["C2.2"]  # BG_6_5, MEERA_GIRDHAR [D], VASUDHAIVA
        lines = {pick_line(c22, CAT, faith=f, flags=set(), recent={"BG_6_5"}).id for f in (False, True)}
        assert lines == {"VASUDHAIVA", "MEERA_GIRDHAR"}

    def test_unverified_held_back_by_default(self):
        c12 = CAT.subproblems["C1.2"]  # RCM_MITRA, BHAJA_GOVINDAM_9, TULSI_NADI_NAAV [V], RCM_SATSANG [D]
        recent = {"RCM_MITRA", "BHAJA_GOVINDAM_9"}
        assert pick_line(c12, CAT, faith=False, flags=set(), recent=recent) is None
        assert pick_line(c12, CAT, faith=False, flags=set(), recent=recent, include_unverified=True).id == "TULSI_NADI_NAAV"

    def test_used_in_last_14_days_is_skipped(self):
        c11 = CAT.subproblems["C1.1"]
        assert pick_line(c11, CAT, False, set(), {"PURNAM"}).id == "BHAG_1_2_2"
        assert pick_katha(c11, CAT, False, set(), {"K_VYASA_SHUKA"}).id == "K_SUMITRA"


class TestControlTag:
    def test_tag_updates_state(self):
        st = WisdomState()
        apply_control(st, "c=C1.1; who=beta Amit; trigger=Dubai gaya; asked=1; reflected=1; perm=asked", CAT)
        assert st.code == "C1.1" and st.slots == {"who": "beta Amit", "trigger": "Dubai gaya"}
        assert st.questions_asked == 0  # the model's asked=1 is not trusted; the agent counts questions
        assert st.reflected and st.permission == "asked"

    def test_reroute_resets_progress_but_keeps_slots(self):
        st = WisdomState(code="C1.1", slots={"who": "beta"}, questions_asked=2, permission="asked")
        apply_control(st, "c=C3.2", CAT)
        assert st.code == "C3.2" and st.questions_asked == 0 and st.permission == "none" and st.slots["who"] == "beta"

    def test_grief_flags_come_from_the_subproblem(self):
        st = WisdomState()
        apply_control(st, "c=C2.1; who=unke pati", CAT)
        assert "fresh_grief" in st.flags

    def test_garbage_is_ignored(self):
        st = WisdomState()
        apply_control(st, "c=C99.9; perm=maybe; shared=NOPE; risk=whatever", CAT)
        assert st.code is None and st.permission == "none" and st.shared_line is None and st.risk is None


@pytest.mark.parametrize("text,answer", [
    ("हाँ, सुनाइए।", "yes"), ("haan na, sunaiye", "yes"), ("ji zaroor", "yes"), ("जी", "yes"),
    ("nahi, abhi rehne dijiye", "no"), ("अभी नहीं", "no"), ("baad mein", "no"),
    ("woh kal aayega", None),
    ("आज सुबह उसका फ़ोन भी नहीं आया।", None),  # seen live: contains "nahi" but is not a refusal
    ("aaj subah uska phone bhi nahi aaya", None),
])  # fmt: skip
def test_permission_answer(text, answer):
    assert permission_answer(text) == answer


def test_model_tag_cannot_set_yes_or_no():
    st = WisdomState(code="C1.1", permission="asked")
    apply_control(st, "c=C1.1; perm=no", CAT)
    assert st.permission == "asked"
    st2 = WisdomState(code="C1.1")
    apply_control(st2, "c=C1.1; perm=asked", CAT)
    assert st2.permission == "asked"
