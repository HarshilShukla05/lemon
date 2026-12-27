import pytest

from lemon.config import Settings
from lemon.core import Action, Do, Role, Say, StubBrain
from lemon.phone.call import greeting
from lemon.speech import language
from lemon.speech.pocket import for_the_ear


async def talk(*turns: str) -> list[Say | Do]:
    session, steps = StubBrain().open(Role.CALLER), []
    for t in turns:
        steps = [s async for s in session.hear(t)]
    return steps


async def test_a_job_call_asks_for_the_name_and_company():
    said = " ".join(s.text for s in await talk("Hi, we're hiring a backend engineer"))
    assert "name" in said and "company" in said


async def test_the_stub_says_that_it_cannot_connect():
    said = " ".join(s.text for s in await talk("It's about a job", "I'm Asha from Acme"))
    assert "can't connect you" in said


async def test_goodbye_ends_the_call_after_the_last_words():
    steps = await talk("Okay, goodbye")
    assert isinstance(steps[0], Say) and steps[-1] == Do(Action.END_CALL)


@pytest.mark.parametrize("voice", ["alba", "voices/harshil.safetensors"])
def test_the_greeting_always_says_ai(voice):
    assert "AI assistant" in greeting(voice)


def test_only_a_cloned_voice_is_called_a_copy():
    assert "copy of Harshil's voice" in greeting("voices/harshil.safetensors")
    assert "copy" not in greeting("alba")


def test_an_unknown_language_names_the_known_ones():
    with pytest.raises(ValueError, match="en"):
        language("xx")


def test_settings_refuse_zero_calls(monkeypatch):
    monkeypatch.setenv("LEMON_MAX_CALLS", "0")
    with pytest.raises(ValueError):
        Settings.from_env()


def test_the_voice_gets_a_spelling_that_sounds_right():
    assert for_the_ear("Hi, I'm Lemon, Harshil's AI assistant.") == "Hi, I'm Lemon, Harshill's AI assistant."
    assert for_the_ear("Harshill and Harshils") == "Harshill and Harshils"  # only the whole word
