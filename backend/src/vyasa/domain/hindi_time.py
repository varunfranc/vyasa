"""Times the way people say them, in Devanagari for the TTS voice: साढ़े तीन बजे, सवा चार, पौने सात."""

from __future__ import annotations

from datetime import time

HOURS = ["बारह", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह", "बारह"]


def _h(hour: int) -> str:
    return HOURS[hour % 12 or 12]


def time_in_words(t: time) -> str:
    h, m = t.hour, round(t.minute / 5) * 5
    if m == 60:
        h, m = (h + 1) % 24, 0
    if m == 0:
        return f"{_h(h)} बजे"
    if m == 15:
        return f"सवा {_h(h)} बजे"
    if m == 30:
        if h % 12 == 1:
            return "डेढ़ बजे"
        if h % 12 == 2:
            return "ढाई बजे"
        return f"साढ़े {_h(h)} बजे"
    if m == 45:
        return f"पौने {_h(h + 1)} बजे"
    return f"{_h(h)} बजकर {m} मिनट"


def part_of_day(t: time) -> str:
    if t.hour < 4:
        return "रात"
    if t.hour < 12:
        return "सुबह"
    if t.hour < 16:
        return "दोपहर"
    if t.hour < 19:
        return "शाम"
    return "रात"
