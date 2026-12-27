"""The real models. Lemon speaks a sentence, and Lemon's ears must understand it. Run with: pytest -m models"""

import time

import numpy as np
import pytest

pytestmark = pytest.mark.models
SENTENCE = "Let me try to reach him now. Please stay on the line."


@pytest.fixture(scope="module")
def engines():
    from lemon.speech import language

    en = language("en")
    voice = en.voice("alba")
    voice.warm_up()
    return en.ears(), voice


async def test_the_ears_understand_the_voice(engines):
    ears, voice = engines
    frame = await voice.synthesize(SENTENCE).collect()
    heard = ears.transcribe(np.frombuffer(frame.data, dtype=np.int16), frame.sample_rate).lower()
    assert "reach him now" in heard and "stay on the line" in heard


async def test_an_interrupted_voice_stops_working(engines):
    _, voice = engines
    stream = voice.synthesize(SENTENCE * 6)
    await anext(stream)
    await stream.aclose()
    start = time.perf_counter()
    await voice.synthesize("Yes.").collect()  # the same thread: it waits if the old sentence still runs
    assert time.perf_counter() - start < 2


async def test_a_wav_file_is_not_a_voice():
    from lemon.speech.pocket import Pocket

    with pytest.raises(ValueError, match="lemon clone"):
        Pocket(voice="me.wav")
