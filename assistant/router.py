"""Picks the right skill for what the user said."""

import logging
import re
from difflib import SequenceMatcher

from .services import AIError
from .skills import load_skills

log = logging.getLogger(__name__)
MIN_LIKENESS = 0.66  # 1 means the same words. "is it" is 0.67 like "what time is it".


class Router:
    def __init__(self, skills=None, ai=None):
        self.ai = ai  # Answers what no skill can answer. May be None.
        self.skills = load_skills() if skills is None else skills
        for skill in self.skills:
            skill.ask = self.ask

    def phrases(self):
        """Everything the user can say, from all skills."""
        return [phrase for skill in self.skills for phrase in skill.phrases]

    def parts(self):
        """Pieces of sentences, which are said after a phrase."""
        return [part for skill in self.skills for part in skill.parts]

    def start(self):
        for skill in self.skills:
            skill.start()

    def pause(self, who):
        """Pause the music while somebody talks."""
        for skill in self.skills:
            skill.pause(who)

    def resume(self, who):
        for skill in self.skills:
            skill.resume(who)

    def set_announcer(self, announce):
        """Tell the skills how to speak without being asked."""
        for skill in self.skills:
            skill.announce = announce

    def knows(self, text):
        """Return True if a skill can answer this, without guessing."""
        skill = self._find(text)
        return skill is not None and skill.is_complete(text)

    def is_spoken_command(self, text):
        """Return True if the text is exactly a command from the phrase lists.

        Vosk builds wrong sentences from the words it knows, such as "what is a
        joke" for a question about the sky. So similar is not good enough.
        """
        if not self.knows(text):
            return False
        rest = [text.removeprefix(p) for p in self.phrases() if f"{text} ".startswith(f"{p} ")]
        parts = "|".join(re.escape(p) for p in sorted(self.parts(), key=len, reverse=True))
        return any(re.fullmatch(rf"(?: (?:{parts}))*" if parts else "", r) for r in rest)

    def is_unfinished(self, text):
        """Return True if a skill waits for more words, like the time."""
        skill = self._find(text)
        return skill is not None and skill.asks_back and not skill.is_complete(text)

    def understands(self, text):
        guess = self.guess(text)
        skill = next((s for s in self.skills if s.matches(guess)), None)
        return skill is not None and skill.is_complete(guess)

    def guess(self, text):
        """Fix a spoken question when the mic missed a word.

        Returns the most similar known phrase. If two are equally similar, or
        none is close, the text stays as it is.
        """
        if any(skill.matches(text) for skill in self.skills):
            return text
        words = text.split()
        scores = sorted(
            (
                (SequenceMatcher(None, words, phrase.split()).ratio(), phrase)
                for phrase in set(self.phrases())
            ),
            reverse=True,
        )
        if not scores or scores[0][0] < MIN_LIKENESS:
            return text
        if len(scores) > 1 and scores[0][0] == scores[1][0]:
            return text
        return scores[0][1]

    def ask(self, text):
        """Return the answer of the right skill, or None. Errors are raised."""
        text = self._clean(text)
        skill = self._find(text)
        return skill.handle(text) if skill else None

    def reply(self, text):
        """Return what to say. Never raises an error."""
        try:
            answer = self.ai.ask(text) if self._is_for_ai(text) else self.ask(text)
        except AIError as error:
            return str(error)
        except Exception:
            # One broken skill must not stop the assistant.
            log.exception("Could not answer")
            return "Sorry, something went wrong. Please try again."
        return answer or "Sorry, I do not know how to help with that yet."

    def _is_for_ai(self, text):
        text = self._clean(text)
        skill = self._find(text)
        return self.ai is not None and not (
            skill and (skill.is_complete(text) or skill.asks_back)
        )

    def _find(self, text):
        return next((s for s in self.skills if s.matches(text)), None)

    @staticmethod
    def _clean(text):
        return text.lower().replace("\u2019", "'").strip(" .,!?")
