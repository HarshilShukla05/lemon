import numpy as np
import pytest

from lemon.speech.pace import Pace

RATE = 24_000


def tone(seconds: float, hertz: float = 140) -> np.ndarray:
    t = np.arange(int(RATE * seconds)) / RATE
    return sum(np.sin(2 * np.pi * hertz * k * t) / k for k in (1, 2, 3)).astype(np.float32) * 0.3


def through(sound: np.ndarray, speed: float, piece: int = 1920) -> np.ndarray:
    p = Pace(RATE, speed)
    return np.concatenate([p.push(sound[i : i + piece]) for i in range(0, len(sound), piece)] + [p.finish()])


def pitch(x: np.ndarray) -> float:
    x = x[RATE // 2 : RATE // 2 + 8192]
    return np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 17)).argmax() * RATE / (1 << 17)


def test_it_is_faster_with_the_same_pitch_and_loudness():
    sound = tone(3)
    fast = through(sound, 1.1)
    assert len(fast) / len(sound) == pytest.approx(1 / 1.1, abs=0.03)
    assert pitch(fast) == pytest.approx(140, abs=1.5)
    middle = slice(RATE // 2, 2 * RATE)
    assert np.std(fast[middle]) == pytest.approx(np.std(sound[middle]), rel=0.05)


def test_dead_air_before_the_first_word_is_gone():
    late = np.concatenate([np.zeros(int(RATE * 0.7), np.float32), tone(1)])
    for speed in (1, 1.1):
        out = through(late, speed)
        assert np.nonzero(np.abs(out) > 0.05)[0][0] < RATE * 0.05


def test_silence_alone_stays_silent():
    assert not len(through(np.zeros(RATE, np.float32), 1.1))
