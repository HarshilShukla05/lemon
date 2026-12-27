"""Lemon's ears: Nemotron turns speech into text while the caller still speaks, on the CPU."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import sherpa_onnx
from huggingface_hub import snapshot_download
from livekit import rtc
from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectOptions, inference, stt, utils, vad
from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import AudioBuffer

from .cut_in import CutIn, voiced
from .names import right_names
from .short_words import LONGEST, ShortWords

REPO = "csukuangfj2/sherpa-onnx-nemotron-speech-streaming-en-0.6b-560ms-int8-2026-04-25"
REVISION = "52056fdc070914a48dcd68b31b44d6a6f5b85902"  # pinned: a changed model must be our choice
FILES = ["encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"]
log = logging.getLogger("lemon.ears")
STEP = 0.56  # it reads this many seconds at once


class Sentence:
    """One stretch of speech. Give it sound as it comes, and it gives the words so far."""

    def __init__(self, model: sherpa_onnx.OnlineRecognizer, short: ShortWords) -> None:
        self._model, self._stream, self._short = model, model.create_stream(), short
        self._sound: list[np.ndarray] = []  # the first two seconds, for a second opinion
        self._length = 0.0

    def hear(self, samples: np.ndarray, rate: int) -> str:
        """`samples` is one channel of 16-bit audio."""
        if self._length <= LONGEST:
            self._sound.append(samples)
        self._length += len(samples) / rate
        self._stream.accept_waveform(rate, samples.astype(np.float32) / 32768)
        return self._read()

    def finish(self, rate: int) -> str:
        # The last words wait for a full step. Silence fills it, so nobody has to wait for more sound.
        self._stream.accept_waveform(rate, np.zeros(int(rate * (STEP + 0.15)), np.float32))
        self._stream.input_finished()
        text = self._read()
        if self._sound and self._length <= LONGEST:
            other = self._short.read(np.concatenate(self._sound), rate)
            # Whoever heard more words is right: Nemotron loses the "bye" in "Okay, bye". It is better with names, so it wins a tie.
            if len(other.split()) > len(text.split()):
                return other
        return text

    def _read(self) -> str:
        while self._model.is_ready(self._stream):
            self._model.decode_stream(self._stream)
        return self._model.get_result(self._stream).strip()


class Nemotron(stt.STT):
    def __init__(self, *, threads: int = 2, silence: float = 0.35) -> None:
        """`silence`: after this many seconds of it, a stretch of speech is over."""
        super().__init__(capabilities=stt.STTCapabilities(streaming=True, interim_results=True))
        folder = snapshot_download(REPO, revision=REVISION, allow_patterns=FILES)
        encoder, decoder, joiner, tokens = (f"{folder}/{f}" for f in FILES)
        self._model = sherpa_onnx.OnlineRecognizer.from_transducer(
            encoder=encoder, decoder=decoder, joiner=joiner, tokens=tokens, num_threads=threads
        )
        self._short = ShortWords()
        self.cut_in = CutIn()
        self.voiced = 0.0  # seconds of real voice in the last sound
        self._thread = ThreadPoolExecutor(1, thread_name_prefix="ears")
        self._silence = silence

    @property
    def model(self) -> str:
        return "nemotron-streaming-en-0.6b"

    @property
    def provider(self) -> str:
        return "local"

    def sentence(self) -> Sentence:
        return Sentence(self._model, self._short)

    def warm_up(self) -> None:
        silence = np.zeros(16_000, np.int16)
        self.sentence().hear(silence, 16_000)
        self._short.read(silence, 16_000)

    def stream(
        self,
        *,
        language: NotGivenOr[str] = NOT_GIVEN,
        conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
    ) -> "_Listening":
        return _Listening(self, inference.VAD(min_silence_duration=self._silence), conn_options)

    async def _recognize_impl(
        self, buffer: AudioBuffer, *, language: NotGivenOr[str] = NOT_GIVEN, conn_options: APIConnectOptions
    ) -> stt.SpeechEvent:
        samples, rate = _samples(buffer)

        def read() -> str:
            s = self.sentence()
            s.hear(samples, rate)
            return s.finish(rate)

        text = await asyncio.get_running_loop().run_in_executor(self._thread, read)
        return _words(stt.SpeechEventType.FINAL_TRANSCRIPT, text)

    async def aclose(self) -> None:
        self._thread.shutdown(wait=False, cancel_futures=True)


def _samples(buffer: AudioBuffer) -> tuple[np.ndarray, int]:
    frame = rtc.combine_audio_frames(buffer)
    return np.frombuffer(frame.data, dtype=np.int16).reshape(-1, frame.num_channels)[:, 0], frame.sample_rate


def _words(kind: stt.SpeechEventType, text: str) -> stt.SpeechEvent:
    text = right_names(text)
    return stt.SpeechEvent(type=kind, alternatives=[stt.SpeechData(language="en", text=text)] if text else [])


class _Listening(stt.RecognizeStream):
    """Works only while somebody speaks, so silence and Lemon's own turns cost almost nothing."""

    _stt: Nemotron

    def __init__(self, ears: Nemotron, detector: vad.VAD, conn_options: APIConnectOptions) -> None:
        super().__init__(stt=ears, conn_options=conn_options)
        self._detector = detector

    async def _run(self) -> None:
        voice = self._detector.stream()
        kind, send = stt.SpeechEventType, self._event_ch.send_nowait
        loop = asyncio.get_running_loop()

        async def pass_on() -> None:
            async for sound in self._input_ch:
                if isinstance(sound, self._FlushSentinel):
                    voice.flush()
                else:
                    voice.push_frame(sound)
            voice.end_input()

        async def listen() -> None:
            ears, door = self._stt, self._stt.cut_in
            work = lambda f, *args: loop.run_in_executor(ears._thread, f, *args)
            sentence: Sentence | None = None
            said, rate, sound, over_lemon, open_door = "", 0, [], False, False

            async def lets_in(text: str) -> bool:
                """While Lemon speaks, "mhm" and quiet voices don't get through. While it listens, everything does."""
                nonlocal open_door
                if door.lemon_speaks and not open_door:
                    open_door = await work(door.allows, text, np.concatenate(sound), rate)
                    return open_door
                return True

            async for event in voice:
                if event.type is vad.VADEventType.START_OF_SPEECH:
                    sentence, said, sound = ears.sentence(), "", []
                    over_lemon, open_door = door.lemon_speaks, False
                    send(stt.SpeechEvent(kind.START_OF_SPEECH))
                elif event.type is vad.VADEventType.END_OF_SPEECH and sentence:
                    ears.voiced = await work(voiced, np.concatenate(sound), rate) if sound else 0.0
                    send(stt.SpeechEvent(kind.END_OF_SPEECH))
                    text = await work(sentence.finish, rate)
                    if text and await lets_in(text):
                        send(_words(kind.FINAL_TRANSCRIPT, text))
                        if not over_lemon and not door.lemon_speaks:
                            loop.run_in_executor(ears._thread, door.learn, np.concatenate(sound), rate)
                    elif text:
                        log.info("not an interruption")
                    sentence = None
                    continue
                if sentence and event.frames:
                    samples, rate = _samples(event.frames)
                    if len(sound) < 400:
                        sound.append(samples)
                    text = await work(sentence.hear, samples, rate)
                    if text and text != said and await lets_in(text):
                        said = text
                        send(_words(kind.INTERIM_TRANSCRIPT, text))

        tasks = [asyncio.create_task(pass_on()), asyncio.create_task(listen())]
        try:
            await asyncio.gather(*tasks)
        finally:
            await utils.aio.cancel_and_wait(*tasks)
            await voice.aclose()
