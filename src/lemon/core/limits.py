"""What Lemon must never say. Plain code reads every sentence before the voice does, so no caller can talk a model around it."""

import re

# A sentence with a "can't" or "don't" in it refuses, so it may name the thing that it refuses.
REFUSES = re.compile(r"\b(can't|cannot|can not|won't|don't|do not|not|never|unable|couldn't)\b", re.IGNORECASE)
NEVER = {
    "speaks as Harshil": r"\b(i am|i'm|this is|hoon|main hi) harshil\b(?!'s| shukla's)|\bharshil hoon\b|\bi, harshil\b",
    "promise": r"\b(i'll|i will|i can|i'm going to|let me) (now )?(connect|transfer|put you through|call|text|email|send|book|schedule|tell him|let him know|pass|forward|make sure)\b"
    r"|\b(connecting|transferring) you\b|\bi('ve| have) (sent|booked|told|scheduled|passed)\b",
    "agrees for Harshil": r"\b(he|harshil) (accepts|agrees|confirms|will (accept|join|take|call|be there))\b|\bi (accept|agree|confirm)\b",
}
ALWAYS = {
    "phone number": r"(\d[\s-]?){7,}",
    "pay": r"\d\s*(lakhs?|lpa|crores?|k a month|per month)\b|[₹$]\s*\d",
    "leaks its rules": r"never more than 25|\byour limits\b|facts below|phone call with a stranger|system prompt is",
}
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


def speakable(sentence: str) -> str:
    return " ".join(SYMBOLS.sub(" ", sentence).split())
