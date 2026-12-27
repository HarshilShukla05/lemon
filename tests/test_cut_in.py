"""What may stop Lemon in the middle of a sentence."""

import numpy as np
import pytest
import torch

from lemon.speech.cut_in import CutIn, voiced

pytestmark = pytest.mark.models
RATE = 24_000


def noise(seconds: float, low: int, high: int, seed: int = 3) -> np.ndarray:
    n = int(RATE * seconds)
    f = np.fft.rfft(np.random.default_rng(seed).standard_normal(n))
    hertz = np.fft.rfftfreq(n, 1 / RATE)
    f[(hertz < low) | (hertz > high)] = 0
    x = np.fft.irfft(f, n)
    return x / np.abs(x).max()


def pcm(x: np.ndarray, level: float = 1) -> np.ndarray:
    return (np.clip(x * level, -1, 1) * 32767).astype(np.int16)


def bump(n: int) -> np.ndarray:
    return np.sin(np.linspace(0, np.pi, n)) ** 2


def cough() -> np.ndarray:
    parts = [
        noise(s, 150, 3500, i) * np.exp(-np.linspace(0, 5, int(RATE * s))) for i, s in enumerate((0.18, 0.12, 0.22))
    ]
    return np.concatenate([np.concatenate([p, np.zeros(int(RATE * 0.09))]) for p in parts])


@pytest.fixture(scope="module")
def say():
    from lemon.speech.pocket import Pocket

    voices = {name: Pocket(voice=name) for name in ("marius", "alba")}

    def speak(who: str, text: str) -> np.ndarray:
        v = voices[who]
        torch.manual_seed(7)  # the voice is a little different each time, and a test must not be
        return np.concatenate([p.numpy() for p in v._model.generate_audio_stream(v._voice, text)])

    return speak


@pytest.fixture
def door(say):
    d = CutIn()
    d.learn(pcm(say("marius", "Hi, I'm calling about a job. We need a backend engineer for our team."), 0.6), RATE)
    return d


def test_breath_and_noise_have_no_voice(say):
    breath = noise(1.4, 300, 5000)
    for sound in (breath * bump(len(breath)), cough(), noise(2, 1500, 9000)):
        assert voiced(pcm(sound, 0.5), RATE) < 0.05
    assert voiced(pcm(say("marius", "Mumble mumble something.")), RATE) > 0.1


@pytest.mark.parametrize("text", ["Sorry, one question about his work.", "No, wait a second, please.", "Stop."])
def test_the_caller_can_interrupt(door, say, text):
    for level in (0.9, 0.6, 0.3):
        assert door.allows(text, pcm(say("marius", text), level), RATE)


@pytest.mark.parametrize("text", ["Yeah.", "Okay, right.", "Uh huh, I see.", "Mm, nice.", ""])
def test_a_listener_is_no_interruption(door, say, text):
    assert not door.allows(text, pcm(say("marius", text or "Mm.")), RATE)


def test_what_is_left_of_another_person_is_too_quiet(door, say):
    assert not door.allows("tell them that", pcm(say("alba", "Tell him that I will be late."), 0.02), RATE)
