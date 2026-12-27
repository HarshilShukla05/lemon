"""A whole call: a scripted person phones Lemon through a real call server. Run with: pytest -m call -s"""

import asyncio
import functools
import os
import time

import numpy as np
import pytest
from livekit import api, rtc

pytestmark = pytest.mark.call
LOUD = 500


def within(seconds: float):
    """A call that hangs must fail, not wait forever."""

    def wrap(test):
        @functools.wraps(test)
        async def run(*args, **kwargs):
            async with asyncio.timeout(seconds):
                await test(*args, **kwargs)

        return run

    return wrap


def token(room: str) -> str:
    dispatch = api.RoomConfiguration(agents=[api.RoomAgentDispatch(agent_name="lemon")])
    grants = api.VideoGrants(room_join=True, room=room, can_publish=True, can_subscribe=True)
    return api.AccessToken().with_identity("test-caller").with_grants(grants).with_room_config(dispatch).to_jwt()


class Person:
    """A caller with an open microphone. Writes down what Lemon says, and when Lemon makes a sound."""

    def __init__(self, voice) -> None:
        self.voice, self.rate, self.room = voice, voice.sample_rate, rtc.Room()
        self.lemon: list[str] = []
        self.sound_at: list[float] = []
        self.gone = asyncio.Event()
        self._tasks: list[asyncio.Future] = []
        self._words = np.zeros(0, dtype=np.int16)

    async def dial(self) -> None:
        async def read(reader):
            if text := (await reader.read_all()).strip():
                self.lemon.append(text)

        async def listen(track):
            async for e in rtc.AudioStream(track):
                if np.abs(np.frombuffer(e.frame.data, dtype=np.int16)).max() > LOUD:
                    self.sound_at.append(time.perf_counter())

        def run(work):
            self._tasks.append(asyncio.ensure_future(work))

        self.room.register_text_stream_handler(
            "lk.transcription", lambda reader, who: run(read(reader)) if who != "test-caller" else None
        )
        self.room.on("track_subscribed", lambda track, *_: run(listen(track)))
        self.room.on("disconnected", lambda *_: self.gone.set())
        await self.room.connect(os.environ["LIVEKIT_URL"], token(f"test-{time.time_ns()}"))
        self._mic = rtc.AudioSource(self.rate, 1, queue_size_ms=60)
        track = rtc.LocalAudioTrack.create_audio_track("mic", self._mic)
        await self.room.local_participant.publish_track(
            track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
        )
        run(self._open_mic())

    async def _open_mic(self) -> None:
        """Sends the next words, or silence, all the time. A real microphone does the same."""
        step = self.rate // 50
        while True:
            now, self._words = self._words[:step], self._words[step:]
            now = np.pad(now, (0, step - len(now)))
            await self._mic.capture_frame(rtc.AudioFrame(now.tobytes(), self.rate, 1, step))

    async def speak(self, text: str) -> tuple[float, float]:
        """Says a sentence. Returns when it began and when it ended."""
        samples = np.frombuffer((await self.voice.synthesize(text).collect()).data, dtype=np.int16)
        loud = np.nonzero(np.abs(samples) > LOUD)[0]
        self._words = samples[loud[0] : loud[-1] + 1]  # no silence at the ends, so the clock is honest
        began = time.perf_counter()
        while len(self._words):
            await asyncio.sleep(0.005)
        return began, time.perf_counter()

    async def answer(self, after: float) -> float:
        """Waits for Lemon's first sound, and returns the seconds of silence before it."""
        while not self.sound_at or self.sound_at[-1] < after:
            await asyncio.sleep(0.01)
            assert time.perf_counter() - after < 8, "Lemon didn't answer"
        return next(t for t in self.sound_at if t > after) - after

    async def quiet(self, seconds: float = 1.0) -> None:
        """Waits until Lemon has stopped speaking."""
        while not self.sound_at or time.perf_counter() - self.sound_at[-1] < seconds:
            await asyncio.sleep(0.02)

    async def say(self, text: str) -> float:
        _, end = await self.speak(text)
        wait = await self.answer(end)
        await self.quiet()
        return wait

    async def hang_up(self) -> None:
        for t in self._tasks:
            t.cancel()
        await self.room.disconnect()


@pytest.fixture(scope="module")
def voice():
    from lemon.speech.pocket import Pocket

    v = Pocket(voice="marius")
    v.warm_up()
    return v


@pytest.fixture
async def person(voice):
    p = Person(voice)
    async with asyncio.timeout(10):
        await p.dial()
    yield p
    async with asyncio.timeout(10):
        await p.hang_up()


@within(55)
async def test_a_whole_call(person):
    await person.quiet(1.2)
    print("\nLemon greeted")
    waits = [
        await person.say("Hi, we are hiring a backend engineer."),
        await person.say("My name is Asha, and I work at Acme."),
        await person.say("Can you hear me well?"),
        await person.say("Okay, thank you, goodbye."),
    ]
    await asyncio.wait_for(person.gone.wait(), 15)
    print("\nSilence before each answer:", [round(w, 2) for w in waits])
    print("Lemon said:", *person.lemon, sep="\n  ")
    said = " ".join(person.lemon)
    assert "AI assistant" in said and "which company" in said and "can't connect you" in said and "Goodbye" in said
    assert max(waits) < 2


@within(40)
async def test_a_caller_can_interrupt(person):
    await person.quiet(1.2)
    await person.say("Hello, I have a question.")
    _, end = await person.speak("My name is Asha.")
    await person.answer(end)  # this answer takes about 10 seconds
    await asyncio.sleep(1.5)
    began, _ = await person.speak("Sorry, please stop, I need to say one more thing.")
    during = [t for t in person.sound_at if began < t < began + 6]
    # Lemon must fall silent while the caller still speaks. Then it may answer.
    stopped = next((a for a, b in zip(during, during[1:] + [began + 6]) if b - a > 0.6), None)
    assert stopped is not None, "Lemon never stopped"
    print(f"\nLemon stopped {stopped - began:.2f} s after the caller began to talk")
    assert stopped - began < 1.5
