"""The tanpura from the product film, under every call and onboarding (Varun, 30 Nov).

Same recipe as the film's sounds.mjs: Pa, Sa', Sa', Sa (low), one pluck every 1.15 s, long jawari
decays. Rendered once as a seamless loop (pluck tails wrap around), then streamed as an endless
ambient track that ducks while Vyasa Ji speaks, as the film ducked it under narration.
`python -m vyasa.agent.music out.wav` writes the loop for the web app."""

from __future__ import annotations

import asyncio
import sys
import wave
from collections.abc import AsyncIterator, Callable
from functools import cache

import numpy as np
from livekit import rtc

SA = 138.59
NOTES = (SA * 1.5, SA * 2, SA * 2, SA)
PLUCK_S, DECAY_S = 1.15, 5.5
PLUCKS = 16  # 18.4 s loop: four full Pa-Sa-Sa-Sa cycles
FRAME_S = 0.02


@cache
def loop(rate: int = 24000) -> np.ndarray:
    """One seamless loop, float32 in [-1, 1], peak-normalised."""
    n = int(round(PLUCKS * PLUCK_S * rate))
    out = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(1)
    t = np.arange(int(DECAY_S * rate)) / rate
    attack = np.minimum(1.0, t / 0.01)
    for p in range(PLUCKS):
        f = NOTES[p % 4] * (1 + (rng.random() - 0.5) * 0.002)
        amp = 0.9 if p % 4 == 3 else 0.6
        note = np.zeros_like(t)
        for h in range(1, 15):
            ha = amp / h**0.9
            swell = 0.25 + h * 0.08  # jawari: upper partials bloom after the pluck
            fh = f * h * (1 + (0.0004 * h if h > 1 else 0))
            env = np.exp(-t * (0.7 + h * 0.06)) * (1.0 if h == 1 else (1 - np.exp(-t / swell)) * 1.4) * attack
            note += ha * env * np.sin(2 * np.pi * fh * t + rng.random() * 6.28)
        idx = (int(round(p * PLUCK_S * rate)) + np.arange(len(t))) % n  # tails wrap: seamless loop
        np.add.at(out, idx, note)
    return (out / np.abs(out).max()).astype(np.float32)


async def ambient(rate: int, speaking: Callable[[], bool], level: float, duck: float) -> AsyncIterator[rtc.AudioFrame]:
    """Endless tanpura frames for BackgroundAudioPlayer: `level` normally, `duck` while he speaks,
    with smooth gain changes and a fade-in at the start."""
    data = loop(rate)
    size = int(rate * FRAME_S)
    pos, gain = 0, 0.0
    while True:
        target = duck if speaking() else level
        ramp = gain + (target - gain) * np.minimum(1.0, np.arange(1, size + 1) / (rate * 0.4))
        idx = (pos + np.arange(size)) % len(data)
        pcm = (data[idx] * ramp * 32767).astype(np.int16)
        gain, pos = float(ramp[-1]), (pos + size) % len(data)
        yield rtc.AudioFrame(pcm.tobytes(), rate, 1, size)
        await asyncio.sleep(0)


def write_wav(path: str, rate: int = 44100, seconds_level: float = 1.0) -> None:
    pcm = (loop(rate) * seconds_level * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    write_wav(sys.argv[1])
