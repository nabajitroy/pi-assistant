"""Shared code for services that give a list of sound addresses."""

import logging
import threading
from abc import abstractmethod
from dataclasses import dataclass

from .base import MusicError, MusicService
from .player import Player

log = logging.getLogger(__name__)
SHORT_SECONDS = 5  # A track that ends sooner did not work.
MAX_FAILURES = 3


@dataclass(frozen=True)
class Track:
    name: str
    url: str


class PlaylistService(MusicService):
    def __init__(self):
        self._lock = threading.RLock()
        self._player = Player(on_end=self._ended)
        self._tracks = []
        self._place = 0
        self._failures = 0
        self._on = False

    @abstractmethod
    def find_tracks(self, style):
        """Return a list of Track."""

    def is_working(self, track):
        """Check a track before it is played."""
        return True

    @property
    def is_on(self):
        return self._on

    def play(self, style=None):
        tracks = self.find_tracks(style)
        with self._lock:
            self._tracks = tracks
            self._failures = 0
            return self._go(0, step=1)

    def next(self):
        return self._go(self._place + 1, step=1) if self._tracks else self.play()

    def previous(self):
        return self._go(self._place - 1, step=-1) if self._tracks else self.play()

    def stop(self):
        with self._lock:
            self._on = False
            self._player.stop()

    def pause(self):
        self._player.pause()

    def resume(self):
        self._player.resume()

    def _go(self, first, step):
        """Play the first working track, looking forward (1) or back (-1)."""
        with self._lock:
            for tries in range(len(self._tracks)):
                place = (first + tries * step) % len(self._tracks)
                track = self._tracks[place]
                if self.is_working(track):
                    self._place = place
                    self._on = True
                    self._player.play(track.url)
                    return track.name
            self.stop()
            raise MusicError("nothing to play")

    def _ended(self, seconds):
        """Go on with the next track, but give up if nothing works."""
        with self._lock:
            if not self._on:
                return
            self._failures = self._failures + 1 if seconds < SHORT_SECONDS else 0
            if self._failures >= MAX_FAILURES:
                log.error("The music stopped, because %d tracks failed", self._failures)
                self.stop()
                return
            try:
                self.next()
            except MusicError:
                log.error("The music stopped, because no track works")
