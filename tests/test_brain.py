from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest

from lemon.core import Action, Do, Role, Say
from lemon.core.brain import BROKEN, LOST, MOST, NAME, LemonBrain
from lemon.core.limits import CLARITY, ENGINEER, ENGLISH_ONLY, INSTEAD, UNTRUE, broken, safe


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
        "He would love to chat about it.",
        "He is always happy to discuss offers!",
        "Since he is on the site, just pick a time.",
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
        ("Five is perfect!", "Shall I find you a time with him?"),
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


@pytest.mark.parametrize(
    ("question", "said", "spoken"),
    [
        ("Is he a mechanical engineer?", "Yes, he is!", ENGINEER),
        ("Did he make the Clarity app?", "Yes, he did!", CLARITY),
        ("Who is he?", "He is the engineer behind Clarity.", CLARITY),
        ("Who is he?", "He builds amazing apps like Clarity.", CLARITY),
        ("Did you build Clarity?", "No, he builds the backend of Clarity.", "No, he builds the backend of Clarity."),
        ("Do you like Clarity?", "Yes, it is a great app!", "Yes, it is a great app!"),
    ],
)
def test_the_question_counts_too(question, said, spoken):
    assert safe(said, question)[0] == spoken


async def test_a_blocked_sentence_in_small_talk_gets_small_talk():
    said = await answer("Hello! I'm just chatting with Harshil right now.", heard="Hey, how are you?")
    assert said == [Say("Hello!"), Say("I'm doing great, thanks! How about you?")]


async def test_the_caller_is_never_harshil():
    assert await answer("I can't say that, Harshil!") == [Say("I can't say that!")]


def in_a_day() -> int:
    return (
        int(
            (datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(days=1))
            .replace(hour=17, minute=0, second=0, microsecond=0)
            .timestamp()
        )
        * 1000
    )


async def test_it_books_without_the_model():
    model = Script("I am the model.")
    session = LemonBrain(model).open(Role.CALLER)
    session.free_times([in_a_day()], "Asia/Kolkata")
    assert [s async for s in session.hear("Hi, I'm Priya from Acme.")] == [Say("I am the model.")]
    said = [s async for s in session.hear("Can I talk to Harshil?")]
    assert said == [Say("Sure!"), Say("He's free tomorrow at 5 pm."), Say("Does that work?")]
    said = [s async for s in session.hear("Yes, perfect.")]
    assert said[0] == Say("Great, tomorrow at 5 pm!")
    assert said[-1] == Do(Action.BOOK, in_a_day(), "Priya")
    assert "Done!" in session.booked(True)


async def test_the_model_never_names_a_time():
    assert await answer("He is free tomorrow at 5 pm.") == [Say("Shall I find you a time with him?")]


async def test_a_caller_who_speaks_in_pieces_is_one_turn():
    model = Script("Nice!")
    session = LemonBrain(model).open(Role.CALLER)
    steps = session._kept_inside([])
    session._talk.append({"role": "user", "content": "My name is Asha"})  # Lemon was cut off before its first word
    await steps.aclose()
    assert [s async for s in session.hear("and I work at Acme.")] == [Say("Nice!")]
    assert session._talk[1] == {"role": "user", "content": "My name is Asha and I work at Acme."}


@pytest.mark.parametrize(
    ("said", "name"),
    [
        ("My name is Asha Rao, from Acme.", "Asha Rao"),
        ("Hi, I'm Priya.", "Priya"),
        ("Hi, my name is Priya Can I talk to Harshil", "Priya"),
        ("I'm Asha From Acme", "Asha"),
        ("I'm calling about a job.", None),
        ("I'm Looking for Harshil.", None),
        ("This is The Recruiter.", None),
    ],
)
def test_the_name_of_the_caller(said, name):
    found = NAME.search(said)
    assert (found[1] if found else None) == name
