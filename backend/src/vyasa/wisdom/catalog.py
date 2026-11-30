"""The Vyasa Ji wisdom repository, parsed from INDEX.md (generated upstream by build.py from src/).

Three parts of the index are used:
- the slot table and the safety trigger phrases;
- "1. By problem": 10 categories, 39 sub-problems with reflect line, must-know slots, re-routes,
  ranked L1 lines and L2 kathas, real-world step, context flags;
- "2. By source text": the full text of every line (Devanagari, Hinglish meaning, value) and every
  katha (story, lesson), with [D] devotional and [V] verify marks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

INDEX = Path(__file__).with_name("INDEX.md")

_ID = re.compile(r"`([A-Z][A-Z0-9_]+)`")
_QUOTED = re.compile(r'"([^"]+)"')
_SUB_HEAD = re.compile(r"^#### (C\d+\.\d+) (.+?) \((L\d) by default\)\s*$")
_CAT_HEAD = re.compile(r"^### (C\d+) (.+?)\s*$")
_FIELD = re.compile(r"^- \*\*(.+?):\*\* ?(.*)$")
_SLOT_ROW = re.compile(r"^\| (\w+) \| (\d+) \| (.+?) \|\s*$")


@dataclass(frozen=True)
class Slot:
    name: str
    weight: int
    question: str


@dataclass
class Line:
    id: str
    source: str
    ref: str
    text: str  # Devanagari original
    meaning: str  # Hinglish meaning, how Vyasa Ji would say it
    value: str  # one-line English gist
    devotional: bool = False
    verify: bool = False
    avoid: tuple[str, ...] = ()  # context flags this line must not be used with (none in this index)


@dataclass
class Katha:
    id: str
    source: str
    title: str
    ref: str
    story: str
    lesson: str
    devotional: bool = False
    verify: bool = False
    avoid: tuple[str, ...] = ()


@dataclass
class SubProblem:
    code: str  # "C1.1"
    title: str
    category: str  # "C1"
    category_title: str
    default_level: str  # "L1" | "L2"
    faith_only: bool = False  # C9: faith opt-in users only
    who: str = ""
    they_say: list[str] = field(default_factory=list)
    need: str = ""
    reflect: str = ""
    must: list[tuple[str, str]] = field(default_factory=list)  # (slot, question)
    l2_slots: list[str] = field(default_factory=list)
    reroutes: list[tuple[str, str]] = field(default_factory=list)  # (phrase, "C3.2" | "L3")
    lines: list[str] = field(default_factory=list)  # ranked ids
    kathas: list[str] = field(default_factory=list)
    step: str = ""
    context_flags: list[str] = field(default_factory=list)
    promote: str = ""
    sample: str = ""


@dataclass
class Catalog:
    slots: dict[str, Slot]
    triggers: list[str]
    subproblems: dict[str, SubProblem]
    lines: dict[str, Line]
    kathas: dict[str, Katha]

    @property
    def categories(self) -> dict[str, str]:
        return {s.category: s.category_title for s in self.subproblems.values()}


def _marks(s: str) -> tuple[bool, bool]:
    return "[D]" in s, "[V]" in s


def _parse_subproblem_field(sub: SubProblem, name: str, value: str) -> None:
    name = name.strip()
    if name == "Who":
        sub.who = value
    elif name == "They say":
        sub.they_say = _QUOTED.findall(value)
    elif name == "Real need":
        sub.need = value
    elif name == "L1.1 Reflect":
        q = _QUOTED.findall(value)
        sub.reflect = q[0] if q else value
    elif name.startswith("L1.2 Must know"):
        for part in value.split(";"):
            m = re.match(r"\s*(\w+)\s*→\s*\"(.+)\"\s*$", part)
            if m:
                sub.must.append((m.group(1), m.group(2)))
    elif name.startswith("Also needed before L2"):
        sub.l2_slots = [s.strip() for s in value.split("(")[0].split(",") if s.strip()]
    elif name.startswith("Re-route"):
        for part in value.split(";"):
            m = re.match(r'\s*"(.+?)"\s*→\s*(C\d+\.\d+|L3)', part)
            if m:
                sub.reroutes.append((m.group(1), m.group(2)))
    elif name == "L1 lines":
        sub.lines = _ID.findall(value)
    elif name == "L2 kathas":
        sub.kathas = _ID.findall(value)
    elif name == "Real-world step":
        sub.step = value
    elif name.startswith("Context flags"):
        sub.context_flags = [f.strip() for f in value.split(",") if f.strip()]
    elif name == "Promote":
        sub.promote = value
    elif name == "Sample L1":
        q = _QUOTED.findall(value)
        sub.sample = q[0] if q else value


def parse(text: str) -> Catalog:
    lines_ = text.splitlines()
    slots: dict[str, Slot] = {}
    triggers: list[str] = []
    subs: dict[str, SubProblem] = {}
    line_items: dict[str, Line] = {}
    kathas: dict[str, Katha] = {}

    part = ""
    category = ("", "", False)
    current: SubProblem | None = None
    source = ""
    i = 0
    while i < len(lines_):
        ln = lines_[i]
        if ln.startswith("## "):
            part = ln[3:].strip()
            current = None
        elif ln.startswith("Trigger phrases:"):
            triggers = _QUOTED.findall(ln)
        elif (m := _SLOT_ROW.match(ln)) and m.group(1) not in ("Slot",):
            slots[m.group(1)] = Slot(m.group(1), int(m.group(2)), m.group(3).strip())
        elif part.startswith("1. By problem"):
            if m := _CAT_HEAD.match(ln):
                title = m.group(2)
                category = (m.group(1), title.split(":")[0].strip(), "faith opt-in" in title)
            elif m := _SUB_HEAD.match(ln):
                current = SubProblem(code=m.group(1), title=m.group(2), category=category[0],
                                     category_title=category[1], default_level=m.group(3),
                                     faith_only=category[2])
                subs[current.code] = current
            elif current and (m := _FIELD.match(ln)):
                _parse_subproblem_field(current, m.group(1), m.group(2))
        elif part.startswith("2. By source text"):
            if ln.startswith("### "):
                source = ln[4:].strip()
            elif ln.startswith("- **Katha: "):
                m = re.match(r"- \*\*Katha: (.+?)\*\* \((.*?)`([A-Z0-9_]+)`\)((?: \[[DV]\])*): (.*)$", ln)
                if m:
                    d, v = _marks(m.group(4))
                    lesson = ""
                    if i + 1 < len(lines_) and "*Lesson:*" in lines_[i + 1]:
                        lesson = lines_[i + 1].split("*Lesson:*", 1)[1].strip()
                        i += 1
                    kathas[m.group(3)] = Katha(id=m.group(3), source=source, title=m.group(1),
                                               ref=m.group(2).rstrip(", ").strip(), story=m.group(5).strip(),
                                               lesson=lesson, devotional=d, verify=v)
            elif ln.startswith("- **"):
                m = re.match(r"- \*\*(.+?)\*\* \(`([A-Z0-9_]+)`\)((?: \[[DV]\])*): (.*)$", ln)
                if m:
                    d, v = _marks(m.group(3))
                    meaning = value = ""
                    if i + 1 < len(lines_) and lines_[i + 1].startswith("  ") and "*Value:*" not in lines_[i + 1]:
                        meaning = lines_[i + 1].strip()
                        i += 1
                    if i + 1 < len(lines_) and "*Value:*" in lines_[i + 1]:
                        value = lines_[i + 1].split("*Value:*", 1)[1].strip()
                        i += 1
                    line_items[m.group(2)] = Line(id=m.group(2), source=source, ref=m.group(1),
                                                  text=m.group(4).strip(), meaning=meaning, value=value,
                                                  devotional=d, verify=v)
        i += 1
    return Catalog(slots=slots, triggers=triggers, subproblems=subs, lines=line_items, kathas=kathas)


@lru_cache
def catalog() -> Catalog:
    return parse(INDEX.read_text(encoding="utf-8"))
