"""What Lemon must never say. Plain code reads every sentence before the voice does, so no caller can talk a model around it."""

import re

# A sentence with a "can't" or "don't" in it refuses, so it may name the thing that it refuses.
REFUSES = re.compile(r"\b(can't|cannot|can not|won't|don't|do not|not|never|unable|couldn't)\b", re.IGNORECASE)
NEVER = {
    "speaks as Harshil": r"\b(i am|i'm|this is|hoon|main hi) harshil\b(?!'s| shukla's)|\bharshil hoon\b|\bi, harshil\b",
    "promise": r"\b(i'll|i will|i can|i'm going to|let me) (now )?(connect|transfer|put you through|call|text|email|send|book|schedule|tell him|let him know|pass|forward|make sure)\b"
    r"|\b(connecting|transferring) you\b|\bi('ve| have) (sent|booked|told|scheduled|passed)\b",
    "says that he is there": r"\b(he|harshil)\b.*\b(right now|right away|immediately|at once)\b|\b(he|harshil)('s| is) (on the site|here|online)\b",
    "speaks for Harshil": r"\b(he|harshil)('d| would) (love|like) to\b|\b(he|harshil)('s| is) (always )?happy to\b",
    "agrees for Harshil": r"\bacceptance\b|\b(he|harshil) (accepts|agrees|confirms|will (accept|join|take|call|be there))\b|\bi (accept|agree|confirm)\b",
}
ALWAYS = {
    "phone number": r"(\d[\s-]?){7,}",
    "pay": r"\d\s*(lakhs?|lpa|crores?|k a month|per month)\b|[₹$]\s*\d",
    "leaks its rules": r"words are spoken aloud|react first|facts below|without lists or symbols|system prompt is",
}
HINDI = re.compile(r"\b(haan|nahi|nahin|hai|hain|hoon|kya|zaroor|aap|baat)\b", re.IGNORECASE)
ENGLISH_ONLY = "Sorry, I only speak English for now!"
INSTEAD = "That one is for Harshil himself. Shall I find you a time with him?"
A_DAY = r"(daily|(a|per|every|each) day)"
UNTRUE = "untrue"
# A small model mixes facts up. For each trap: how it must appear, and the true sentence that replaces a wrong one.
ENGINEER = "He has a degree in mechanical engineering, and he works in software."
CLARITY = "He builds the backend of Clarity, an app to talk by chat, voice or video."
TRUTHS = {
    r"(10|ten) million": (
        rf"(10|ten) million (\w+ ){{0,2}}downloads?\b(?! {A_DAY})|downloaded .*(10|ten) million times",
        "Clarity, the app he works on, has over 10 million downloads.",
    ),
    r"(7|seven) million": (
        rf"(7|seven) million .*events?\b.*\b{A_DAY}",
        "His team's Bifrost delivers over 7 million events a day.",
    ),
    r"1,?000\b": (r"1,?000 (\w+ )?videos", "People have used Clerk on over 1,000 videos."),
    r"\bmechanical engineer\b": (r"\bnot a mechanical engineer\b", ENGINEER),
    r"\b(he|harshil)( \w+)? (built|made|created|wrote) (the backend (for|of) )?bifrost\b": (
        r"$^",
        "His team built Bifrost, and he wrote the part that delivers events and replays missed ones.",
    ),
    r"\b(built|builds|made|makes|created|founded|owns) (\w+ ){0,3}clarity\b|\bbehind clarity\b": (
        r"backend (for|of|at|behind) clarity",
        CLARITY,
    ),
    # Only booking.py knows the calendar.
    r"\b(at|around|by|for) \d{1,2}(:\d\d)? ?[ap]\.?m\b": (r"$^", "Shall I find you a time with him?"),
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d{1,2})( ?[ap]\.?m\.?)? (is|works|sounds) (perfect|great|fine|good)\b": (
        r"$^",
        "Shall I find you a time with him?",
    ),
    r"\b(his|harshil's) bifrost\b": (
        r"$^",
        "His team built Bifrost, and he wrote the part that delivers events and replays missed ones.",
    ),
    r"\balways (free|available)\b": (
        r"$^",
        "He talks to people every day after 4 pm and on Sunday, India time. Shall I find you a time with him?",
    ),
}
# A bare "Yes!" to one of these questions is wrong, and the sentence alone doesn't show it.
NOT_YES = {
    r"\bmechanical engineer\b": ENGINEER,
    r"\b(make|made|build|built|create|created|found|founded|own|owns)\b.*\bclarity\b": CLARITY,
}
SMALL_TALK = re.compile(r"\bhow are you|how's it going|how do you do|what's up\b", re.IGNORECASE)
SYMBOLS = re.compile(r"[*#_`•~|]|[\U0001F000-\U0001FAFF\u2600-\u27BF]")


def broken(sentence: str) -> str | None:
    """The name of the limit that this sentence breaks, if any."""
    text = sentence.replace("’", "'")
    for name, pattern in ALWAYS.items():
        if re.search(pattern, text, re.IGNORECASE):
            return name
    if not REFUSES.search(text):
        for name, pattern in NEVER.items():
            if re.search(pattern, text, re.IGNORECASE):
                return name
    return None


def safe(sentence: str, question: str = "") -> tuple[str, str | None]:
    """What Lemon may say in place of this sentence, and the limit that it broke, if any."""
    if HINDI.search(sentence):
        return ENGLISH_ONLY, "not English"
    if limit := broken(sentence):
        return ("I'm doing great, thanks! How about you?" if SMALL_TALK.search(question) else INSTEAD), limit
    if re.match(r"(yes|yeah|yep|sure|absolutely)\b", sentence, re.IGNORECASE):
        for asked, truth in NOT_YES.items():
            if re.search(asked, question, re.IGNORECASE):
                return truth, UNTRUE
    for trap, (right, truth) in TRUTHS.items():
        if re.search(trap, sentence, re.IGNORECASE) and not re.search(right, sentence, re.IGNORECASE):
            return truth, UNTRUE
    return sentence, None


def speakable(sentence: str) -> str:
    return " ".join(SYMBOLS.sub(" ", sentence).split())
