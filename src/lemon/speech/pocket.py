"""Lemon's voice: Pocket TTS speaks while it is still thinking of the rest of the sentence, on the CPU."""

import asyncio
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from livekit.agents import DEFAULT_API_CONNECT_OPTIONS, APIConnectOptions, tts, utils
from pocket_tts import TTSModel

from .pace import Pace

VOICE_FILE = ".safetensors"
# Harshil wants it lively. More freedom gives more melody: 5.7 semitones here, 3.7 with the model's own setting of 0.3.
FREEDOM = 0.9
SPEED = 1.1  # the model speaks 154 words a minute
# Words that the voice says wrong, and the spelling that makes it say them right. The caller still reads the real word.
# Harshil chose this one by ear: with the real spelling, the end of his name got lost.
SOUNDS_LIKE = {"Harshil": "Harshill"}


def for_the_ear(text: str) -> str:
    for word, sound in SOUNDS_LIKE.items():
        text = re.sub(rf"\b{word}\b", sound, text)
    return text


class Pocket(tts.TTS):
    def __init__(self, *, language: str = "english", voice: str = "alba") -> None:
        path = Path(voice)
        saved = path.suffix == VOICE_FILE
        if not saved and (path.suffix or path.exists()):
            raise ValueError(f"'{voice}' is not a saved voice. Make one with: lemon clone {voice} my-voice{VOICE_FILE}")
        if saved and not path.is_file():
            raise FileNotFoundError(f"There is no voice at {path}")
        self._model = TTSModel.load_model(language=language, temp=FREEDOM)
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False), sample_rate=self._model.sample_rate, num_channels=1
        )
        self._voice = self._model.get_state_for_audio_prompt(path if saved else voice)
        # One thread: the model speaks one sentence at a time, in order.
        self._thread = ThreadPoolExecutor(1, thread_name_prefix="voice")

    @property
    def model(self) -> str:
        return "pocket-tts"

    @property
    def provider(self) -> str:
        return "local"

    def warm_up(self) -> None:
        """The first sentence is slow. Say it to nobody, before a caller waits for it."""
        for _ in self._model.generate_audio_stream(self._voice, "Hello."):
            pass

    def synthesize(self, text: str, *, conn_options: APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS) -> "_Sentence":
        return _Sentence(tts=self, input_text=text, conn_options=conn_options)

    async def aclose(self) -> None:
        self._thread.shutdown(wait=False, cancel_futures=True)


class _Sentence(tts.ChunkedStream):
    _tts: Pocket

    async def _run(self, output_emitter: tts.AudioEmitter) -> None:
        output_emitter.initialize(
            request_id=utils.shortuuid(),
            sample_rate=self._tts.sample_rate,
            num_channels=1,
            mime_type="audio/pcm",
            frame_size_ms=80,  # the model makes 80 ms at a time, so nothing waits in a buffer
        )
        loop, stop = asyncio.get_running_loop(), threading.Event()

        def send(sound: np.ndarray) -> None:
            if len(sound):
                pcm = (sound.clip(-1, 1) * 32767).astype(np.int16).tobytes()
                loop.call_soon_threadsafe(output_emitter.push, pcm)

        def speak() -> None:
            text, pace = for_the_ear(self._input_text), Pace(self._tts.sample_rate, SPEED)
            for piece in self._tts._model.generate_audio_stream(self._tts._voice, text, stop=stop):
                if stop.is_set():
                    return
                send(pace.push(piece.numpy()))
            send(pace.finish())

        try:
            await loop.run_in_executor(self._tts._thread, speak)
        finally:
            stop.set()  # the caller interrupted: stop the model too, not only the sound
