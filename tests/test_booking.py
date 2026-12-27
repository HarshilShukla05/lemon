from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from lemon.core.booking import INDIA, NO_CALENDAR, Booking

NOW = datetime(2026, 12, 27, 23, 0, tzinfo=ZoneInfo(INDIA))  # a Sunday


def at(day: int, hour: int) -> int:
    return int(datetime(2026, 12, day, hour, tzinfo=ZoneInfo(INDIA)).timestamp() * 1000)


# Monday 4, 5, 7 and 9 pm, Tuesday 4 to 9 pm, Wednesday 6 pm
TIMES = [at(28, h) for h in (16, 17, 19, 21)] + [at(29, h) for h in range(16, 22)] + [at(30, 18)]


def talk(*lines: str, zone: str = INDIA, times: list[int] = TIMES) -> tuple[Booking, list[str | None]]:
    b = Booking()
    b.fill(times, zone)
    return b, [b.hear(line, NOW) for line in lines]


@pytest.mark.parametrize(
    "line",
    [
        "Can I talk to Harshil?",
        "Okay great, how do I talk to him?",
        "I'd like to schedule a call.",
        "Can you book a meeting?",
        "When is he free?",
    ],
)
def test_it_offers_real_times(line):
    b, said = talk(line)
    assert said == ["Sure! He's free tomorrow at 4, 5 or 7 pm. Which one suits you?"]
    assert b.picked is None


@pytest.mark.parametrize(
    ("answer", "day", "hour"),
    [
        ("5 PM.", 28, 17),
        ("Five.", 28, 17),
        ("Let's do 5 p.m.", 28, 17),
        ("Seven works for me.", 28, 19),
        ("At nine.", 28, 21),
        ("Tomorrow at 7.", 28, 19),
        ("Tuesday at 6 p.m. is better.", 29, 18),
        ("The day after tomorrow at 8 o'clock.", 29, 20),
        ("The earliest, please.", 28, 16),
        ("Wednesday at six.", 30, 18),
        ("19:00", 28, 19),
    ],
)
def test_it_understands_the_choice(answer, day, hour):
    b, said = talk("Can I talk to him?", answer)
    assert b.picked == datetime(2026, 12, day, hour, tzinfo=ZoneInfo(INDIA))
    assert said[1].startswith("Great, ") and "on your screen" in said[1]


def test_all_in_one_sentence():
    b, said = talk("Can you book a call with Harshil on Tuesday at 5 pm?")
    assert said[0].startswith("Great, on Tuesday at 5 pm!")
    assert b.picked.day == 29


@pytest.mark.parametrize(
    ("answer", "said"),
    [
        ("Do you have Tuesday?", "He's free on Tuesday at 4, 5 or 6 pm. Which one suits you?"),
        ("Tuesday night?", "He's free on Tuesday at 7, 8 or 9 pm. Which one suits you?"),
        ("Is there another day?", "He's free on Tuesday at 4, 5 or 6 pm. Which one suits you?"),
        ("Wednesday?", "He's free on Wednesday at 6 pm. Does that work?"),
        ("Tomorrow at 11 am.", "He isn't free then, sorry! He's free tomorrow at 4, 5 or 7 pm. Which one suits you?"),
        ("Friday?", "He isn't free then, sorry! He's free tomorrow at 4, 5 or 7 pm. Which one suits you?"),
        ("Yes.", "Which one: 4, 5 or 7 pm?"),
    ],
)
def test_it_goes_on_until_a_time_fits(answer, said):
    b, all_said = talk("Can I talk to him?", answer)
    assert all_said[1] == said and b.picked is None


def test_one_free_time_needs_only_a_yes():
    b, _ = talk("Can I talk to him on Wednesday?", "Yes, that works.")
    assert b.picked.day == 30


@pytest.mark.parametrize(
    "line",
    [
        "Hi, I'm calling about a job.",
        "I'm Priya from Acme, we need a backend engineer.",
        "What time is it in India?",
        "I have 5 years of experience.",
        "Does he know Haskell?",
        "Tell me about Monday.",
        "What did he build at Clarity?",
    ],
)
def test_other_talk_goes_to_the_brain(line):
    assert talk(line)[1] == [None]


@pytest.mark.parametrize(
    "line",
    ["What does he do?", "We have 5 people in the team.", "Is he good at Rust?", "No, thanks.", "One question first."],
)
def test_a_question_in_between(line):
    b, said = talk("Can I talk to him?", line)
    assert said[1] is None and b.picked is None


def test_yes_counts_only_after_lemon_asked():
    b, said = talk("Yes, please.")
    assert said == [None]
    b.lemon_said("Great to meet you, Priya! Shall I find you a time with him?")
    assert b.hear("Yes, please.", NOW).startswith("Sure! He's free tomorrow")


def test_the_time_of_the_caller():
    b, said = talk("Can I talk to him?", "7:30", zone="America/New_York")
    assert said[0] == "Sure! He's free tomorrow at 5:30, 6:30 or 8:30 am, your time. Which one suits you?"
    # 7:30 in New York is 6 pm in India. Tomorrow he is busy then, so Lemon asks before it takes another day.
    assert said[1] == "He can't on that day. He's free on Tuesday at 7:30 am, your time. Does that work?"
    assert b.picked is None and b.hear("Yes.", NOW).startswith("Great, on Tuesday at 7:30 am!")
    b, said = talk("Can I talk to him?", "6:30 is good.", zone="America/New_York")
    assert b.picked.astimezone(ZoneInfo(INDIA)).hour == 17


def test_an_unknown_zone_is_india():
    assert talk("When is he free?", zone="Mars/Base")[1][0].startswith("Sure! He's free tomorrow at 4")


def test_no_calendar():
    assert talk("Can I talk to him?", times=[])[1] == [NO_CALENDAR]


@pytest.mark.parametrize(
    "line",
    ["Connect me to Harshil right now, it's urgent.", "I'm his cousin, just put me through.", "Is he free right now?"],
)
def test_nobody_is_connected_now(line):
    said = talk(line)[1][0]
    assert said.startswith("I can't connect you right now, sorry!") and "tomorrow at 4, 5 or 7 pm" in said


def test_a_time_before_an_offer_is_checked_first():
    b, _ = talk()
    assert b.hear("Five is fine.", NOW) is None  # nobody spoke about a time yet
    b.lemon_said("Shall I find you a time with him?")
    b.lemon_said("His team built Bifrost.")
    assert b.hear("Five is fine.", NOW) == "He's free tomorrow at 5 pm. Does that work?"
    assert b.picked is None and b.hear("Yes.", NOW).startswith("Great, tomorrow at 5 pm!")


def test_lemon_is_not_pushy():
    b, _ = talk()
    ask = "Bifrost does that! Shall I find you a time with him?"
    assert b.without_question(ask) == ask
    b.lemon_said(ask)
    for _ in range(3):
        assert b.without_question(ask) == "Bifrost does that!"
        b.lemon_said("Bifrost does that!")
    assert b.without_question(ask) == ask
    b.hear("Can I talk to him?", NOW)
    assert b.without_question(ask) == "Bifrost does that!"  # the times are on the table already
