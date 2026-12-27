"""The real models. Lemon speaks a sentence, and Lemon's ears must understand it. Run with: pytest -m models"""

import re
import time

import numpy as np
import pytest
from livekit import rtc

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
    heard = (await ears.recognize(frame)).alternatives[0].text.lower()
    assert "reach him now" in heard and "stay on the line" in heard


async def test_the_words_come_while_the_person_speaks(engines):
    ears, voice = engines
    frame = await voice.synthesize(SENTENCE).collect()
    sound = np.concatenate([np.frombuffer(frame.data, dtype=np.int16), np.zeros(frame.sample_rate, dtype=np.int16)])
    stream, step = ears.stream(), frame.sample_rate // 50
    for i in range(0, len(sound) - step, step):
        stream.push_frame(rtc.AudioFrame(sound[i : i + step].tobytes(), frame.sample_rate, 1, step))
    stream.end_input()
    events = [e async for e in stream]
    kinds = [e.type for e in events]
    assert kinds.index("start_of_speech") < kinds.index("interim_transcript") < kinds.index("final_transcript")
    final = " ".join(e.alternatives[0].text for e in events if e.type == "final_transcript").lower()
    assert "reach him now" in final and "stay on the line" in final


async def through_the_detector(ears, frame) -> str:
    """The way of a real call: sound comes piece by piece, and the detector cuts it."""
    quiet = np.zeros(frame.sample_rate, dtype=np.int16)
    sound = np.concatenate([quiet, np.frombuffer(frame.data, dtype=np.int16), quiet])
    stream, step = ears.stream(), frame.sample_rate // 50
    for i in range(0, len(sound) - step, step):
        stream.push_frame(rtc.AudioFrame(sound[i : i + step].tobytes(), frame.sample_rate, 1, step))
    stream.end_input()
    return " ".join([e.alternatives[0].text async for e in stream if e.type == "final_transcript"]).lower()


@pytest.mark.parametrize("words", ["Bye.", "Goodbye.", "Yes.", "Okay, bye.", "Thank you, bye."])
async def test_short_words_are_heard(engines, words):
    ears, voice = engines
    heard = await through_the_detector(ears, await voice.synthesize(words).collect())
    assert re.sub(r"[^a-z ]", "", heard) == re.sub(r"[^a-z ]", "", words.lower())


async def test_a_short_sentence_keeps_its_name(engines):
    ears, voice = engines
    assert "priya" in await through_the_detector(ears, await voice.synthesize("My name is Priya.").collect())


async def test_a_noise_is_not_a_word(engines):
    ears, _ = engines
    noise = np.random.default_rng(1).normal(0, 2000, 24_000).astype(np.int16)
    assert not (await ears.recognize(rtc.AudioFrame(noise.tobytes(), 24_000, 1, len(noise)))).alternatives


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
