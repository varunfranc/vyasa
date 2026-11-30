"""How every call opens (Varun, 30 Nov: "show value before asking about my day"):

    1. breath, scripted and counted (agent/breath.py), never improvised
    2. today's thought: one real line from the wisdom repository, picked here
    3. only then one soft question about their day; the wisdom flow takes it from there
"""

from __future__ import annotations

from vyasa.wisdom.catalog import Catalog, Line
from vyasa.wisdom.engine import pick_line

# For when nothing is known yet about what is on their mind: uplifting, not devotional, checked.
GENERAL_LINES = [
    "TAITTIRIYA_3_6", "BG_6_5", "RV_1_89_1", "BG_2_14", "BG_6_17",
    "KATHA_1_3_14", "ASHTAVAKRA_1_11", "BG_2_47", "RCM_PARHIT", "SUBH_UDYAMENA",
]  # fmt: skip


def pick_daily_line(cat: Catalog, focus_code: str | None, faith: bool, recent: set[str],
                    include_unverified: bool = False) -> Line | None:
    """The problem on their mind, if known (onboarding or a recent call), else the general pool.
    Same rules as everywhere: faith opt-in for [D], [V] held back, nothing from the last 14 days."""
    sub = cat.subproblems.get(focus_code or "")
    if sub is not None and (faith or not sub.faith_only):
        line = pick_line(sub, cat, faith, set(), recent, include_unverified)
        if line is not None:
            return line
    for lid in GENERAL_LINES:
        line = cat.lines.get(lid)
        if line and line.id not in recent and (faith or not line.devotional) and (include_unverified or not line.verify):
            return line
    return None


def opening_directive(line: Line | None, call_kind: str) -> str:
    """Steering for Vyasa Ji's first words, right after the breathing."""
    if call_kind == "on_demand":
        ask = 'then ask gently what made them call today, e.g. "Aaj mann mein kya hai, bataiye."'
    else:
        ask = 'then ask one soft question about their day, e.g. "Aaj din kaisa shuru hua?"'
    if line is None:
        return (f"You have just guided the breathing. Say \"Bahut achha.\" In one sentence, offer a simple, "
                f"warm thought for the day (no scripture), {ask} Begin your reply with [[vichaar]].")
    return (
        "You have just guided the breathing. Say \"Bahut achha.\" Then share today's thought from the "
        f"wisdom repository (id {line.id}, {line.source} {line.ref}). You may say the first few words of "
        f"the original, wrapped in [[shloka]]...[[/shloka]], then its meaning in simple spoken words:\n  {line.text}\n  Meaning: {line.meaning}\n"
        f"  Why it matters: {line.value}\n"
        "Two short sentences for the thought, one small practical takeaway for today, "
        f"{ask} Do not invent any other verse or story. Begin your reply with [[vichaar]] and report "
        f"shared={line.id} in your control tag."
    )
