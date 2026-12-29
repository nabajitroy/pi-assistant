"""The rules every skill follows."""

from abc import ABC, abstractmethod


class Skill(ABC):
    # Things the user may say. The Pi only understands words from these lists.
    phrases = []

    # Call self.announce(text) to speak without being asked, like a timer does.
    announce = staticmethod(print)

    @abstractmethod
    def matches(self, text):
        """Return True if this skill can answer. Text is lower case."""

    def is_complete(self, text):
        """Return False if a part is missing, like the time of a timer."""
        return True

    @abstractmethod
    def handle(self, text):
        """Return the reply as a string that is easy to say out loud."""
