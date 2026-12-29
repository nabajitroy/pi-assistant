"""Tells the time and the date."""

import re
from datetime import datetime

from .base import Skill

TIME = re.compile(r"\b(what time|the time|current time|time is it|time it is)\b")
DATE = re.compile(r"\b(what day|what date|the date|today's date)\b")


class ClockSkill(Skill):
    phrases = [
        "what time is it", "what is the time", "tell me the time",
        "what is the date", "what is the date today",
    ]

    def matches(self, text):
        return bool(TIME.search(text) or DATE.search(text))

    def handle(self, text):
        now = datetime.now()
        if DATE.search(text):
            return f"Today is {now:%A}, {now.day} {now:%B %Y}."
        return f"It is {now.hour % 12 or 12}:{now:%M %p}."
