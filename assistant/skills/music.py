"""Plays music. The music itself comes from the services in assistant/music."""

import logging
import re
import threading

from .. import config
from ..music import SERVICES, MusicError
from .base import Skill

log = logging.getLogger(__name__)
RADIO = "radio"
PHONE = "phone"
USER = "user"  # The user said "pause", so the music waits for "resume".

MUSIC = re.compile(r"\b(music|radio|songs?|station)\b")
RADIO_WORDS = re.compile(r"\b(radio|station)\b")
STOP = re.compile(r"\b(stop|off)\b")
NEXT = re.compile(r"\b(next|change|another)\b")
PREVIOUS = re.compile(r"\b(previous|back)\b")
PAUSE = re.compile(r"\bpause\b")
RESUME = re.compile(r"\b(resume|continue)\b")
PLAY = re.compile(r"\b(play|start|on)\b")
SAME_STYLE = {"bengali": "bangla", "love songs": "romantic songs", "love song": "romantic song"}


def find_style(text, service):
    """Return the style of this service that is in the text, or None."""
    for word, usual in SAME_STYLE.items():
        text = re.sub(rf"\b{word}\b", usual, text)
    return next((s for s in service.styles if re.search(rf"\b{s}\b", text)), None)


class MusicSkill(Skill):
    phrases = [
        "play music", "stop the music", "next song", "previous song",
        "play the radio", "stop the radio", "next station", "previous station",
        "play hindi songs", "play popular songs", "play relaxing music",
        "play piano music", "play romantic songs", "play love songs",
        "play bangla songs", "play bangla music", "play michael jackson",
        "play english songs", "play classical music",
        "pause", "pause the music", "resume the music", "continue the music",
    ]

    def __init__(self):
        self._lock = threading.RLock()
        self._services = {}  # Made when first used, to save memory.
        self._current = None
        self._paused_by = set()

    def matches(self, text):
        if MUSIC.search(text) or text == "pause":
            return True
        # "Play michael jackson" has no word for music in it.
        return bool(PLAY.search(text)) and any(
            find_style(text, service) for service in SERVICES.values()
        )

    def is_complete(self, text):
        return any(words.search(text) for words in (STOP, PAUSE, RESUME, NEXT, PREVIOUS, PLAY))

    def handle(self, text):
        with self._lock:
            if STOP.search(text):
                return self._stop()
            if PAUSE.search(text):
                return self._pause_for_user()
            try:
                if RESUME.search(text):
                    return self._continue()
                if NEXT.search(text):
                    name = self._use(self._pick(text, stay=True)).next()
                elif PREVIOUS.search(text):
                    name = self._use(self._pick(text, stay=True)).previous()
                elif PLAY.search(text):
                    service = self._pick_to_play(text)
                    name = self._use(service).play(find_style(text, service))
                else:
                    return "Say play music, stop the music, or next song."
            except (MusicError, OSError):
                log.exception("Could not play music")
                return "Sorry, I could not find any music now."
            return f"Playing {name}."

    def pause(self, who):
        with self._lock:
            is_new = who not in self._paused_by
            self._paused_by.add(who)
            # Look at the phone before pausing it. Other music gets quiet at once.
            if self._current and self._current is not self._services.get(PHONE):
                self._current.pause()
            if is_new:
                self._notice_phone()
            if self._current:
                self._current.pause()

    def resume(self, who):
        with self._lock:
            self._paused_by.discard(who)
            if self._current and not self._paused_by:
                self._current.resume()

    def _stop(self):
        if not (self._current and self._current.is_on):
            return "There is no music playing."
        self._current.stop()
        self._paused_by.discard(USER)
        return "Music stopped."

    def _pause_for_user(self):
        if not (self._current and self._current.is_on):
            return "There is no music playing."
        self._paused_by.add(USER)
        self._current.pause()
        return "Music paused."

    def _continue(self):
        """Go on after "pause", or start the last music again."""
        phone = self._get(PHONE)
        if self._current is phone and not phone.is_connected():
            return "Sorry, I cannot reach your phone."
        if self._current and self._current.is_on:
            self._paused_by.discard(USER)
            if not self._paused_by:
                self._current.resume()
            return "Okay."
        service = self._current or self._pick_to_play("")
        return f"Playing {self._use(service).play()}."

    def _notice_phone(self):
        """Take over a phone that plays, because the user started it by hand."""
        phone = self._get(PHONE)
        if phone.notice():
            self._paused_by.discard(USER)
            if self._current and self._current is not phone:
                self._current.stop()
            self._current = phone

    def _get(self, name):
        if name not in self._services:
            self._services[name] = SERVICES[name]()
        return self._services[name]

    def _pick(self, text, stay=False):
        """Choose the service. stay keeps the one that is playing."""
        if RADIO_WORDS.search(text):
            return self._get(RADIO)
        if stay and self._current:
            return self._current
        chosen = config.MUSIC_SERVICE
        if chosen not in SERVICES:
            log.error("MUSIC_SERVICE %r is not known. Using the radio.", chosen)
            chosen = RADIO
        # If the chosen service does not have the style, use one that has it.
        for name in (chosen, *SERVICES):
            if find_style(text, SERVICES[name]):
                return self._get(name)
        return self._get(chosen)

    def _pick_to_play(self, text):
        """Choose the phone if it is connected and no other music was named."""
        named = RADIO_WORDS.search(text) or any(
            find_style(text, service) for service in SERVICES.values()
        )
        phone = self._get(PHONE)
        return phone if not named and phone.is_connected() else self._pick(text)

    def _use(self, service):
        """Make this the only service that plays."""
        self._paused_by.discard(USER)
        if self._current is not service:
            if self._current:
                self._current.stop()
            self._current = service
        if self._paused_by:
            service.pause()
        else:
            service.resume()
        return service
