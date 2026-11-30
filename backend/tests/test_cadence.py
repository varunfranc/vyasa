"""Verses are recited slower, with pauses; everything else streams through the normal voice."""

from vyasa.agent import cadence
from vyasa.agent.cadence import CLOSE, OPEN
from vyasa.agent.convo import StageFilter
from vyasa.llm.persona import VOICE_RULES
from vyasa.wisdom.catalog import catalog
from vyasa.wisdom.opening import opening_directive


async def run(chunks: list[str]) -> list[str]:
    async def text():
        for c in chunks:
            yield c

    async def speak(stream):
        words = "".join([c async for c in stream])
        yield f"speak:{words}"

    async def recite(words):
        yield f"recite:{words}"

    return [f async for f in cadence.route(text(), speak, recite, lambda s: f"silence:{s}")]


def filtered(chunks: list[str]) -> str:
    f = StageFilter()
    return "".join(f.feed(c) for c in chunks) + f.flush()


class TestStageFilterMarks:
    def test_verse_tags_become_marks_split_across_chunks(self):
        out = filtered(["[[vichaar]] Bahut achha. [[shl", "oka]]कर्मण्येवाधिकारस्ते[[/sh", "loka]] Matlab, kaam par."])
        assert out == f"Bahut achha. {OPEN}कर्मण्येवाधिकारस्ते{CLOSE} Matlab, kaam par."

    def test_marks_never_reach_captions(self):
        assert cadence.strip_marks(f"a {OPEN}b{CLOSE} c") == "a b c"


class TestRoute:
    async def test_verse_is_recited_between_pauses_in_order(self):
        frames = await run(["Bahut achha. ", OPEN, "कर्मण्येवा", "धिकारस्ते", CLOSE, " Matlab, ", "kaam par dhyan."])
        assert frames == [
            "speak:Bahut achha. ",
            f"silence:{cadence.BEFORE_S}", "recite:कर्मण्येवाधिकारस्ते", f"silence:{cadence.AFTER_S}",
            "speak: Matlab, kaam par dhyan.",
        ]

    async def test_marks_inside_one_chunk(self):
        frames = await run([f"Suniye. {OPEN}मा फलेषु कदाचन{CLOSE} Yaani phal ki chinta nahin."])
        assert frames[1:4] == [f"silence:{cadence.BEFORE_S}", "recite:मा फलेषु कदाचन", f"silence:{cadence.AFTER_S}"]
        assert frames[0] == "speak:Suniye. " and frames[-1] == "speak: Yaani phal ki chinta nahin."

    async def test_plain_reply_is_one_stream(self):
        assert await run(["Aaj din ", "kaisa raha?"]) == ["speak:Aaj din kaisa raha?"]

    async def test_unclosed_verse_is_still_recited_and_empty_one_skipped(self):
        assert (await run(["Suniye. ", OPEN, "सर्वे भवन्तु सुखिनः"]))[-2] == "recite:सर्वे भवन्तु सुखिनः"
        assert await run(["Haan. ", OPEN, "  ", CLOSE]) == ["speak:Haan. "]


class TestPrompts:
    def test_short_sentences_and_verse_tags_are_asked_for(self):
        assert "short sentences" in VOICE_RULES and "[[shloka]]" in VOICE_RULES

    def test_opening_line_is_wrapped(self):
        line = next(iter(catalog().lines.values()))
        assert "[[shloka]]" in opening_directive(line, "scheduled")
