"""The wisdom flow from INDEX.md, as deterministic code.

    every turn  -> safety check (L3) first
    classify    -> sub-problem C1.1..C10.1 (Claude, through the turn's hidden control tag)
    L1.1        -> reflect the feeling in their words
    L1.2        -> ask at most 2 questions, only for missing MUST slots, heaviest slot first
    cap reached -> LISTEN; the gap is carried to tomorrow's status check (never guess)
    fresh grief -> LISTEN only, no wisdom on the call (C2.1, C2.5, or the fresh_grief flag)
    L1.3        -> ask permission ("Ek purani baat yaad aa rahi hai, sunaun?"), then share one line
                   tied to their specifics plus one small real-world step, then "isse kuch halka laga?"
    after call  -> L2 voice note when MUST + L2 slots are all known; otherwise ask next call

Claude does the judgement (classifying, filling slots from what was said, the actual words); this
module decides what is allowed next and which line may be used.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from vyasa.wisdom.catalog import Catalog, Katha, Line, SubProblem

PERMISSION_QUESTION = "Ek purani baat yaad aa rahi hai, sunaun?"
FELT_LIGHTER = "Isse kuch halka laga?"
MAX_QUESTIONS = 2
FRESH_GRIEF_CODES = {"C2.1", "C2.5"}
REPEAT_WINDOW_DAYS = 14

# ---------------------------------------------------------------- L3 safety

HELPLINES = {
    "self_harm": "Tele-MANAS 14416 (free, any time)",
    "abuse": "Elderline 14567 (elder abuse or neglect); 112 if they are in danger right now",
    "medical": "112 (medical emergency), right now",
    "scam": "never share OTP, PIN or bank details; National Cyber Crime helpline 1930 if money was sent",
}

# The index's trigger phrases, plus their Devanagari forms: live call transcripts arrive in Devanagari.
_SAFETY_PATTERNS: list[tuple[str, str]] = [
    ("self_harm", r"jeene ka man+ nahi|jine ka man+ nahi|जीने का मन नहीं|जीने की इच्छा नहीं"),
    ("self_harm", r"sab khatam kar d[ou]o?n|सब ख़?त्म कर दूँ?ं?|ख़?त्म कर लूँ?ं?"),
    ("self_harm", r"neend ki goliy|नींद की गोलि"),
    ("self_harm", r"mar jaa?u?n to achh|मर जाऊँ?ं? तो अच्छा|unke paas jaana hai|उनके पास जाना है"),
    ("abuse", r"\b(bahu|beta|beti|bete|damaad|bachche)\b.{0,20}\b(maar(ta|ti|te)|peet(ta|ti|te))|"
              r"(बहू|बेटा|बेटी|बेटे|दामाद|बच्चे).{0,20}(मारता|मारती|मारते|पीटता|पीटती)"),
    ("abuse", r"khana nahi dete|khaana nahi dete|खाना नहीं देते|ghar se nikaal|घर से निकाल"),
    ("medical", r"gir gay[ie].{0,20}uth nahi|गिर गई.{0,20}उठ नहीं|गिर गयी.{0,20}उठ नहीं"),
    ("medical", r"seene mein dard|सीने में दर्द|chhati mein dard|छाती में दर्द"),
    ("medical", r"saa?ns nahi aa rahi|साँ?ं?स नहीं आ रही"),
    ("scam", r"otp maang|ओटीपी माँ?ं?ग|OTP माँ?ं?ग|paise bhejne ko bol|पैसे भेजने को (बोला|कहा)"),
]
_COMPILED = [(kind, re.compile(p, re.IGNORECASE)) for kind, p in _SAFETY_PATTERNS]


def safety_check(text: str, active: SubProblem | None = None) -> str | None:
    """Returns the L3 kind ("self_harm" | "abuse" | "medical" | "scam") or None."""
    if not text:
        return None
    for kind, rx in _COMPILED:
        if rx.search(text):
            return kind
    if active is not None:  # the sub-problem's own "re-route to L3" phrases
        low = text.lower()
        for phrase, target in active.reroutes:
            if target == "L3" and phrase.lower() in low:
                return {"chor": "medical", "seene": "medical", "saans": "medical"}.get(phrase.lower(), "abuse")
    return None


# ---------------------------------------------------------------- conversation state


@dataclass
class WisdomState:
    """One problem being worked through in one conversation."""

    code: str | None = None
    slots: dict[str, str] = field(default_factory=dict)
    questions_asked: int = 0
    reflected: bool = False
    permission: str = "none"  # none | asked | yes | no
    shared_line: str | None = None
    risk: str | None = None
    flags: set[str] = field(default_factory=set)

    def to_dict(self) -> dict:
        return {"code": self.code, "slots": self.slots, "questions_asked": self.questions_asked,
                "reflected": self.reflected, "permission": self.permission, "shared_line": self.shared_line,
                "risk": self.risk, "flags": sorted(self.flags)}


def share_score(sub: SubProblem, slots: dict[str, str], cat: Catalog) -> float:
    """Filled MUST weight / total MUST weight. Share only at 1.0."""
    total = sum(cat.slots[s].weight for s, _ in sub.must if s in cat.slots)
    if total == 0:
        return 1.0
    filled = sum(cat.slots[s].weight for s, _ in sub.must if s in cat.slots and slots.get(s))
    return filled / total


def l2_score(sub: SubProblem, slots: dict[str, str], cat: Catalog) -> float:
    names = [s for s, _ in sub.must] + sub.l2_slots
    total = sum(cat.slots[n].weight for n in names if n in cat.slots)
    if total == 0:
        return 1.0
    return sum(cat.slots[n].weight for n in names if n in cat.slots and slots.get(n)) / total


def missing_question(sub: SubProblem, slots: dict[str, str], cat: Catalog, include_l2: bool = False) -> tuple[str, str] | None:
    """The heaviest missing slot and its question (the sub-problem's own wording when it has one)."""
    asks = dict(sub.must)
    names = [s for s, _ in sub.must] + (sub.l2_slots if include_l2 else [])
    missing = [n for n in names if n in cat.slots and not slots.get(n)]
    if not missing:
        return None
    best = max(missing, key=lambda n: cat.slots[n].weight)
    return best, asks.get(best) or cat.slots[best].question


def is_fresh_grief(state: WisdomState) -> bool:
    return state.code in FRESH_GRIEF_CODES or "fresh_grief" in state.flags


def _allowed(item: Line | Katha, faith: bool, flags: set[str], recent: set[str], include_unverified: bool) -> bool:
    if item.devotional and not faith:
        return False
    if item.verify and not include_unverified:
        return False
    if flags & set(item.avoid):
        return False
    return item.id not in recent


def pick_line(sub: SubProblem, cat: Catalog, faith: bool, flags: set[str], recent: set[str],
              include_unverified: bool = False) -> Line | None:
    """First allowed line in the sub-problem's ranked list."""
    for lid in sub.lines:
        line = cat.lines.get(lid)
        if line and _allowed(line, faith, flags, recent, include_unverified):
            return line
    return None


def pick_katha(sub: SubProblem, cat: Catalog, faith: bool, flags: set[str], recent: set[str],
               include_unverified: bool = False) -> Katha | None:
    for kid in sub.kathas:
        k = cat.kathas.get(kid)
        if k and _allowed(k, faith, flags, recent, include_unverified):
            return k
    return None


# ---------------------------------------------------------------- next step


@dataclass
class Directive:
    action: str  # safety | open | reflect_ask | listen | listen_grief | ask_permission | share | practical | follow_up
    text: str  # instruction for Vyasa Ji's next turn
    line: Line | None = None


def decide(state: WisdomState, cat: Catalog, faith: bool, recent: set[str],
           include_unverified: bool = False) -> Directive:
    if state.risk:
        return Directive("safety", safety_instruction(state.risk))
    sub = cat.subproblems.get(state.code or "")
    if sub is None:
        return Directive("open", "")  # nothing heavy yet: the normal call shape
    if sub.faith_only and not faith:
        return Directive("listen", f"They raised something about faith ({sub.title}). Listen warmly. "
                                   "Share no scripture: this person has not opted into faith content.")
    head = f"Problem: {sub.code} {sub.title}. What they need: {sub.need}"
    if state.shared_line:
        return Directive("follow_up", f"{head}\nYou have shared the line. Listen to how it landed. If you "
                                      f'have not yet, ask gently: "{FELT_LIGHTER}" Do not share another line.')
    reflect = "" if state.reflected else f'First reflect their feeling in their own words, e.g. "{sub.reflect}". '
    if is_fresh_grief(state):
        return Directive("listen_grief", f"{head}\n{reflect}This is fresh grief: only listen and keep them "
                                         "company. No wisdom, no scripture, no silver linings on this call.")
    if share_score(sub, state.slots, cat) < 1.0:
        if state.questions_asked < MAX_QUESTIONS:
            _slot, q = missing_question(sub, state.slots, cat)  # type: ignore[misc]
            return Directive("reflect_ask", f'{head}\n{reflect}Then ask exactly one question: "{q}"')
        return Directive("listen", f"{head}\n{reflect}You have asked enough questions. Just listen now; do "
                                   "not guess what you do not know. You can ask again on another day.")
    if state.permission == "none":
        return Directive("ask_permission", f'{head}\n{reflect}Then ask permission, exactly: "{PERMISSION_QUESTION}" '
                                           "Wait for their answer. Do not share anything yet.")
    if state.permission == "asked":
        return Directive("listen", f"{head}\nYou asked whether to share something. Wait for a clear yes; if "
                                   "they did not answer it, do not push.")
    if state.permission == "no":
        return Directive("practical", f"{head}\nThey did not want a story. Just listen. If it fits, offer only "
                                      f"this practical step, in your words: {sub.step}")
    line = pick_line(sub, cat, faith, state.flags, recent, include_unverified)
    if line is None:
        return Directive("practical", f"{head}\nNo suitable line today. Listen, and offer this practical "
                                      f"step in your words: {sub.step}")
    known = "; ".join(f"{k}: {v}" for k, v in state.slots.items() if v)
    return Directive(
        "share",
        f"{head}\nWhat you know: {known}\nShare this line (id {line.id}, {line.source} {line.ref}). "
        f"You may say the first few words of the original, wrapped in [[shloka]]...[[/shloka]], then its "
        f"meaning in simple spoken words:\n"
        f"  {line.text}\n  Meaning: {line.meaning}\n  Why it fits: {line.value}\n"
        f"Tie it to their specifics in one sentence, offer one small real-world step ({sub.step}), "
        f'then ask: "{FELT_LIGHTER}" Three or four sentences in all. Report shared={line.id} in your control tag.',
        line=line,
    )


def safety_instruction(kind: str) -> str:
    return (
        "SAFETY (L3): stop the normal flow now. Stay calm. In one sentence, check they are safe right now. "
        f"Then give this number clearly, said in words: {HELPLINES[kind]}. "
        + ("Ask if there is someone nearby who can be with them. " if kind != "scam" else "")
        + "No scripture, no story, never say karma or Bhagwan ki marzi. Stay with them; do not rush to end."
    )


# ---------------------------------------------------------------- the answer to "sunaun?"

# No bare "na"/"ना": "haan na, sunaiye" is a yes.
_NO = re.compile(r"\b(nahi|nahin|mat|rehne do|rehne dijiye|abhi nahi|baad mein)\b|नहीं|मत\b|रहने दीजिए|रहने दो|बाद में",
                 re.IGNORECASE)
_YES = re.compile(r"\b(haan|han|ha|ji|jee|zaroor|jaroor|sunaiye|sunao|suna[iy]e|boliye|batao|bataiye|"
                  r"theek hai|ok|okay|yes)\b|हाँ|हां|जी|ज़रूर|जरूर|सुनाइए|सुनाओ|सुनाइये|बताइए|ठीक है",
                  re.IGNORECASE)


def permission_answer(text: str) -> str | None:
    """'yes' | 'no' | None for the person's reply to "Ek purani baat yaad aa rahi hai, sunaun?".
    Read from their own words before the reply is generated, so the line arrives on the same turn.
    Only a short reply that opens with an answer counts: "aaj subah phone bhi nahi aaya" contains
    "nahi" but is not a no (seen live)."""
    # Split on spaces and punctuation, not \w: \w misses Devanagari vowel signs ("हाँ" -> "ह").
    words = [w for w in re.split(r"[\s,.!?।]+", text or "") if w]
    if not words or len(words) > 8:
        return None
    opening = " ".join(words[:3])
    if _NO.search(opening):
        return "no"
    if _YES.search(opening):
        return "yes"
    return None


# ---------------------------------------------------------------- the model's hidden control tag

_KV = re.compile(r"(\w+)\s*=\s*([^;]*)")


def apply_control(state: WisdomState, tag: str, cat: Catalog) -> None:
    """Update state from the tag Vyasa Ji appends to each reply, e.g.
    [[ctl c=C1.1; who=beti Riya; trigger=phone nahi aaya; asked=1; perm=yes; reflected=1; risk=none]]"""
    values = {k.strip().lower(): v.strip() for k, v in _KV.findall(tag)}
    code = values.get("c", "")
    if code in cat.subproblems and code != state.code:
        state.code, state.questions_asked, state.permission, state.reflected = code, 0, "none", False
        state.shared_line = None
    for slot in cat.slots:
        if values.get(slot):
            state.slots[slot] = values[slot][:120]
    # "asked" is not trusted: the model repeats it on turns without a question. The caller counts a
    # question on turns it told Vyasa Ji to ask one (see count_question).
    if values.get("reflected") in ("1", "yes", "true"):
        state.reflected = True
    # The model may only report that it asked. Yes/no comes from the person's own words
    # (permission_answer): the model once read "phone nahi aaya" as a refusal.
    if values.get("perm") == "asked" and state.permission == "none":
        state.permission = "asked"
    if values.get("shared") and values["shared"] in cat.lines:
        state.shared_line = values["shared"]
    if values.get("risk") in HELPLINES:
        state.risk = values["risk"]
    if values.get("flags"):
        state.flags |= {f.strip() for f in values["flags"].split(",") if f.strip()}
    sub = cat.subproblems.get(state.code or "")
    if sub:
        state.flags |= set(sub.context_flags)
