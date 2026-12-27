"""A second opinion for short sounds. Nemotron loses a lone "Bye", and this small model is good at that. It takes 0.03 s."""

import re

import numpy as np
import sherpa_onnx
from huggingface_hub import snapshot_download

REPO = "csukuangfj2/sherpa-onnx-moonshine-base-en-quantized-2026-02-27"
REVISION = "8f4d6c58c03d40bcea40043bb7120a878f2bbef6"
FILES = ["encoder_model.ort", "decoder_model_merged.ort", "tokens.txt"]
LONGEST = 2.0  # seconds. In a longer sound without words, it would only guess.


class ShortWords:
    def __init__(self) -> None:
        folder = snapshot_download(REPO, revision=REVISION, allow_patterns=FILES)
        encoder, decoder, tokens = (f"{folder}/{f}" for f in FILES)
        self._model = sherpa_onnx.OfflineRecognizer.from_moonshine_v2(
            encoder=encoder, decoder=decoder, tokens=tokens, num_threads=2
        )

    def read(self, samples: np.ndarray, rate: int) -> str:
        stream = self._model.create_stream()
        stream.accept_waveform(rate, samples.astype(np.float32) / 32768)
        self._model.decode_stream(stream)
        # No short sentence ends in "by", but many callers end with "bye".
        return re.sub(r"\bby([.!?]?)$", r"bye\1", stream.result.text.strip())
