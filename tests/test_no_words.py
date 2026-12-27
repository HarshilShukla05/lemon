"""What Lemon does when somebody speaks and the ears get no words. This made the first real call end in silence."""

import asyncio
from types import SimpleNamespace as Event

import pytest

from lemon.phone import call as phone


@pytest.fixture
def call(monkeypatch):
    monkeypatch.setattr(phone, "NO_WORDS_AFTER", 0.02)
    monkeypatch.setattr(phone, "A_WORD", 0.02)
    c = phone.Call.__new__(phone.Call)
    c._tasks, c._ending, c._quiet, c._not_clear, c._speaks_since, c._words = set(), False, 0, 0, None, False
    c.said, c._ears = [], Event(voiced=1.0)
    c.session = Event(agent_state="listening", user_state="listening", say=c.said.append)
    return c


async def speak(call, words: str = "", seconds: float = 0.03):
    call._on_user_state(Event(old_state="listening", new_state="speaking"))
    await asyncio.sleep(seconds)
    if words:
        call._on_words(Event(transcript=words, is_final=True))
    call._on_user_state(Event(old_state="speaking", new_state="listening"))
    await asyncio.sleep(0.05)


async def test_speech_without_words_gets_an_answer(call):
    await speak(call)
    assert call.said == [phone.NOT_CLEAR]


async def test_the_second_time_it_names_the_language_and_then_it_stops_asking(call):
    for _ in range(4):
        await speak(call)
    assert call.said == [phone.NOT_CLEAR, phone.ONLY_ENGLISH]


async def test_words_reset_the_count(call):
    await speak(call)
    await speak(call, "Hello")
    await speak(call)
    assert call.said == [phone.NOT_CLEAR, phone.NOT_CLEAR]


async def test_a_click_is_not_speech(call):
    await speak(call, seconds=0)
    assert call.said == []


async def test_a_sound_while_lemon_speaks_is_left_to_livekit(call):
    call.session.agent_state = "speaking"
    await speak(call)
    assert call.said == []


async def test_breath_needs_no_answer(call):
    call._ears.voiced = 0.0
    await speak(call)
    assert call.said == []
