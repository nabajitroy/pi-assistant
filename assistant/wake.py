"""Checks if a sentence starts with the wake word.

The wake word is set by WAKE_WORD in the .env file. "computer" works best.

Vosk does not know the word "Atri". It hears similar words instead, such as
"a tree". So we keep a list of what the name sounds like. Teach mode
(--teach-name) makes this list from the user's own voice.
"""

import re

from . import config

# Used until the user runs teach mode. Vosk gave most of these in tests.
DEFAULT_SOUNDS = [
    "a tree", "ah tree", "uh tree", "our tree", "at re", "a three",
    "artery", "audrey", "battery",
]
# Shorter sounds, like "a" or "the", would wake the Pi all the time.
MIN_LETTERS = 4


def load_sounds():
    """Return what the wake word can sound like."""
    if config.WAKE_WORD != config.ASSISTANT_NAME.lower():
        return [config.WAKE_WORD]
    try:
        lines = config.WAKE_WORDS_FILE.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return DEFAULT_SOUNDS
    return [line.strip() for line in lines if line.strip()] or DEFAULT_SOUNDS


def pick_sounds(heard):
    """Keep the useful sounds from teach mode, without repeats."""
    useful = [h for h in heard if len(h.replace(" ", "")) >= MIN_LETTERS]
    return sorted(set(useful))


def save_sounds(sounds):
    config.WAKE_WORDS_FILE.write_text("\n".join(sounds) + "\n", encoding="utf-8")


class WakeWord:
    def __init__(self, sounds=None):
        self.sounds = sorted(sounds or load_sounds(), key=len, reverse=True)
        names = "|".join(re.escape(s) for s in self.sounds)
        self._pattern = re.compile(rf"(?:(?:(?:hey|ok|okay|the)\s+)?(?:{names})\b\s*)+(.*)")

    def add_name(self, phrases):
        """Return everything the user can say, also with the name in front.

        Without "computer what time is it" in the list, Vosk often heard only
        "what time is it".
        """
        joined = [f"{sound} {phrase}" for sound in self.sounds for phrase in phrases]
        return [*phrases, *self.sounds, *joined]

    def get_command(self, text):
        """Return what came after the name, or None if the name was not said."""
        match = self._pattern.match(text)
        return match.group(1) if match else None
