"""Sets timers. Timers are lost when the assistant restarts."""

import re
import threading
import time

from .base import Skill

SMALL_NUMBERS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
TENS = "twenty thirty forty fifty sixty".split()
NUMBERS = {word: value for value, word in enumerate(SMALL_NUMBERS)}
NUMBERS |= {word: 20 + 10 * place for place, word in enumerate(TENS)}
NUMBERS |= {"a": 1, "an": 1}

UNITS = {"second": 1, "minute": 60, "hour": 3600}
MAX_SECONDS = 24 * 3600

TIMER = re.compile(r"\btimers?\b")
LEFT = re.compile(r"\bhow (much time|long)\b.*\bleft\b|\btime is left\b")
CANCEL = re.compile(r"\b(cancel|stop|delete)\b")

# Times the Pi can understand by voice. Fewer choices means fewer mistakes.
SPOKEN_TIMES = [
    "one minute", "two minutes", "three minutes", "five minutes", "ten minutes",
    "fifteen minutes", "twenty minutes", "thirty minutes", "one hour",
]


def parse_seconds(text):
    """Turn "one hour and five minutes" into 3900. Return 0 if there is no time."""
    total = number = 0
    for word in re.findall(r"[a-z]+|\d+", text):
        unit = UNITS.get(word.removesuffix("s"))
        if unit:
            total += number * unit
            number = 0
        elif word.isdigit():
            number = int(word)
        elif word in NUMBERS:
            # "twenty five" is 20 + 5, but "a five" is just 5.
            number = NUMBERS[word] + (number if number >= 20 else 0)
        else:
            number = 0
    return total


def describe(seconds):
    """Turn 90 into "1 minute and 30 seconds"."""
    parts = []
    for name in ("hour", "minute", "second"):
        count, seconds = divmod(seconds, UNITS[name])
        if count:
            parts.append(f"{count} {name}{'' if count == 1 else 's'}")
    return " and ".join(parts) or "0 seconds"


class TimerSkill(Skill):
    asks_back = True
    phrases = [
        *(f"set a timer for {length}" for length in SPOKEN_TIMES),
        "cancel the timer", "stop the timer", "how much time is left",
    ]

    def __init__(self):
        self._lock = threading.Lock()
        self._timers = {}  # timer -> the time when it ends

    def matches(self, text):
        return bool(TIMER.search(text) or LEFT.search(text))

    def is_complete(self, text):
        return bool(LEFT.search(text) or CANCEL.search(text) or parse_seconds(text))

    def handle(self, text):
        if LEFT.search(text):
            return self._time_left()
        if CANCEL.search(text):
            return self._cancel()
        seconds = parse_seconds(text)
        if not seconds:
            return "For how long? Say, set a timer for five minutes."
        if seconds > MAX_SECONDS:
            return "Sorry, a timer can be 24 hours at most."
        return self._start(seconds)

    def _start(self, seconds):
        timer = threading.Timer(seconds, lambda: self._finish(timer, seconds))
        timer.daemon = True
        with self._lock:
            self._timers[timer] = time.monotonic() + seconds
        timer.start()
        return f"Timer set for {describe(seconds)}."

    def _finish(self, timer, seconds):
        with self._lock:
            if self._timers.pop(timer, None) is None:
                return  # It was cancelled at the last moment.
        message = f"Time is up. Your timer for {describe(seconds)} is done."
        self.announce(f"{message} {message}")

    def _time_left(self):
        with self._lock:
            ends = sorted(self._timers.values())
        if not ends:
            return "There is no timer."
        left = max(1, round(ends[0] - time.monotonic()))
        return f"You have {describe(left)} left."

    def _cancel(self):
        with self._lock:
            timers = list(self._timers)
            self._timers.clear()
        for timer in timers:
            timer.cancel()
        if not timers:
            return "There is no timer."
        return "Timer cancelled." if len(timers) == 1 else "All timers cancelled."
