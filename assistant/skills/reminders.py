"""Reminds the user of things. Reminders are saved, so a restart is no problem."""

import json
import logging
import os
import re
import threading
from datetime import datetime, timedelta

from .. import config
from .base import Skill
from .timer import NUMBERS, SPOKEN_TIMES, describe, parse_seconds

log = logging.getLogger(__name__)
CHECK_SECONDS = 1
LATE_SECONDS = 120  # Later than this, the Pi says that you missed it.

# Things the Pi understands by voice. Add your own with REMINDERS in .env.
TASKS = [
    "drink water", "take my medicine", "call my mother", "check the stove",
    "do the laundry", "take a break", "go to bed", "do my homework",
    "water the plants", "pay the bills", "take out the trash", "exercise",
]
HOURS = "one two three four five six seven eight nine ten eleven twelve".split()
MINUTES = {"fifteen": 15, "thirty": 30, "forty five": 45}
DAY_PARTS = ["in the morning", "in the afternoon", "in the evening", "at night"]

REMIND = re.compile(r"\bremind me\b")
LIST = re.compile(r"\breminders?\b")  # Anything unclear only reads them out.
CANCEL = re.compile(r"\b(cancel|delete|clear|stop)\b.*\breminders?\b")

_number = "|".join(sorted(NUMBERS, key=len, reverse=True))
IN_TIME = re.compile(rf"\bin (?:(?:{_number}|\d+|and|seconds?|minutes?|hours?)\b\s*)+")
AT_TIME = re.compile(
    rf"\bat (?:(?P<name>noon|midnight)|(?P<hour>{'|'.join(HOURS)}|\d{{1,2}})\b"
    rf"(?:[: ](?P<minute>{'|'.join(MINUTES)}|\d\d)\b)?(?: o'clock)?"
    r"(?:\s*(?P<part>(?:a\.?\s?m|p\.?\s?m)\b\.?|in the (?:morning|afternoon|evening)|at night))?)"
)
DAY = re.compile(r"\b(today|tonight|tomorrow)\b")


def parse_when(text, now):
    """Return the time as a datetime, or None if there is no clear time."""
    if match := IN_TIME.search(text):
        seconds = parse_seconds(match.group())
        return now + timedelta(seconds=seconds) if seconds else None
    match = AT_TIME.search(text)
    if not match:
        return None

    part = match["part"] or ""
    if match["name"]:
        hour, minute = (12 if match["name"] == "noon" else 0), 0
        both = False
    else:
        hour = HOURS.index(match["hour"]) + 1 if match["hour"] in HOURS else int(match["hour"])
        minute = match["minute"] or "0"
        minute = MINUTES.get(minute) if minute in MINUTES else int(minute)
        if hour > 23 or minute > 59:
            return None
        both = 1 <= hour <= 12 and not part and "tonight" not in text
        if 1 <= hour <= 12:
            hour = _to_24_hours(hour, part, "tonight" in text)

    when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if "tomorrow" in text:
        if both and hour < 7:
            when += timedelta(hours=12)  # "Tomorrow at four" is in the afternoon.
        return when + timedelta(days=1)
    # Without "morning" or "evening", use the next time the clock shows this.
    while when <= now:
        when += timedelta(hours=12 if both else 24)
    return when


def _to_24_hours(hour, part, tonight):
    hour %= 12
    if "night" in part or tonight:
        return hour if hour < 5 else hour + 12  # "Two at night" is 2 AM.
    if part.startswith("p") or "afternoon" in part or "evening" in part:
        return hour + 12
    return hour


def parse_task(text):
    """Return what to remind of, or "" if it was not said."""
    text = re.sub(r"\bhalf an hour\b", "thirty minutes", text)
    for pattern in (IN_TIME, AT_TIME, DAY):
        text = pattern.sub(" ", text)
    text = REMIND.split(text, maxsplit=1)[-1]
    text = re.sub(r"\bplease\b", " ", text)
    text = " ".join(text.split()).strip(" .,!?")
    return re.sub(r"^(to|about|of)\b\s*", "", text)


def describe_time(when, now):
    clock = f"at {when.hour % 12 or 12}:{when:%M %p}"
    days = (when.date() - now.date()).days
    return clock if days == 0 else f"tomorrow {clock}" if days == 1 else f"on {when:%A} {clock}"


def _to_do(task):
    """Turn "call my mother" into " to call your mother"."""
    return f" to {re.sub(r'\bmy\b', 'your', task)}" if task else ""


class ReminderSkill(Skill):
    asks_back = True
    is_first = True  # "Remind me to play music" is not for the music skill.
    phrases = [
        "remind me",
        *(f"remind me to {task}" for task in [*TASKS, *config.REMINDERS]),
        "what are my reminders", "cancel all reminders",
    ]
    parts = [
        *(f"in {length}" for length in SPOKEN_TIMES), "in half an hour", "in two hours",
        *(f"at {hour}" for hour in HOURS), *(f"at {hour} thirty" for hour in HOURS),
        *DAY_PARTS, "a m", "p m", "tomorrow",
    ]

    def __init__(self, file=None, now=datetime.now):
        self._file = file or config.REMINDERS_FILE
        self._now = now
        self._lock = threading.Lock()
        self._reminders = self._load()  # List of (time, task).

    def start(self):
        threading.Thread(target=self._watch, daemon=True).start()

    def matches(self, text):
        return any(pattern.search(text) for pattern in (REMIND, LIST, CANCEL))

    def is_complete(self, text):
        return not REMIND.search(text) or self._when(text) is not None

    def handle(self, text):
        if not REMIND.search(text):
            return self._cancel() if CANCEL.search(text) else self._list()
        when = self._when(text)
        if not when:
            return "When? Say, remind me to drink water in ten minutes."
        task = parse_task(text)
        with self._lock:
            self._save(sorted([*self._reminders, (when, task)]))
        now = self._now()
        if IN_TIME.search(text) or "half an hour" in text:
            time = f"in {describe(round((when - now).total_seconds()))}"
        else:
            time = describe_time(when, now)
        return f"Okay. I will remind you{_to_do(task)} {time}."

    def check(self):
        """Say the reminders whose time has come."""
        now = self._now()
        with self._lock:
            due = [r for r in self._reminders if r[0] <= now]
            if due:
                self._save([r for r in self._reminders if r[0] > now])
        for when, task in due:
            if (now - when).total_seconds() > LATE_SECONDS:
                time = describe_time(when, now) if when.date() == now.date() else f"on {when:%A}"
                self.announce(f"You missed a reminder{_to_do(task)}, {time}.")
            else:
                message = f"This is your reminder{_to_do(task)}."
                self.announce(f"{message} {message}")

    def _watch(self):
        # Look at the clock again and again. The Pi has no battery clock, so its
        # time can jump after a start.
        while True:
            try:
                self.check()
            except Exception:
                log.exception("Could not say a reminder")
            threading.Event().wait(CHECK_SECONDS)

    def _when(self, text):
        text = re.sub(r"\bhalf an hour\b", "thirty minutes", text)
        return parse_when(text, self._now())

    def _list(self):
        with self._lock:
            reminders = list(self._reminders)
        if not reminders:
            return "You have no reminders."
        count = len(reminders)
        now = self._now()
        lines = [f"{_to_do(task)[4:] or 'reminder'}, {describe_time(when, now)}." for when, task in reminders]
        lines = [line[0].upper() + line[1:] for line in lines]
        return f"You have {count} reminder{'' if count == 1 else 's'}. {' '.join(lines)}"

    def _cancel(self):
        with self._lock:
            count = len(self._reminders)
            if count:
                self._save([])
        if not count:
            return "You have no reminders."
        return "Reminder cancelled." if count == 1 else "All reminders cancelled."

    def _load(self):
        try:
            saved = json.loads(self._file.read_text(encoding="utf-8"))
            return sorted((datetime.fromisoformat(r["when"]), r["task"]) for r in saved)
        except FileNotFoundError:
            return []
        except (OSError, ValueError, KeyError, TypeError):
            log.exception("Could not read %s", self._file)
            return []

    def _save(self, reminders):
        """Save first, then remember. A power cut must not break the file."""
        data = [{"when": when.isoformat(), "task": task} for when, task in reminders]
        new = self._file.with_suffix(".new")
        with new.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        new.replace(self._file)
        self._reminders = reminders
