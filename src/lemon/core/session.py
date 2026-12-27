"""The border between Lemon and any way to reach it: text goes in, words and allowed actions come out."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class Role(StrEnum):
    """Who is talking. It comes from how they signed in, never from what they say."""

    CALLER = "caller"
    OWNER = "owner"


class Action(StrEnum):
    END_CALL = "end_call"
    BOOK = "book"
    """The caller chose a time. The channel asks for the email and books it."""


@dataclass(frozen=True)
class Say:
    text: str


@dataclass(frozen=True)
class Do:
    action: Action
    at: int | None = None
    """For BOOK: the time, in milliseconds."""
    name: str = ""
    """For BOOK: the name of the caller, if they said it."""


class Session(Protocol):
    def hear(self, text: str) -> AsyncIterator[Say | Do]:
        """Takes one finished turn of the other person. A turn is heard once, so a channel must not guess early."""
        ...

    def free_times(self, times: list[int], zone: str | None) -> None:
        """When Harshil is free, in milliseconds, and the time zone of the other person."""
        ...

    def booked(self, ok: bool) -> str:
        """The channel tried to book the time. Returns what Lemon says about it."""
        ...


class Brain(Protocol):
    def open(self, role: Role) -> Session: ...
