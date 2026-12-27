"""Makes speech faster and keeps the pitch, piece by piece, while the voice still speaks (the WSOLA method)."""

import numpy as np

SILENT = 0.01


class Pace:
    """It lays short windows of sound closer together. Each one shifts a little, to where it fits the last one best."""

    def __init__(self, rate: int, speed: float) -> None:
        self._speed = speed
        self._step = rate * 15 // 1000
        self._size = 2 * self._step
        self._reach = rate * 10 // 1000
        self._window = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(self._size) / self._size)
        self._heard = np.zeros(0, np.float32)  # sound that is not used up yet
        self._gone = 0  # how many samples before it were dropped
        self._last = 0  # where the last window began
        self._count = 0
        self._tail = np.zeros(self._step, np.float32)
        self._began = False

    def push(self, sound: np.ndarray) -> np.ndarray:
        if not self._began:  # dead air before the first word only makes the caller wait
            loud = np.nonzero(np.abs(sound) > SILENT)[0]
            if not len(loud):
                return np.zeros(0, np.float32)
            sound, self._began = sound[max(0, loud[0] - self._step) :], True
        if self._speed == 1:
            return sound
        self._heard = np.concatenate([self._heard, sound])
        out = []
        while (window := self._next()) is not None:
            out.append(self._tail + window[: self._step])
            self._tail = window[self._step :]
        return np.concatenate(out).astype(np.float32) if out else np.zeros(0, np.float32)

    def finish(self) -> np.ndarray:
        if self._speed == 1 or not self._began:
            return np.zeros(0, np.float32)
        rest = self.push(np.zeros(self._size + 2 * self._reach, np.float32))
        return np.concatenate([rest, self._tail])

    def _next(self) -> np.ndarray | None:
        goal = int(self._count * self._step * self._speed) - self._gone
        if goal + self._reach + self._size > len(self._heard):
            return None
        best = goal
        if self._count:
            follow = self._last + self._step - self._gone  # the sound that would come next without a change
            wanted = self._heard[follow : follow + self._size]
            low = max(0, goal - self._reach)
            area = self._heard[low : goal + self._reach + self._size]
            fit = np.correlate(area, wanted, "valid")
            power = np.convolve(area**2, np.ones(self._size), "valid")
            best = low + int(np.argmax(fit / np.sqrt(power + 1e-6)))
        window = self._heard[best : best + self._size] * self._window
        self._last, self._count = best + self._gone, self._count + 1
        drop = min(best, goal) - self._reach
        if drop > 0:
            self._heard, self._gone = self._heard[drop:], self._gone + drop
        return window
