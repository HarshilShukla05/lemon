"""Decides if a sound may stop Lemon in the middle of a sentence. VoxLock has already removed other people and most noise."""

import logging
import re

import numpy as np

log = logging.getLogger("lemon.ears")
# People say these while they listen. They are no wish to speak.
FILLER = {
    *("yeah", "yes", "yep", "yup", "ya", "ok", "okay", "right", "sure", "mm", "mhm", "hmm", "hm", "uh", "huh", "um", "ah", "oh"),
    *("i", "see", "cool", "nice", "great", "good", "got", "it", "wow", "alright", "fine"),
}  # fmt: skip
# The rest of somebody else's voice is far quieter than the caller. One person varies by up to 12 dB between sentences, so
# only a sound 16 dB below the caller is too quiet.
QUIET = 0.15
KNOWN_AFTER = 1.5  # seconds of the caller's speech, before loudness is compared


def loudness(sound: np.ndarray, rate: int) -> float:
    """How loud the loud parts are. Pauses don't count."""
    n = rate // 25
    frames = sound[: len(sound) // n * n].reshape(-1, n).astype(np.float32) / 32768
    return float(np.percentile(np.sqrt((frames**2).mean(1)), 95)) if len(frames) else 0.0


def voiced(sound: np.ndarray, rate: int) -> float:
    """Seconds with a pitch. Speech has one. Breath, a cough and typing have nearly none."""
    n, step, total = rate // 25, rate // 50, 0
    x = sound.astype(np.float32) / 32768
    low, high = rate // 400, rate // 75
    for i in range(0, len(x) - n - high, step):
        a = x[i : i + n + high]
        a = a - a.mean()
        head = a[:n]
        if np.sqrt((head**2).mean()) < 0.004:
            continue
        power = np.convolve(a**2, np.ones(n), "valid")[low:high]
        fit = np.correlate(a, head, "valid")[low:high] / np.sqrt(power * (head**2).sum() + 1e-9)
        total += fit.max() > 0.5  # noise stays under 0.41, and speech is mostly at 0.5 to 0.8
    return total * step / rate


class CutIn:
    def __init__(self) -> None:
        self.lemon_speaks = False
        self._known, self._level = 0.0, 0.0

    def learn(self, sound: np.ndarray, rate: int) -> None:
        """A sentence that the caller said while Lemon was silent."""
        seconds = len(sound) / rate
        self._level = (self._level * self._known + loudness(sound, rate) * seconds) / (self._known + seconds)
        self._known = min(self._known + seconds, 12)

    def allows(self, text: str, sound: np.ndarray, rate: int) -> bool:
        """While Lemon speaks: may this stop it?"""
        words = re.findall(r"[a-z']+|\d+", text.lower())
        loud = loudness(sound, rate) / self._level if self._known >= KNOWN_AFTER else 1.0
        filler, far = all(w in FILLER for w in words), loud < QUIET
        # Numbers only. What people say never goes into a log.
        log.info("over lemon", extra={"words": len(words), "filler": filler, "loud": round(loud, 2)})
        return not filler and not far
