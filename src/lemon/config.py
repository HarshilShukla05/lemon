"""Every setting, in one place. They come from the environment, so no secret is in the code."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    language: str = "en"
    voice: str = "alba"
    """A voice that ships with the model, or a path to a saved voice (`lemon clone`)."""
    brain_url: str = ""
    """The language model's address, in the OpenAI format. Without one, Lemon uses fixed sentences."""
    brain_model: str = "local"
    brain_key: str = field(default="none", repr=False)
    site: str = ""
    """The site with /api/times and /call/, such as https://example.com. Without it, Lemon can't offer a time."""
    max_calls: int = 1
    max_call_seconds: float = 300
    silence_seconds: float = 12
    """After this much silence Lemon asks if the caller is there. After the second time, it ends the call."""

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ
        s = cls(
            language=e.get("LEMON_LANGUAGE", cls.language),
            voice=e.get("LEMON_VOICE", cls.voice),
            brain_url=e.get("LEMON_BRAIN_URL", cls.brain_url),
            brain_model=e.get("LEMON_BRAIN_MODEL", cls.brain_model),
            brain_key=e.get("LEMON_BRAIN_KEY", "none"),
            site=e.get("LEMON_SITE", cls.site).rstrip("/"),
            max_calls=int(e.get("LEMON_MAX_CALLS", cls.max_calls)),
            max_call_seconds=float(e.get("LEMON_MAX_CALL_SECONDS", cls.max_call_seconds)),
            silence_seconds=float(e.get("LEMON_SILENCE_SECONDS", cls.silence_seconds)),
        )
        if s.max_calls < 1 or s.max_call_seconds <= 0 or s.silence_seconds <= 0:
            raise ValueError("LEMON_MAX_CALLS, LEMON_MAX_CALL_SECONDS and LEMON_SILENCE_SECONDS must be above zero")
        return s
