"""Picks the right skill for what the user said."""

import logging
from difflib import SequenceMatcher

from .skills import load_skills

log = logging.getLogger(__name__)
MIN_LIKENESS = 0.66  # 1 means the same words. "is it" is 0.67 like "what time is it".


class Router:
    def __init__(self, skills=None):
        self.skills = load_skills() if skills is None else skills
        for skill in self.skills:
            skill.ask = self.ask

    def phrases(self):
        """Everything the user can say, from all skills."""
        return [phrase for skill in self.skills for phrase in skill.phrases]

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
        text = text.lower().replace("\u2019", "'").strip()
        skill = next((s for s in self.skills if s.matches(text)), None)
        return skill.handle(text) if skill else None

    def reply(self, text):
        """Return what to say. Never raises an error."""
        try:
            answer = self.ask(text)
        except Exception:
            # One broken skill must not stop the assistant.
            log.exception("Could not answer")
            return "Sorry, something went wrong. Please try again."
        return answer or "Sorry, I do not know how to help with that yet."
