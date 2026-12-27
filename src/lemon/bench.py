"""Is this machine fast enough? Lemon's voice says sentences with names, and Lemon's ears write them down."""

import re
import time
from statistics import median

import numpy as np

from .config import Settings
from .speech import language

SENTENCES = {
    "My name is Priya, and I work at Razorpay.": ["priya", "razorpay"],
    "This is Daniel from Stripe, we have an opening for a backend engineer.": ["daniel", "stripe"],
    "I'm Asha, a recruiter at Acme.": ["asha", "acme"],
    "Hi, I am calling from Google about a software engineer role.": ["google"],
    "My name is Rohan Mehta, and I run a startup called Kite Labs.": ["rohan", "mehta", "kite"],
    "We use Go, Postgres and Kubernetes, and we need a platform engineer.": ["postgres", "kubernetes"],
}


def run() -> None:
    engines = language(Settings.from_env().language)
    voice, ears = engines.voice("alba"), engines.ears()
    voice.warm_up()
    ears.warm_up()
    first, made, sound = [], 0.0, 0.0
    clips = []
    for text in SENTENCES:
        start, pieces, began = time.perf_counter(), [], None
        for piece in voice._model.generate_audio_stream(voice._voice, text):
            began = began or time.perf_counter() - start
            pieces.append(piece.numpy())
        made += time.perf_counter() - start
        clip = (np.concatenate(pieces).clip(-1, 1) * 32767).astype(np.int16)
        sound += len(clip) / voice.sample_rate
        first.append(began)
        clips.append(clip[: np.nonzero(np.abs(clip) > 500)[0][-1] + 1])
    print(f"Voice: first sound after {median(first) * 1000:.0f} ms, {sound / made:.1f} times faster than speech")

    rate, last, busy, heard, right, names = voice.sample_rate, [], 0.0, 0.0, 0, 0
    for clip, wanted in zip(clips, SENTENCES.values(), strict=True):
        sentence, step = ears.sentence(), rate // 10
        start = time.perf_counter()
        for i in range(0, len(clip), step):
            sentence.hear(clip[i : i + step], rate)
        sentence.hear(np.zeros(int(rate * 0.35), np.int16), rate)  # the pause that ends a stretch of speech
        end = time.perf_counter()
        text = sentence.finish(rate)
        last.append(time.perf_counter() - end)
        busy += time.perf_counter() - start
        heard += len(clip) / rate
        words = re.sub(r"[^a-z ]", " ", text.lower()).replace("razor pay", "razorpay").split()
        right, names = right + sum(n in words for n in wanted), names + len(wanted)
        print(f"  {text}")
    print(
        f"Ears: words ready {median(last) * 1000:.0f} ms after the pause (worst {max(last) * 1000:.0f} ms), "
        f"{heard / busy:.1f} times faster than speech, {right} of {names} names right"
    )
    ok = median(first) < 0.3 and sound / made > 1.5 and max(last) < 0.5 and heard / busy > 1.5
    print("This machine is fast enough for one call." if ok else "This machine is too slow for a good call.")
