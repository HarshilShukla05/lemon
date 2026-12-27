"""A stand-in for the brain, so that we can build and test the voice first. It has no AI and makes no promises."""

from collections.abc import AsyncIterator

from .session import Action, Do, Role, Say

GOODBYE = ("bye", "goodbye", "hang up", "that's all", "that is all")
JOB = ("job", "hiring", "hire", "role", "position", "recruit", "interview", "opening")


class StubSession:
    def __init__(self) -> None:
        self._turn = 0

    async def hear(self, text: str) -> AsyncIterator[Say | Do]:
        words = text.lower()
        self._turn += 1
        if any(w in words for w in GOODBYE):
            yield Say("Thanks for calling. Goodbye!")
            yield Do(Action.END_CALL)
        elif self._turn == 1:
            if any(w in words for w in JOB):
                yield Say("Great. Your name, and which company?")
            else:
                yield Say("Sure. Your name?")
        elif self._turn == 2:
            yield Say("Thanks. I can't connect you to Harshil yet.")
            yield Say("Please pick a time with him on the site.")
        else:
            yield Say(f"I heard: {text}")


class StubBrain:
    def open(self, role: Role) -> StubSession:
        return StubSession()
