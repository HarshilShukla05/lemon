"""One phone call, from the greeting to the end."""

import asyncio
import json
import logging
from collections.abc import AsyncIterable, AsyncIterator
from contextlib import suppress

import httpx
from livekit import rtc
from livekit.agents import Agent, AgentSession, JobContext, ModelSettings, inference, stt, tts
from livekit.agents.voice import (
    AgentStateChangedEvent,
    ConversationItemAddedEvent,
    UserInputTranscribedEvent,
    UserStateChangedEvent,
    room_io,
)
from voxlock.livekit import VoxLockFilter

from ..config import Settings
from ..core import Action, Brain, Do, Role
from .bridge import CoreModel

log = logging.getLogger("lemon.call")

# The code says this, not the brain, so no brain can skip it.
WHO = "Hi! I'm Lemon, Harshil's AI assistant."
ASK = "Great to hear from you! Is it about a job, or something else?"
NOT_CLEAR = "Sorry, I didn't catch that. Once more?"
ONLY_ENGLISH = "Sorry, I only speak English for now!"
STILL_THERE = "Are you there?"
NO_ANSWER = "I can't hear you. Goodbye!"
TIME_UP = "We're out of time. Thanks for calling. Goodbye!"
CARD = "lemon.card"  # the page listens to this name
A_VOICE = 0.1  # seconds with a pitch. Noise has none, and short real words have about 0.15.
A_WORD = 0.7  # seconds, with the pause that ends it. A shorter sound is a cough or a click.
NO_WORDS_AFTER = 1.2  # the ears need about 0.3 s for the last words, so this is late enough


class Speaker(Agent):
    """The core gives whole sentences, so the voice starts on each one at once.

    LiveKit's own way is made for loose words. It holds a sentence back until the next one begins, and the caller waits.
    """

    async def tts_node(self, text: AsyncIterable[str], model_settings: ModelSettings) -> AsyncIterator[rtc.AudioFrame]:
        async for sentence in text:
            if sentence.strip():
                async with self.session.tts.synthesize(sentence.strip()) as sound:
                    async for piece in sound:
                        yield piece.frame


class Call:
    def __init__(self, ctx: JobContext, settings: Settings, brain: Brain, ears: stt.STT, voice: tts.TTS) -> None:
        self._ctx, self._settings = ctx, settings
        self._core = brain.open(Role.CALLER)
        self._ears = ears
        self._filter = VoxLockFilter()
        self._tasks: set[asyncio.Task[None]] = set()
        self._ending = False
        self._quiet = 0
        self._typing = False  # the card is on the screen. People don't talk while they type an email.
        self._not_clear = 0  # how many times in a row the ears got a voice but no words
        self._speaks_since: float | None = None
        self._words = False
        self.session = AgentSession(
            stt=ears,
            tts=voice,
            llm=CoreModel(self._core, self._do),
            vad=inference.VAD(min_silence_duration=0.35),
            user_away_timeout=settings.silence_seconds,
            tts_text_transforms=None,  # the core removes symbols, and a filter could cut a sentence into pieces
            turn_handling={
                # "v1-mini" runs on this machine. The other version sends the audio to LiveKit's cloud.
                "turn_detection": inference.TurnDetector(version="v1-mini"),
                # The words are ready about 0.45 s after the caller stops, so 0.55 s costs little. With 0.3 s, Lemon
                # cut in between "My name is Asha" and "and I work at Acme". The detector often thought that "Tomorrow, 5 pm" goes
                # on, and waited for all of the longest time. So that one is 1.8 s, not 2.5.
                "endpointing": {"min_delay": 0.55, "max_delay": 1.8},
                # Only words stop Lemon, and "mhm" is no word (speech/cut_in.py).
                "interruption": {"mode": "vad", "min_words": 1},
                # The core hears a turn once, so it must not get a guess of the turn.
                "preemptive_generation": {"enabled": False},
            },
        )
        self.session.on("user_state_changed", self._on_user_state)
        self.session.on("agent_state_changed", self._on_lemon_state)
        self.session.on("user_input_transcribed", self._on_words)
        self.session.on("conversation_item_added", self._on_item)
        ctx.room.on("data_received", self._on_data)

    async def run(self) -> None:
        await self.session.start(
            Speaker(instructions=""),
            room=self._ctx.room,
            # Only audio comes in. When either side leaves, the room is deleted.
            room_options=room_io.RoomOptions(
                # VoxLock keeps the caller's voice and takes out other people, breath and noise, before anything listens.
                audio_input=room_io.AudioInputOptions(sample_rate=16_000, noise_cancellation=self._filter),
                text_input=False,
                video_input=False,
                delete_room_on_close=True,
            ),
            record=False,  # no audio and no transcript leaves this machine
        )
        self._start(self._time_limit())
        self._start(self._free_times())
        await self.session.say(WHO, allow_interruptions=False)
        if not self._ending:
            self.session.say(ASK)

    def _start(self, work) -> None:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _do(self, step: Do) -> None:
        if step.action is Action.END_CALL:
            self._start(self._end())
        elif step.action is Action.BOOK:
            self._start(self._to_screen({"at": step.at, "name": step.name}))

    async def _free_times(self) -> None:
        """Harshil's free times, from the same address that the site itself uses."""
        if not self._settings.site:
            return
        try:
            caller = await self._ctx.wait_for_participant()
            async with httpx.AsyncClient(timeout=6) as http:
                times = (await http.get(f"{self._settings.site}/api/times")).raise_for_status().json()["times"]
        except RuntimeError:  # the caller left before the line was open
            return
        except (httpx.HTTPError, ValueError, KeyError) as error:
            log.warning("no free times: %s", type(error).__name__)
            return
        self._core.free_times(times, caller.attributes.get("zone"))

    async def _to_screen(self, card: dict) -> None:
        """The page shows the time, asks for the email and books it. So the email never passes through Lemon."""
        self._typing = True
        await self._ctx.room.local_participant.publish_data(json.dumps(card), reliable=True, topic=CARD)

    def _on_data(self, packet: rtc.DataPacket) -> None:
        """The page says how the booking went. A caller could fake this, but then only they hear a wrong sentence."""
        if packet.topic != CARD or self._ending:
            return
        self._typing = False
        ok = packet.data == b"booked"
        log.info("booking", extra={"ok": ok})
        self.session.say(self._core.booked(ok))
        if not ok:
            self._start(self._free_times())  # somebody else took it, so the list is old

    def caller_left(self) -> None:
        """LiveKit would play Lemon's last sentences to nobody, and the line would stay busy for seconds."""
        self._ending = True
        with suppress(RuntimeError):  # the session is closed already
            self.session.interrupt(force=True)

    async def _end(self, last_words: str | None = None) -> None:
        if self._ending:
            return
        self._ending = True
        if last_words:
            await self.session.interrupt(force=True)
            await self.session.say(last_words, allow_interruptions=False)
        self.session.shutdown(drain=True)  # finishes the sentence, then hangs up

    async def _time_limit(self) -> None:
        await asyncio.sleep(self._settings.max_call_seconds)
        await self._end(TIME_UP)

    def _on_words(self, event: UserInputTranscribedEvent) -> None:
        if event.transcript.strip():
            self._words, self._not_clear = True, 0

    def _on_lemon_state(self, event: AgentStateChangedEvent) -> None:
        if door := getattr(self._ears, "cut_in", None):
            door.lemon_speaks = event.new_state == "speaking"

    async def _answer_no_words(self) -> None:
        """Somebody spoke, and the ears got no words: Hindi, a mumble, a bad line. Silence would feel like a broken call."""
        await asyncio.sleep(NO_WORDS_AFTER)
        busy = self.session.agent_state in ("speaking", "thinking") or self.session.user_state == "speaking"
        # Breath and typing also wake the detector, but they have no pitch. They need no answer.
        if self._words or busy or self._ending or getattr(self._ears, "voiced", A_VOICE) < A_VOICE:
            return
        self._not_clear += 1
        log.info("no words", extra={"in_a_row": self._not_clear})
        if self._not_clear <= 2:  # after that it is probably a noise in the room, and Lemon stops asking
            self.session.say(NOT_CLEAR if self._not_clear == 1 else ONLY_ENGLISH)

    def _on_user_state(self, event: UserStateChangedEvent) -> None:
        now = asyncio.get_running_loop().time()
        if event.new_state == "speaking":
            self._quiet = 0
            self._words = False
            # A sound while Lemon speaks is handled by LiveKit: it stops Lemon, or lets it go on.
            self._speaks_since = None if self.session.agent_state == "speaking" else now
        elif event.old_state == "speaking" and self._speaks_since is not None:
            if now - self._speaks_since >= A_WORD:
                self._start(self._answer_no_words())
            self._speaks_since = None
        if event.new_state == "away" and not self._ending and not self._typing:
            self._quiet += 1
            if self._quiet == 1:
                self.session.say(STILL_THERE)
            else:
                self._start(self._end(NO_ANSWER))

    def _on_item(self, event: ConversationItemAddedEvent) -> None:
        """Times only. What people say never goes into a log."""
        metrics = getattr(event.item, "metrics", None) or {}
        wanted = ("transcription_delay", "end_of_turn_delay", "llm_node_ttft", "tts_node_ttfb", "e2e_latency")
        times = {k: round(metrics[k] * 1000) for k in wanted if metrics.get(k) is not None}
        if times:
            log.info("turn", extra={"role": event.item.role, "ms": times, "voice_filter": self._filter_state()})

    def _filter_state(self) -> str:
        """The filter works after it has heard the caller for some seconds. "late" is sound that it had no time for."""
        caller = self._filter._caller
        if caller is None or not caller.locked:
            return "learns the voice"
        late, caller.missed = caller.missed / max(caller.rate, 1), 0
        return f"on, {late:.1f} s late"
