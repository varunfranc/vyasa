"""The voice agent worker: joins each call room as Vyasa Ji.

Pipeline: Silero VAD -> Sarvam STT (Hindi/Hinglish) -> Claude (our own llm_node, streamed) ->
Sarvam TTS. Run: `vyasa-agent start` (or `dev` locally). Needs LIVEKIT_*, ANTHROPIC_API_KEY,
SARVAM_API_KEY and VYASA_DATABASE_URL.

Behaviour that comes straight from brand/voice:
- long endpointing: older speakers pause mid-thought; Vyasa Ji waits rather than interrupts
- silence: first quiet spell gets a gentle nudge, the second a way out ("Aaj rehne dijiye")
- closing ritual: the closing line, a soft bell, two seconds of silence, then the line drops
- hard time cap so a call never runs on
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterable, Callable
from datetime import UTC, datetime

from livekit import api, rtc
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, ModelSettings, cli, llm
from livekit.plugins import sarvam, silero

from vyasa.agent.convo import (
    REFUSAL_LINE,
    SILENCE_NUDGE,
    SILENCE_WAY_OUT,
    StageFilter,
    bell_pcm,
    to_claude_messages,
)
from vyasa.config import get_settings
from vyasa.db import session_scope
from vyasa.integrations import livekit as lk
from vyasa.integrations.speech import LANGUAGE_CODES
from vyasa.llm.claude import LiveTurn, stream_live_turn
from vyasa.llm.persona import PersonContext, live_system, pacing_note
from vyasa.models import Call, CallChannel, User
from vyasa.services import calls
from vyasa.services.users import build_context

log = logging.getLogger("vyasa.agent")
# LiveKit pre-forks idle job processes (11 by default in production), each loading the VAD model.
# One is plenty for a demo box; raise VYASA_AGENT_IDLE_PROCESSES for real morning peaks.
server = AgentServer(num_idle_processes=get_settings().agent_idle_processes)
BELL_RATE = 24000


def utcnow() -> datetime:
    return datetime.now(UTC)


class ClaudeViaLLMNode(llm.LLM):
    """Placeholder so LiveKit treats the session as having an LLM. Without one, LiveKit 1.9 refuses
    generate_reply() ("trying to generate reply without an LLM model") and silently skips replying
    to the user's turns. Every word actually comes from VyasJi.llm_node, which calls Claude itself,
    so chat() is never used."""

    @property
    def model(self) -> str:
        return get_settings().claude_model

    @property
    def provider(self) -> str:
        return "anthropic"

    def chat(self, **kwargs):  # noqa: ANN003, ANN201
        raise NotImplementedError("Vyasa Ji's replies come from VyasJi.llm_node")


class VyasJi(Agent):
    def __init__(self, person: PersonContext, max_s: float, on_stage: Callable[[str], None]) -> None:
        super().__init__(instructions="(managed in llm_node)")
        self.system = live_system(person)
        self.started = time.monotonic()
        self.max_s = max_s
        self.on_stage = on_stage  # publishes the "vj.stage" attribute for the call screen
        self.note: str | None = None  # one-shot instruction for the next turn (silence, time)
        self.end_requested = False
        self.end_reason = "complete"

    async def llm_node(
        self, chat_ctx: llm.ChatContext, tools: list[llm.Tool], model_settings: ModelSettings
    ) -> AsyncIterable[str]:
        items = [(m.role, m.text_content or "") for m in chat_ctx.messages()]
        note = self.note or pacing_note(time.monotonic() - self.started, self.max_s)
        self.note = None
        turn = LiveTurn()
        stage = StageFilter()
        try:
            async for chunk in stream_live_turn(self.system, to_claude_messages(items, note), turn):
                text = stage.feed(chunk)
                if stage.stage:
                    self.on_stage(stage.stage)
                    stage.stage = None
                if text:
                    yield text
            if tail := stage.flush():
                yield tail
        except Exception:
            log.exception("claude turn failed")
            if not turn.text:
                yield "Maaf kijiyega, awaaz theek se nahin aayi. Kya aap phir se bataenge?"
            return
        if turn.refused and not turn.text:
            yield REFUSAL_LINE
        if turn.end_call:
            self.end_requested = True
            self.end_reason = turn.end_reason or "complete"


async def _bell_frames() -> AsyncIterable[rtc.AudioFrame]:
    pcm = bell_pcm(BELL_RATE)
    step = BELL_RATE // 100 * 2  # 10 ms of 16-bit mono
    for i in range(0, len(pcm), step):
        chunk = pcm[i : i + step]
        yield rtc.AudioFrame(chunk, BELL_RATE, 1, len(chunk) // 2)


@server.rtc_session(agent_name=get_settings().livekit_agent_name)
async def entrypoint(ctx: JobContext) -> None:
    settings = get_settings()
    call_id = int(json.loads(ctx.job.metadata or "{}")["call_id"])

    async with session_scope() as s:
        call = await s.get(Call, call_id)
        if call is None:
            log.error("call %s not found", call_id)
            return
        user = await s.get(User, call.user_id)
        assert user is not None
        person = await build_context(s, user, utcnow(), call)
        channel, phone, language = call.channel, user.phone_e164, user.language

    await ctx.connect()

    # ---- ring
    try:
        if channel == CallChannel.PHONE:
            await lk.dial_out(ctx.room.name, phone, settings.ring_timeout_s, settings.max_call_minutes)
        else:
            await asyncio.wait_for(ctx.wait_for_participant(), timeout=settings.ring_timeout_s)
    except (TimeoutError, api.TwirpError) as exc:
        log.info("call %s not answered: %s", call_id, exc)
        async with session_scope() as s:
            await calls.mark_missed(s, call_id, utcnow(), "no_answer")
        await ctx.delete_room()
        return

    async with session_scope() as s:
        await calls.mark_in_progress(s, call_id, utcnow())

    # ---- converse
    max_s = settings.max_call_minutes * 60
    def publish_stage(stage: str) -> None:
        # The call screen's 5-step indicator reads this participant attribute.
        asyncio.create_task(ctx.room.local_participant.set_attributes({"vj.stage": stage}))

    agent = VyasJi(person, max_s, publish_stage)
    lang_code = LANGUAGE_CODES[language]
    session = AgentSession(
        llm=ClaudeViaLLMNode(),  # required by LiveKit; replies still come from llm_node
        vad=silero.VAD.load(),
        stt=sarvam.STT(language=lang_code, model=settings.sarvam_stt_model),
        tts=sarvam.TTS(target_language_code=lang_code, model=settings.sarvam_tts_model,
                       speaker=settings.sarvam_tts_speaker, pace=settings.sarvam_tts_pace),
        min_endpointing_delay=1.0,  # older speakers pause mid-sentence
        max_endpointing_delay=4.0,
        user_away_timeout=6.0,  # voice DNA: wait 4-6 s after a question before acting
    )
    turns: list[tuple[str, str]] = []
    silences = 0
    finished = asyncio.Event()
    ending = False

    @session.on("conversation_item_added")
    def _on_item(ev) -> None:
        item = ev.item
        if isinstance(item, llm.ChatMessage) and item.role in ("user", "assistant") and item.text_content:
            turns.append(("vyas" if item.role == "assistant" else "user", item.text_content))

    async def close_ritual(reason: str) -> None:
        nonlocal ending
        if ending:
            return
        ending = True
        publish_stage("closing")
        agent.end_reason = reason
        try:
            handle = session.say("(ghanti)", audio=_bell_frames(), add_to_chat_ctx=False, allow_interruptions=False)
            await handle.wait_for_playout()
            await asyncio.sleep(2.0)  # the beat of silence before the line drops
        finally:
            finished.set()

    @session.on("agent_state_changed")
    def _on_agent_state(ev) -> None:
        if ev.new_state == "listening" and agent.end_requested:
            asyncio.create_task(close_ritual(agent.end_reason))

    @session.on("user_state_changed")
    def _on_user_state(ev) -> None:
        nonlocal silences
        if ev.new_state == "speaking":
            silences = 0
            return
        if ev.new_state != "away" or ending or agent.end_requested:
            return
        silences += 1
        if silences == 1:
            agent.note = SILENCE_NUDGE
            session.generate_reply()
        else:
            agent.end_requested, agent.end_reason = True, "silence"
            session.say(SILENCE_WAY_OUT)

    @ctx.room.on("participant_disconnected")
    def _on_left(p: rtc.RemoteParticipant) -> None:
        if p.kind != rtc.ParticipantKind.PARTICIPANT_KIND_AGENT:
            agent.end_reason = "user_hung_up"
            finished.set()

    async def time_guard() -> None:
        await asyncio.sleep(max_s - 45)
        if not ending:
            agent.note = "Time check: the call must end now. Give the closing and call end_call."
            session.generate_reply()
        await asyncio.sleep(60)
        finished.set()  # absolute cap

    await session.start(agent=agent, room=ctx.room)
    # The call screen's stage dots should light up at once, not only after the first reply. A call
    # the person started skips the breath and opens with conversation.
    publish_stage("baatcheet" if person.call_kind == "on_demand" else "saans")
    guard = asyncio.create_task(time_guard())
    session.generate_reply()  # Vyasa Ji speaks first

    await finished.wait()
    guard.cancel()
    async with session_scope() as s:
        await calls.mark_completed(s, call_id, turns, utcnow(), agent.end_reason)
    await session.aclose()
    await ctx.delete_room()  # hangs up the SIP leg too


def run() -> None:
    logging.basicConfig(level=get_settings().log_level)
    cli.run_app(server)


if __name__ == "__main__":
    run()
