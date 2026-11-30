"""Shlokas are recited, not chatted. Claude wraps the original words of a verse in
[[shloka]]...[[/shloka]]; StageFilter turns those tags into the two private-use marks below, and
`route` sends the marked words to a slower voice with a pause on either side while everything else
streams through the normal voice. The marks never reach captions or the chat record (`strip_marks`)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterable, AsyncIterator, Callable
from typing import Any

log = logging.getLogger(__name__)

OPEN, CLOSE = "", ""
BEFORE_S, AFTER_S = 0.6, 1.2  # a breath before the verse, and room for it to land after


def strip_marks(text: str) -> str:
    return text.replace(OPEN, "").replace(CLOSE, "")


async def _drain(q: asyncio.Queue[str | None]) -> AsyncIterator[str]:
    while (chunk := await q.get()) is not None:
        yield chunk


async def route[F](
    text: AsyncIterable[str],
    speak: Callable[[AsyncIterable[str]], AsyncIterable[F]],
    recite: Callable[[str], AsyncIterable[F]],
    silence: Callable[[float], F],
) -> AsyncIterator[F]:
    """Audio for one reply, in order. Normal stretches stream into `speak` as they arrive; a verse is
    collected whole and given to `recite`. An unclosed verse at the end is still recited."""
    segs: asyncio.Queue[tuple[str, Any] | None] = asyncio.Queue()

    async def produce() -> None:
        ch: asyncio.Queue[str | None] | None = None
        verse: list[str] | None = None

        async def close_normal() -> None:
            nonlocal ch
            if ch is not None:
                await ch.put(None)
                ch = None

        async def end_verse() -> None:
            nonlocal verse
            words = "".join(verse or []).strip()
            verse = None
            if words:
                await segs.put(("recite", words))

        try:
            async for chunk in text:
                while chunk:
                    if verse is None:
                        i = chunk.find(OPEN)
                        part, chunk = (chunk, "") if i < 0 else (chunk[:i], chunk[i + 1 :])
                        part = part.replace(CLOSE, "")
                        if part.strip() or (ch is not None and part):
                            if ch is None:
                                ch = asyncio.Queue()
                                await segs.put(("speak", ch))
                            await ch.put(part)
                        if i >= 0:
                            await close_normal()
                            verse = []
                    else:
                        j = chunk.find(CLOSE)
                        part, chunk = (chunk, "") if j < 0 else (chunk[:j], chunk[j + 1 :])
                        verse.append(part.replace(OPEN, ""))
                        if j >= 0:
                            await end_verse()
            if verse is not None:
                await end_verse()
        except Exception:
            log.exception("reading the reply for speech failed")
        finally:
            await close_normal()
            await segs.put(None)

    task = asyncio.create_task(produce())
    try:
        while (seg := await segs.get()) is not None:
            kind, body = seg
            if kind == "speak":
                async for frame in speak(_drain(body)):
                    yield frame
            else:
                yield silence(BEFORE_S)
                async for frame in recite(body):
                    yield frame
                yield silence(AFTER_S)
    finally:
        task.cancel()


async def strip_marks_stream(text: AsyncIterable[str]) -> AsyncIterator[str]:
    async for chunk in text:
        yield strip_marks(chunk)
