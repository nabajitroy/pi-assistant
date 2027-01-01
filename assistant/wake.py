"""Checks if a sentence starts with the wake word.

The wake word is set by WAKE_WORD in the .env file. "computer" works best.
"atri,computer" allows both.

Vosk does not know the word "Atri". It hears similar words instead, such as
"a tree". So we keep a list of what the name sounds like. Teach mode
(--teach-name) makes this list from the user's own voice.
"""

import re

from . import config

# Used until the user runs teach mode. People say "Atri" in many ways, and Vosk
# wrote these for them in tests. Not "at three", because people say that often.
DEFAULT_SOUNDS = [
    "a tree", "ah tree", "uh tree", "oh tree", "our tree", "my tree",
    "at tree", "at re", "a three", "ah three", "uh three", "oh three", "up three",
    "are three", "my three", "i three", "artery", "audrey", "a tray", "a trip",
    "tree",
]
# How OpenAI can write the name.
SPELLINGS = r"atri|attri|aatri|atree|atry|attry|ah?[ -]tri"
# Shorter sounds, like "a" or "the", would wake the Pi all the time.
MIN_LETTERS = 4


def load_sounds():
    """Return what the wake words can sound like."""
    names = [name.strip() for name in config.WAKE_WORD.split(",") if name.strip()]
    sounds = []
    for name in names:
        sounds += _load_atri() if name == config.ASSISTANT_NAME.lower() else [name]
    return sounds


def _load_atri():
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

    def add_name(self, phrases, parts=()):
        """Return everything the user can say, also with the name in front.

        Without "computer what time is it" in the list, Vosk often heard only
        "what time is it".
        """
        joined = [f"{sound} {phrase}" for sound in self.sounds for phrase in phrases]
        hey = [f"hey {sound}" for sound in self.sounds]
        return [*phrases, *parts, *self.sounds, *hey, *joined]

    def remove_name(self, text):
        """Remove the name from text with capitals and commas, like "Atri, hi."."""
        names = {*self.sounds, *DEFAULT_SOUNDS}
        pattern = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        hey = r"\W*(?:(?:hey|ok|okay)\W+)?"
        # Similar words go only once: "Atri, a trip to Delhi" keeps "a trip".
        name = rf"^(?:(?:{hey}(?:{SPELLINGS})\b\W*)+|{hey}(?:{pattern})\b\W*)"
        return re.sub(name, "", text, flags=re.IGNORECASE)

    def get_command(self, text):
        """Return what came after the name, or None if the name was not said."""
        match = self._pattern.match(text)
        return match.group(1) if match else None
