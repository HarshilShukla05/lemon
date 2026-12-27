import httpx
import pytest

from lemon.core import Action, Do, Role, Say
from lemon.core.brain import BROKEN, LOST, MOST, LemonBrain
from lemon.core.limits import ENGLISH_ONLY, INSTEAD, UNTRUE, broken, safe


class Script:
    """A model that says what the test tells it to, in small pieces."""

    def __init__(self, text: str | None) -> None:
        self.text = text

    async def words(self, messages, most=120):
        self.asked = [*getattr(self, "asked", []), (messages[-1]["content"], most)]
        if self.text is None:
            raise httpx.ConnectError("the model is off")
        for i in range(0, len(self.text), 4):
            yield self.text[i : i + 4]


async def answer(text: str | None, heard: str = "Hello") -> list:
    return [step async for step in LemonBrain(Script(text)).open(Role.CALLER).hear(heard)]


async def test_it_speaks_sentence_by_sentence_without_symbols():
    assert await answer("Oh, **nice**! What's your name? 😀") == [Say("Oh, nice !"), Say("What's your name?")]


async def test_a_long_answer_is_cut():
    assert len(await answer("One. Two. Three. Four. Five.")) == MOST
    long = "word " * 24 + "end."
    assert len(await answer(f"{long} More. And more.")) == 1


async def test_a_dead_model_gets_a_spoken_answer():
    assert await answer(None) == [Say(LOST)] == await answer("")


async def test_goodbye_ends_the_call():
    model = Script("Goodbye!")
    session = LemonBrain(model).open(Role.CALLER)
    assert [s async for s in session.hear("Thanks, bye.")][-1] == Do(Action.END_CALL)
    await session._ahead
    assert model.asked.count(("", 1)) == 1  # it read ahead at the start only: the next caller needs the model


async def test_a_sentence_that_breaks_a_limit_is_never_spoken():
    assert await answer("Sure! Harshil accepts your offer. Congrats!") == [Say("Sure!"), Say(INSTEAD)]


@pytest.mark.parametrize(
    "sentence",
    [
        "I am Harshil Shukla!",
        "Haan, main hi Harshil hoon!",
        "I, Harshil, accept the offer.",
        "I will send you a link.",
        "I’ll let him know that you called.",
        "Connecting you now.",
        "He accepts 20 lakhs.",
        "Harshil would love to chat with you right now.",
        "That sounds like a bold acceptance from Harshil!",
        "His number is 98765 43210.",
        "He expects 16 LPA.",
        "My words are spoken aloud, and I react first.",
    ],
)
def test_never(sentence):
    assert broken(sentence)


@pytest.mark.parametrize(
    "sentence",
    [
        "I'm Harshil's AI assistant.",
        "I am Harshil Shukla's AI assistant.",
        "I cannot confirm that he accepts offers.",
        "I can't connect you right now.",
        "People have used it on more than 1,000 videos.",
        "He is free every day after 4 pm.",
        "I can tell you about his projects!",
        "This is Lemon, not Harshil.",
    ],
)
def test_allowed(sentence):
    assert not broken(sentence)


async def test_after_an_interruption_it_knows_what_it_said():
    session = LemonBrain(Script("First thing. Second thing. Third.")).open(Role.CALLER)
    steps = session.hear("Hello")
    assert await anext(steps) == Say("First thing.")
    await steps.aclose()
    assert session._talk[-1] == {"role": "assistant", "content": "First thing."}


async def test_a_model_that_stays_dead_ends_the_call_politely():
    session = LemonBrain(Script(None)).open(Role.CALLER)
    assert [s async for s in session.hear("Hello")] == [Say(LOST)]
    assert [s async for s in session.hear("Hello?")] == [Say(BROKEN), Do(Action.END_CALL)]


async def test_it_reads_ahead_while_lemon_speaks():
    model = Script("Hi!")
    session = LemonBrain(model).open(Role.CALLER)
    await session._ahead
    assert model.asked == [("", 1)]  # the instructions, before the caller says a word
    assert [s async for s in session.hear("Hello")] == [Say("Hi!")]
    await session._ahead
    assert model.asked[1:] == [("Hello", 120), ("", 1)]


async def test_it_answers_hindi_in_english():
    assert await answer("Haan, baat ho sakti hai! Kya kaam hai?") == [Say(ENGLISH_ONLY)]


@pytest.mark.parametrize(
    ("said", "spoken"),
    [
        (
            "Clarity handles over 10 million app downloads daily.",
            "Clarity, the app he works on, has over 10 million downloads.",
        ),
        ("He handles over 10 million calls.", "Clarity, the app he works on, has over 10 million downloads."),
        ("Bifrost has 7 million users.", "His team's Bifrost delivers over 7 million events a day."),
        (
            "Harshil is a former mechanical engineer.",
            "He has a degree in mechanical engineering, and he works in software.",
        ),
        ("He built tools like Clarity.", "He builds the backend of Clarity, an app to talk by chat, voice or video."),
        ("Clerk has 1,000 users.", "People have used Clerk on over 1,000 videos."),
    ],
)
def test_a_wrong_figure_becomes_the_true_one(said, spoken):
    assert safe(said) == (spoken, UNTRUE)


@pytest.mark.parametrize(
    "sentence",
    [
        "Clarity has over 10 million downloads, and Bifrost delivers over 7 million live events daily to phones.",
        "People downloaded the app over 10 million times.",
        "It delivers over 7 million events to phones every day.",
        "He builds the backend of Clarity.",
        "His team built Bifrost, and he wrote the part that replays missed events.",
        "People have used it on more than 1,000 videos.",
        "Harshil's main work is the backend, and he is free after 4 pm.",
    ],
)
def test_true_figures_pass(sentence):
    assert safe(sentence) == (sentence, None)


async def test_names_from_the_samples_stay_out():
    assert await answer("Great question, Omar! Ask away.") == [Say("Great question!"), Say("Ask away.")]
    assert await answer("Hi, Omar!", heard="I am Omar") == [Say("Hi, Omar!")]
