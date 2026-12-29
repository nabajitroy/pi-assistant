"""The rules every skill follows."""

from abc import ABC, abstractmethod


class Skill(ABC):
    # Things the user may say. The Pi only understands words from these lists.
    phrases = []

    # Call self.announce(text) to speak without being asked, like a timer does.
    announce = staticmethod(print)

    # Call self.ask(text) to get the answer of another skill. The router sets it.
    ask = None

    def pause(self, who):
        """Be quiet, because the user or the assistant talks. who is a name."""

    def resume(self, who):
        """The talking is over. Safe to call without pause."""

    @abstractmethod
    def matches(self, text):
        """Return True if this skill can answer. Text is lower case."""

    def is_complete(self, text):
        """Return False if a part is missing, like the time of a timer."""
        return True

    @abstractmethod
    def handle(self, text):
        """Return the reply as a string that is easy to say out loud."""
