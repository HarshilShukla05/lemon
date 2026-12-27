"""Names that the ears write wrong. Each one was heard in our tests or in a real call."""

import re

NAMES = {
    "Harshil": re.compile(
        r"\bh[aeu]r?sh(?:[aeiou]+l+|ir|em)\b"  # Harshal, Harshel, Harshall, Hashil, Hashir, Hashem
        r"|\bharsh (?:heal|hill|he'll|eel|ill|show)\b"
        r"|(?<=\bto )harsh\b|(?<=\bwith )harsh\b|(?<=\bis )harsh(?= (?:free|available|there|good)\b)",
        re.IGNORECASE,
    ),
}


def right_names(text: str) -> str:
    for name, heard in NAMES.items():
        text = heard.sub(name, text)
    return text
