"""One phone call, from the greeting to the end."""

import asyncio
import logging
from pathlib import Path

from livekit.agents import Agent, AgentSession, JobContext, inference, stt, tts
from livekit.agents.voice import ConversationItemAddedEvent, UserStateChangedEvent, room_io

from ..config import Settings
from ..core import Action, Brain, Role
from .bridge import CoreModel

log = logging.getLogger("lemon.call")

WHO = "Hi, I'm Lemon, Harshil's AI assistant."
STOCK_VOICE = "I'm an AI, not a person."
CLONED_VOICE = "This is an AI copy of Harshil's voice, not him."
ASK = "Are you calling about a job, or something else?"
STILL_THERE = "Are you still there?"
NO_ANSWER = "I can't hear you, so I'll end the call. Goodbye!"
TIME_UP = "We've reached the time limit for a call, so I have to stop here. Thanks for calling. Goodbye!"


def greeting(voice: str) -> str:
    """The code says this, not the brain, so no brain can skip it."""
    return f"{WHO} {CLONED_VOICE if Path(voice).suffix else STOCK_VOICE}"


class Call:
    def __init__(self, ctx: JobContext, settings: Settings, brain: Brain, ears: stt.STT, voice: tts.TTS) -> None:
        self._ctx, self._settings = ctx, settings
        self._tasks: set[asyncio.Task[None]] = set()
        self._ending = False
        self._quiet = 0
        self.session = AgentSession(
            stt=ears,
            tts=voice,
            llm=CoreModel(brain.open(Role.CALLER), self._do),
            vad=inference.VAD(min_silence_duration=0.35),
            user_away_timeout=settings.silence_seconds,
            turn_handling={
                # "v1-mini" runs on this machine. The other version sends the audio to LiveKit's cloud.
                "turn_detection": inference.TurnDetector(version="v1-mini"),
                # The words are ready about 0.45 s after the caller stops, so 0.55 s costs little. With 0.3 s, Lemon
                # cut in between "My name is Asha" and "and I work at Acme".
                "endpointing": {"min_delay": 0.55, "max_delay": 2.5},
                "interruption": {"mode": "vad"},
                # The core hears a turn once, so it must not get a guess of the turn.
                "preemptive_generation": {"enabled": False},
            },
        )
        self.session.on("user_state_changed", self._on_user_state)
        self.session.on("conversation_item_added", self._on_item)

    async def run(self) -> None:
        await self.session.start(
            Agent(instructions=""),
            room=self._ctx.room,
            # Only audio comes in. When either side leaves, the room is deleted.
            room_options=room_io.RoomOptions(text_input=False, video_input=False, delete_room_on_close=True),
            record=False,  # no audio and no transcript leaves this machine
        )
        self._start(self._time_limit())
        await self.session.say(greeting(self._settings.voice), allow_interruptions=False)
        self.session.say(ASK)

    def _start(self, work) -> None:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _do(self, action: Action) -> None:
        if action is Action.END_CALL:
            self._start(self._end())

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

    def _on_user_state(self, event: UserStateChangedEvent) -> None:
        if event.new_state == "speaking":
            self._quiet = 0
        elif event.new_state == "away" and not self._ending:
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
            log.info("turn", extra={"role": event.item.role, "ms": times})
