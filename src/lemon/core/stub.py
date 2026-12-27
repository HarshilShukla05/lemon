"""A stand-in for the brain, so that we can build and test the voice first. It has no AI and makes no promises."""

from collections.abc import AsyncIterator

from .session import Action, Do, Role, Say

GOODBYE = ("bye", "goodbye", "hang up", "that's all", "that is all")
JOB = ("job", "hiring", "hire", "role", "position", "recruit", "interview", "opening")


class StubSession:
    def __init__(self) -> None:
        self._turn = 0

    def free_times(self, times: list[int], zone: str | None) -> None:
        pass

    def booked(self, ok: bool) -> str:
        return "You're booked!" if ok else "That didn't work. Please try it on the site."

    async def hear(self, text: str) -> AsyncIterator[Say | Do]:
        words = text.lower()
        self._turn += 1
        if any(w in words for w in GOODBYE):
            yield Say("Lovely talking to you. Goodbye!")
            yield Do(Action.END_CALL)
        elif self._turn == 1:
            if any(w in words for w in JOB):
                yield Say("Oh, nice! What's your name, and which company?")
            else:
                yield Say("Happy to help! What's your name?")
        elif self._turn == 2:
            yield Say("Great to meet you! I can't connect you to Harshil just yet.")
            yield Say("Pick a time on the site, and you two can talk!")
        elif "how are you" in words:
            yield Say("I'm doing great, thanks for asking! How about you?")
        else:
            yield Say(f"Got it! You said: {text}")


class StubBrain:
    def open(self, role: Role) -> StubSession:
        return StubSession()
