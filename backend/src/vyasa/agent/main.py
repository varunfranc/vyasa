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
from typing import Any

from livekit import api, rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    BackgroundAudioPlayer,
    JobContext,
    ModelSettings,
    cli,
    llm,
)
from livekit.plugins import sarvam, silero

from vyasa.agent import breath, cadence, music
from vyasa.agent.convo import (
    MUTED_NUDGE,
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
from vyasa.integrations.speech import LANGUAGE_CODES, speaker_for
from vyasa.llm.claude import LiveTurn, stream_live_turn
from vyasa.llm.persona import PersonContext, live_system, pacing_note
from vyasa.models import Call, CallChannel, User, WisdomEvent
from vyasa.services import calls
from vyasa.services import wisdom as wisdom_svc
from vyasa.services.users import build_context
from vyasa.services.wisdom import WisdomMemory
from vyasa.wisdom.catalog import catalog
from vyasa.wisdom.engine import WisdomState, apply_control, decide, permission_answer, safety_check
from vyasa.wisdom.opening import opening_directive, pick_daily_line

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
    def __init__(self, person: PersonContext, max_s: float, on_stage: Callable[[str], None],
                 memory: WisdomMemory | None = None,
                 on_safety: Callable[[str, str, str], None] | None = None,
                 reciter: sarvam.TTS | None = None) -> None:
        super().__init__(instructions="(managed in llm_node)")
        self.reciter = reciter  # the same voice, slower, for the original words of a verse
        self.system = live_system(person)
        self.started = time.monotonic()
        self.max_s = max_s
        self.on_stage = on_stage  # publishes the "vj.stage" attribute for the call screen
        self.note: str | None = None  # one-shot instruction for the next turn (silence, time)
        self.end_requested = False
        self.end_reason = "complete"
        # Wisdom flow (INDEX.md): state of the problem being worked through, steered turn by turn.
        self.wisdom = WisdomState()
        self.memory = memory or WisdomMemory(faith=False)
        self.on_safety = on_safety or (lambda kind, source, text: None)
        self._safety_logged: set[str] = set()
        self.opening_line: str | None = None  # today's thought, recorded at the end of the call

    def _steer(self, items: list[tuple[str, str]]) -> str | None:
        """Safety first on every turn, then the next step of the wisdom flow."""
        cat = catalog()
        last_user = next((t for r, t in reversed(items) if r == "user" and t.strip()), "")
        kind = safety_check(last_user, cat.subproblems.get(self.wisdom.code or ""))
        if kind:
            self.wisdom.risk = kind
            if kind not in self._safety_logged:
                self._safety_logged.add(kind)
                self.on_safety(kind, "phrase", last_user)
        if self.wisdom.permission == "asked" and (answer := permission_answer(last_user)):
            self.wisdom.permission = answer  # "haan, sunaiye" -> the line is shared on this very turn
        directive = decide(self.wisdom, cat, self.memory.faith, self.memory.recent_ids,
                           get_settings().wisdom_include_unverified)
        if directive.action == "reflect_ask":
            self.wisdom.questions_asked += 1  # counted when we ask, not from the model's own report
        return directive.text or None

    async def llm_node(
        self, chat_ctx: llm.ChatContext, tools: list[llm.Tool], model_settings: ModelSettings
    ) -> AsyncIterable[str]:
        items = [(m.role, m.text_content or "") for m in chat_ctx.messages()]
        steering = self._steer(items)
        pacing = self.note or pacing_note(time.monotonic() - self.started, self.max_s)
        self.note = None
        note = "\n\n".join(n for n in (steering, pacing) if n) or None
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
            if stage.control:
                had_risk = self.wisdom.risk
                apply_control(self.wisdom, stage.control, catalog())
                if self.wisdom.risk and not had_risk and self.wisdom.risk not in self._safety_logged:
                    self._safety_logged.add(self.wisdom.risk)
                    self.on_safety(self.wisdom.risk, "model", items[-1][1] if items else "")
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

    async def tts_node(self, text: AsyncIterable[str], model_settings: ModelSettings) -> AsyncIterable[rtc.AudioFrame]:
        speak = lambda t: Agent.default.tts_node(self, t, model_settings)  # noqa: E731
        if self.reciter is None:
            async for frame in speak(cadence.strip_marks_stream(text)):
                yield frame
            return
        rate = self.reciter.sample_rate

        async def recite(words: str) -> AsyncIterable[rtc.AudioFrame]:
            async for ev in self.reciter.synthesize(words):
                yield ev.frame

        def silence(seconds: float) -> rtc.AudioFrame:
            n = int(rate * seconds)
            return rtc.AudioFrame(data=b"\x00\x00" * n, sample_rate=rate, num_channels=1, samples_per_channel=n)

        async for frame in cadence.route(text, speak, recite, silence):
            yield frame

    async def transcription_node(self, text: AsyncIterable[Any], model_settings: ModelSettings) -> AsyncIterable[Any]:
        """Captions and the chat record never carry the verse marks."""
        async for delta in text:
            yield cadence.strip_marks(delta) if isinstance(delta, str) and (
                cadence.OPEN in delta or cadence.CLOSE in delta) else delta


async def _pcm_frames(pcm: bytes, rate: int = breath.RATE) -> AsyncIterable[rtc.AudioFrame]:
    step = rate // 100 * 2  # 10 ms of 16-bit mono
    for i in range(0, len(pcm), step):
        chunk = pcm[i : i + step]
        yield rtc.AudioFrame(chunk, rate, 1, len(chunk) // 2)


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
        memory = await wisdom_svc.load_memory(s, user, utcnow())
        person.wisdom_note = memory.status_check
        channel, phone, language, user_id = call.channel, user.phone_e164, user.language, user.id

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

    async def _log_safety(kind: str, source: str, text: str) -> None:
        try:
            async with session_scope() as s:
                await wisdom_svc.log_safety(s, user_id, call_id, kind, source, text)
        except Exception:
            log.exception("could not log safety event")

    def on_safety(kind: str, source: str, text: str) -> None:
        asyncio.create_task(_log_safety(kind, source, text))

    lang_code = LANGUAGE_CODES[language]
    reciter = sarvam.TTS(target_language_code=lang_code, model=settings.sarvam_tts_model,
                         speaker=speaker_for(language), pace=settings.sarvam_shloka_pace,
                         temperature=settings.sarvam_tts_temperature)
    agent = VyasJi(person, max_s, publish_stage, memory=memory, on_safety=on_safety, reciter=reciter)
    session = AgentSession(
        llm=ClaudeViaLLMNode(),  # required by LiveKit; replies still come from llm_node
        vad=silero.VAD.load(),
        stt=sarvam.STT(language=lang_code, model=settings.sarvam_stt_model),
        tts=sarvam.TTS(target_language_code=lang_code, model=settings.sarvam_tts_model,
                       speaker=speaker_for(language), pace=settings.sarvam_tts_pace,
                       temperature=settings.sarvam_tts_temperature),
        min_endpointing_delay=1.0,  # older speakers pause mid-sentence
        max_endpointing_delay=4.0,
        user_away_timeout=6.0,  # voice DNA: wait 4-6 s after a question before acting
    )
    turns: list[tuple[str, str]] = []
    speaking = [False]  # agent is talking: the tanpura ducks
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
        speaking[0] = ev.new_state == "speaking"
        if ev.new_state == "listening" and agent.end_requested:
            asyncio.create_task(close_ritual(agent.end_reason))

    def user_muted() -> bool:
        """The person tapped mute in the app (their mic track is muted)."""
        for p in ctx.room.remote_participants.values():
            if p.kind == rtc.ParticipantKind.PARTICIPANT_KIND_AGENT:
                continue
            for pub in p.track_publications.values():
                if pub.kind == rtc.TrackKind.KIND_AUDIO and pub.muted:
                    return True
        return False

    muted_told = False

    @session.on("user_state_changed")
    def _on_user_state(ev) -> None:
        nonlocal silences, muted_told
        if ev.new_state == "speaking":
            silences, muted_told = 0, False
            return
        if ev.new_state != "away" or ending or agent.end_requested:
            return
        if user_muted():  # muted is not "away": never end the call for it; say so once, gently
            if not muted_told:
                muted_told = True
                agent.note = MUTED_NUDGE
                session.generate_reply()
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
    # The film's tanpura under the whole call, softer while Vyasa Ji speaks.
    bgm: BackgroundAudioPlayer | None = None
    if settings.call_music_level > 0:
        try:
            bgm = BackgroundAudioPlayer(ambient_sound=music.ambient(
                24000, lambda: speaking[0], settings.call_music_level, settings.call_music_duck))
            await bgm.start(room=ctx.room, agent_session=session)
        except Exception:
            log.exception("background music could not start; the call goes on without it")
            bgm = None
    publish_stage("saans")  # the dots light up at once; the breath (after the first-call welcome) comes first
    guard = asyncio.create_task(time_guard())

    # Opening (Varun, 30 Nov): value before questions. 1) a counted, guided breath, scripted and
    # played by us with real silence; 2) today's thought, one real repository line; 3) only then
    # a question about their day.
    # First call: a scripted welcome (who he is, thanks, a blessing, how calls go) before the breath.
    # Nothing interrupts the welcome or the breath: the mic is not listened to while they play, and
    # anything said meanwhile (people count along) is dropped instead of being answered afterwards.
    rounds = 1 if person.call_kind == "on_demand" else 2
    first = person.first_call
    session.input.set_audio_enabled(False)
    try:
        pcm = await breath.render(language, rounds, person.name, first)
        handle = session.say(breath.transcript(language, rounds, person.name, first), audio=_pcm_frames(pcm),
                             allow_interruptions=False, add_to_chat_ctx=True)
        await handle.wait_for_playout()
    except Exception:
        log.exception("breath could not be played; going straight to today's thought")
    finally:
        session.clear_user_turn()
        session.input.set_audio_enabled(True)
    daily = pick_daily_line(catalog(), memory.focus_code, memory.faith, memory.recent_ids,
                            get_settings().wisdom_include_unverified)
    agent.opening_line = daily.id if daily else None
    agent.note = opening_directive(daily, person.call_kind)
    session.generate_reply()  # today's thought, then one soft question

    await finished.wait()
    guard.cancel()
    async with session_scope() as s:
        await calls.mark_completed(s, call_id, turns, utcnow(), agent.end_reason)
    try:  # wisdom flow: remember the problem, schedule the L2 note, close today's status check
        async with session_scope() as s:
            u = await s.get(User, user_id)
            if u is not None:
                await wisdom_svc.record_call(s, u, call_id, agent.wisdom, utcnow())
                if agent.opening_line:  # today's thought: not repeated for 14 days
                    s.add(WisdomEvent(user_id=user_id, call_id=call_id, code="DAILY", slots={},
                                      line_id=agent.opening_line))
            if memory.status_event_id and len(turns) > 2:
                await wisdom_svc.mark_status_checked(s, memory.status_event_id, utcnow())
    except Exception:
        log.exception("could not record wisdom for call %s", call_id)
    if bgm is not None:
        await bgm.aclose()
    await session.aclose()
    await ctx.delete_room()  # hangs up the SIP leg too


def run() -> None:
    logging.basicConfig(level=get_settings().log_level)
    cli.run_app(server)


if __name__ == "__main__":
    run()
