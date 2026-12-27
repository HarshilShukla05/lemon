"""Ears and voice. Each language names its own engines, so a new language is one new entry in LANGUAGES."""

from collections.abc import Callable
from dataclasses import dataclass

from livekit.agents import stt, tts


@dataclass(frozen=True)
class Language:
    ears: Callable[[], stt.STT]
    voice: Callable[[str], tts.TTS]
    """Takes the name or the path of a voice."""


def _moonshine() -> stt.STT:
    from .moonshine import Moonshine

    return Moonshine()


def _pocket(language: str) -> Callable[[str], tts.TTS]:
    def make(voice: str) -> tts.TTS:
        from .pocket import Pocket

        return Pocket(language=language, voice=voice)

    return make


# Moonshine is free for any use only in English. Its other languages have a non-commercial licence.
LANGUAGES: dict[str, Language] = {
    "en": Language(ears=_moonshine, voice=_pocket("english")),
}


def language(code: str) -> Language:
    try:
        return LANGUAGES[code]
    except KeyError:
        raise ValueError(f"Lemon has no engines for '{code}'. It has: {', '.join(LANGUAGES)}") from None
