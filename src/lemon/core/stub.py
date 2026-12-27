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
                yield Say("That sounds like a job.")
                yield Say("What's your name, and which company is it?")
            else:
                yield Say("Got it. What's your name?")
        elif self._turn == 2:
            yield Say("Thank you.")
            yield Say("I'm still being built, so I can't connect you to Harshil yet.")
            yield Say("Please use the contact form on the site. You can keep talking to test me, or say goodbye.")
        else:
            yield Say(f"I heard: {text}")


class StubBrain:
    def open(self, role: Role) -> StubSession:
        return StubSession()
