"""Lemon's ears: Moonshine turns one stretch of speech into text, on the CPU."""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import sherpa_onnx
from huggingface_hub import snapshot_download
from livekit import rtc
from livekit.agents import APIConnectOptions, stt
from livekit.agents.types import NOT_GIVEN, NotGivenOr
from livekit.agents.utils import AudioBuffer

REPO = "csukuangfj2/sherpa-onnx-moonshine-base-en-quantized-2026-02-27"
REVISION = "8f4d6c58c03d40bcea40043bb7120a878f2bbef6"  # pinned: a changed model must be our choice
FILES = ["encoder_model.ort", "decoder_model_merged.ort", "tokens.txt"]
RATE = 16_000


class Moonshine(stt.STT):
    def __init__(self, *, threads: int = 2) -> None:
        # It hears whole stretches, not a stream. LiveKit cuts them with its voice detector.
        super().__init__(capabilities=stt.STTCapabilities(streaming=False, interim_results=False))
        folder = snapshot_download(REPO, revision=REVISION, allow_patterns=FILES)
        encoder, decoder, tokens = (f"{folder}/{f}" for f in FILES)
        self._model = sherpa_onnx.OfflineRecognizer.from_moonshine_v2(
            encoder=encoder, decoder=decoder, tokens=tokens, num_threads=threads
        )
        self._thread = ThreadPoolExecutor(1, thread_name_prefix="ears")

    @property
    def model(self) -> str:
        return "moonshine-base-en"

    @property
    def provider(self) -> str:
        return "local"

    def transcribe(self, samples: np.ndarray, rate: int) -> str:
        """`samples` is one channel of 16-bit audio."""
        stream = self._model.create_stream()
        stream.accept_waveform(rate, samples.astype(np.float32) / 32768)
        self._model.decode_stream(stream)
        return stream.result.text.strip()

    async def _recognize_impl(
        self, buffer: AudioBuffer, *, language: NotGivenOr[str] = NOT_GIVEN, conn_options: APIConnectOptions
    ) -> stt.SpeechEvent:
        frame = rtc.combine_audio_frames(buffer)
        samples = np.frombuffer(frame.data, dtype=np.int16).reshape(-1, frame.num_channels)[:, 0]
        text = await asyncio.get_running_loop().run_in_executor(
            self._thread, self.transcribe, samples, frame.sample_rate
        )
        return stt.SpeechEvent(
            type=stt.SpeechEventType.FINAL_TRANSCRIPT,
            alternatives=[stt.SpeechData(language="en", text=text)] if text else [],
        )

    async def aclose(self) -> None:
        self._thread.shutdown(wait=False, cancel_futures=True)
