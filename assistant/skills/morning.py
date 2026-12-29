"""Says good morning, with the date, the weather, and the news."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor

from .base import Skill

log = logging.getLogger(__name__)

# Questions for the other skills. Change these to change what you hear.
QUESTIONS = ["what is the date", "what is the weather today", "what is the news"]


class MorningSkill(Skill):
    phrases = ["good morning"]

    def matches(self, text):
        return bool(re.search(r"\bgood morning\b", text))

    def handle(self, text):
        # Ask at the same time, because the internet is slow.
        with ThreadPoolExecutor(len(QUESTIONS)) as pool:
            answers = list(pool.map(self._ask_safely, QUESTIONS))
        parts = ["Good morning.", *filter(None, answers)]
        if None in answers:
            parts.append("Sorry, I could not get everything today.")
        return " ".join(parts)

    def _ask_safely(self, question):
        """Return the answer, or None. One problem must not stop the rest."""
        try:
            return self.ask(question)
        except Exception:
            log.exception("No answer for %r", question)
            return None
