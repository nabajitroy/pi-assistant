"""What every music service must be able to do."""

from abc import ABC, abstractmethod


class MusicError(Exception):
    """No music could be found or played."""


class MusicService(ABC):
    # Kinds of music the user can ask for, such as "relaxing". May be empty.
    styles = ()

    @abstractmethod
    def play(self, style=None):
        """Start music, and return the name to say. Raise MusicError if none."""

    @abstractmethod
    def next(self):
        """Go forward, and return the name to say."""

    @abstractmethod
    def previous(self):
        """Go back, and return the name to say."""

    @abstractmethod
    def stop(self):
        """Stop the music."""

    @abstractmethod
    def pause(self):
        """Be quiet for a moment. Music started now must wait for resume()."""

    @abstractmethod
    def resume(self):
        """Go on after pause(). Do nothing if no music is on."""

    @property
    @abstractmethod
    def is_on(self):
        """True if the user wants music, also while it is paused."""
