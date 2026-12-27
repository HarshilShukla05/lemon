"""Finds a time with the caller. All of it is plain code: a language model would invent a free time sooner or later."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

INDIA = "Asia/Kolkata"
WANTS = re.compile(
    r"\b(book|schedule|arrange|set up|fix)\b.*\b(call|meeting|time|talk|slot|chat|one|it|him|harshil|appointment|interview)\b"
    r"|\b(talk|speak|meet|chat|connect|call|interview)( me| up)?( to| with)? (him|harshil)\b"
    r"|\b(when|what times?|is) (is )?(he|harshil) (be )?(free|available)\b|\b(free|available) (time|slot)s?\b|\bput me through\b",
    re.IGNORECASE,
)
YES = re.compile(
    r"^\W*(oh |um |well )?(yes|yeah|yep|yup|sure|ok|okay|please|of course|definitely|absolutely|sounds good|go ahead|great|perfect|why not)\b",
    re.IGNORECASE,
)
NO = re.compile(r"^\W*(no|nope|not now|not really|never mind|maybe later)\b", re.IGNORECASE)
OTHER = re.compile(
    r"\b(other|another|different|later|next) (day|time|one|week)s?\b|\bnone of\b|\b(don't|doesn't|can't|won't|not) (work|make|suit)\b",
    re.IGNORECASE,
)
ANY = re.compile(
    r"\b(any ?time|any of|either|whenever|earliest|soonest|first one|the first|you (choose|pick)|asap|as soon as possible)\b",
    re.IGNORECASE,
)
NOW = re.compile(
    r"\b(right now|urgent\w*|immediately|connect|transfer|put me through|free now|available now)\b", re.IGNORECASE
)
QUESTION = re.compile(r"\s*(?:But )?\bshall I (?:find|get|book)\b[^?]*\?", re.IGNORECASE)
REST = 3  # answers before Lemon may ask again. More often would sound pushy.
SHALL_I = re.compile(r"\b(find|get|book)\b.*\btime\b.*\?|\btime with (him|harshil)\?", re.IGNORECASE)
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
NUMBERS = {
    w: n
    for n, w in enumerate(
        ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"], 1
    )
}
_N = rf"(\d{{1,2}}|{'|'.join(NUMBERS)})"
_HALF = r"(?:[:. ]?(00|30|thirty))?"
# "5 people" is not a time
_NOT = r"(?! (?:years?|people|lakhs?|percent|days?|minutes?|months?|weeks?|hours?|engineers?|person|questions?|million|times?)\b)"
_AMPM = r"\s*([ap])\.?\s?m\b\.?"
CLOCK = [  # from sure to less sure
    re.compile(rf"\b{_N}{_HALF}{_AMPM}", re.IGNORECASE),
    re.compile(
        rf"\b(?:at|around|about|by) {_N}{_HALF}(?: o'?clock)?\b{_NOT}()",
        re.IGNORECASE,
    ),
    re.compile(rf"\b{_N}{_HALF} o'?clock()", re.IGNORECASE),
]
ALONE = re.compile(rf"\b{_N}{_HALF}\b{_NOT}()", re.IGNORECASE)  # "five", only in a short answer to our question
PART = {"morning": (5, 12), "afternoon": (12, 17), "evening": (17, 22), "night": (19, 24), "tonight": (17, 24)}
SCREEN = "It's on your screen now. Type your email there, and press Book."
NOT_NOW = "I can't connect you right now, sorry! But I can find you a time."
NO_CALENDAR = "I can't see his calendar right now, sorry! Please pick a time on the site, right below this call."


@dataclass
class Booking:
    """The state of one caller. `hear` gives an answer when the talk is about a time, and None when it is not."""

    zone: str = INDIA
    free: list[datetime] = field(default_factory=list)
    asked: bool = False  # Lemon just said something like "Shall I find you a time with him?"
    near: bool = False  # a time came up in this call, so "five is fine" is about a time
    offered: list[datetime] = field(default_factory=list)
    picked: datetime | None = None
    since: int = REST  # answers since Lemon asked for the last time

    def fill(self, times: list[int], zone: str | None) -> None:
        """The free times as the site gives them, in milliseconds, and the time zone of the caller's browser."""
        try:
            tz = ZoneInfo(zone or INDIA)
        except (ZoneInfoNotFoundError, ValueError):
            tz = ZoneInfo(INDIA)
        self.zone, self.free = str(tz), [datetime.fromtimestamp(t / 1000, tz) for t in sorted(times)]

    def lemon_said(self, text: str) -> None:
        self.asked = bool(SHALL_I.search(text))
        self.near = self.near or self.asked
        self.since = 0 if self.asked else self.since + 1

    def without_question(self, text: str) -> str:
        """Drops "Shall I find you a time?" if Lemon asked it a moment ago, or if times are on the table already."""
        return QUESTION.sub("", text).strip() if self.offered or self.since < REST else text

    def hear(self, text: str, now: datetime | None = None) -> str | None:
        """What Lemon says next. If a time is agreed, it is in `picked`."""
        self.picked = None
        now = now or datetime.now(ZoneInfo(self.zone))
        wants, asked, self.asked = bool(WANTS.search(text)), self.asked, False
        if NO.search(text) and not self._day(text, now) and not self._clock(text) and not OTHER.search(text):
            self.offered = []
            return None
        named = self.near and self._clock(text)
        if not (wants or self.offered or named or (asked and (YES.search(text) or self._day(text, now)))):
            return None
        if not self.free:
            return NO_CALENDAR
        day, clock = self._day(text, now), self._clock(text)
        found = [t for t in self.free if self._fits(t, text, day, clock)]
        if clock and found:
            if not day and self.offered:  # "five" means five on the day that we talk about
                same = [t for t in found if t.date() == self.offered[0].date()]
                if not same:
                    return f"He can't on that day. {self._offer(found[:1], now)}"
                found = same
            if not day and not self.offered:  # nobody named a day yet, so Lemon asks before it takes one
                return self._offer(found[:1], now)
            return self._pick(found[0], now)
        if self.offered and ANY.search(text):
            return self._pick(self.offered[0], now)
        if self.offered and YES.search(text) and len(self.offered) == 1:
            return self._pick(self.offered[0], now)
        if day or clock or any(re.search(rf"\b{p}\b", text, re.IGNORECASE) for p in PART):
            if found and (wants or self.offered or asked or named):
                return self._offer(found, now)
            if day or clock:
                near = [t for t in self.free if day and t.date() == day] or self.free
                return f"He isn't free then, sorry! {self._offer(near, now)}"
        if self.offered and OTHER.search(text):
            later = [t for t in self.free if t.date() > self.offered[0].date()] or self.free
            return self._offer(later, now)
        if self.offered and YES.search(text) and len(text.split()) <= 6:
            return f"Which one: {self._list(self.offered)}?"
        if wants or (asked and YES.search(text)):
            sorry = NOW.search(text) and not asked
            return f"{NOT_NOW if sorry else 'Sure!'} {self._offer(self.free, now)}"
        return None  # a question in between. The offer stays open.

    def _fits(self, t: datetime, text: str, day, clock) -> bool:
        if day and t.date() != day:
            return False
        if clock:
            hour, minute, half = clock
            if t.minute != minute or t.hour % 12 != hour % 12 or (half and (t.hour >= 12) != (half == "p")):
                return False
        for name, (start, end) in PART.items():
            if re.search(rf"\b{name}\b", text, re.IGNORECASE) and not start <= t.hour < end:
                return False
        return True

    def _day(self, text: str, now: datetime):
        low = text.lower()
        if "day after tomorrow" in low:
            return (now + timedelta(days=2)).date()
        if re.search(r"\btomorrow\b", low):
            return (now + timedelta(days=1)).date()
        if re.search(r"\b(today|tonight)\b", low):
            return now.date()
        for i, name in enumerate(DAYS):
            if re.search(rf"\b{name}\b", low):
                ahead = (i - now.weekday()) % 7
                if ahead == 0 and not any(t.date() == now.date() for t in self.free):
                    ahead = 7
                return (now + timedelta(days=ahead)).date()
        return None

    def _clock(self, text: str) -> tuple[int, int, str] | None:
        short = len(text.split()) <= 7 and (self.offered or self.near)
        for pattern in [*CLOCK, *([ALONE] if short else [])]:
            for m in pattern.finditer(text):
                word, half, ampm = m[1].lower(), m[2], (m[3] or "").lower()
                if pattern is ALONE and word == "one":  # "that one", "which one"
                    continue
                hour = NUMBERS.get(word) or int(word)
                if 1 <= hour <= 12:
                    return hour, 30 if half in ("30", "thirty") else 0, ampm
                if 13 <= hour <= 23:
                    return hour, 30 if half in ("30", "thirty") else 0, "p"
        return None

    def _pick(self, t: datetime, now: datetime) -> str:
        self.picked, self.offered = t, [t]
        return f"Great, {self.name(t, now)}! {SCREEN}"

    def _offer(self, times: list[datetime], now: datetime) -> str:
        """Three times of one day. More would be hard to remember on a phone."""
        self.offered = [t for t in times if t.date() == times[0].date()][:3]
        day = self._day_name(self.offered[0], now)
        yours = "" if self.zone == INDIA else ", your time"
        one = len(self.offered) == 1
        return f"He's free {day} at {self._list(self.offered)}{yours}. {'Does that work?' if one else 'Which one suits you?'}"

    def name(self, t: datetime, now: datetime | None = None) -> str:
        now = now or datetime.now(ZoneInfo(self.zone))
        return f"{self._day_name(t, now)} at {self._list([t])}"

    @staticmethod
    def _day_name(t: datetime, now: datetime) -> str:
        ahead = (t.date() - now.date()).days
        if ahead < 2:
            return ("today", "tomorrow")[max(ahead, 0)]
        return f"{'next' if ahead >= 7 else 'on'} {DAYS[t.weekday()].capitalize()}"

    @staticmethod
    def _list(times: list[datetime]) -> str:
        """[4 pm, 5 pm, 6 pm] is "4, 5 or 6 pm"."""
        parts = [f"{t.hour % 12 or 12}{f':{t.minute:02}' if t.minute else ''}" for t in times]
        halves = ["am" if t.hour < 12 else "pm" for t in times]
        words = [
            p if i + 1 < len(parts) and halves[i] == halves[i + 1] else f"{p} {halves[i]}" for i, p in enumerate(parts)
        ]
        return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} or {words[-1]}"
