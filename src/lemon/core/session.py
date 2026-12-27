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


@dataclass(frozen=True)
class Say:
    text: str


@dataclass(frozen=True)
class Do:
    action: Action


class Session(Protocol):
    def hear(self, text: str) -> AsyncIterator[Say | Do]:
        """Takes one finished turn of the other person. A turn is heard once, so a channel must not guess early."""
        ...


class Brain(Protocol):
    def open(self, role: Role) -> Session: ...
