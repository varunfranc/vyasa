"""The film's tanpura: a seamless loop that ducks while Vyasa Ji speaks."""

import numpy as np

from vyasa.agent import music


def test_loop_is_four_cycles_and_seamless():
    d = music.loop(8000)
    assert len(d) == round(music.PLUCKS * music.PLUCK_S * 8000)
    assert abs(float(np.abs(d).max()) - 1.0) < 1e-6
    assert abs(float(d[0] - d[-1])) < float(np.abs(np.diff(d)).mean())  # no click at the wrap


async def test_ambient_fades_in_and_ducks_under_speech():
    talking = [False]
    frames = music.ambient(8000, lambda: talking[0], level=0.12, duck=0.04)
    rms = lambda f: float(np.sqrt(np.mean(np.frombuffer(f.data, dtype=np.int16).astype(float) ** 2)))  # noqa: E731
    first = await anext(frames)
    for _ in range(100):  # 2 s: settled at the normal level
        normal = await anext(frames)
    talking[0] = True
    for _ in range(100):
        ducked = await anext(frames)
    assert rms(first) < rms(normal) and rms(ducked) < rms(normal) * 0.6
    assert first.sample_rate == 8000 and first.samples_per_channel == 160
