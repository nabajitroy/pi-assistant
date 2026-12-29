"""Makes the speaker louder or quieter."""

import re
import subprocess

from .base import Skill

SPEAKER = "@DEFAULT_AUDIO_SINK@"
STEP = 15
LOWEST = 25  # Lower than this, the user could not hear the assistant any more.
HIGHEST = 100

VOLUME = re.compile(r"\bvolume\b|\b(louder|quieter)\b")
FULL = re.compile(r"\b(full|maximum)\b")
UP = re.compile(r"\b(up|louder|increase)\b")
DOWN = re.compile(r"\b(down|quieter|decrease|lower)\b")


def get_volume():
    """Return the speaker volume in percent."""
    result = subprocess.run(
        ["wpctl", "get-volume", SPEAKER],
        capture_output=True, text=True, check=True, timeout=5,
    )
    return round(float(result.stdout.split()[1]) * 100)  # "Volume: 0.60"


def set_volume(percent):
    subprocess.run(["wpctl", "set-volume", SPEAKER, f"{percent}%"], check=True, timeout=5)


class VolumeSkill(Skill):
    phrases = ["volume up", "volume down", "full volume"]

    def matches(self, text):
        return bool(VOLUME.search(text))

    def is_complete(self, text):
        return bool(FULL.search(text) or UP.search(text) or DOWN.search(text))

    def handle(self, text):
        now = get_volume()
        if FULL.search(text):
            new = HIGHEST
        elif UP.search(text):
            new = min(now + STEP, HIGHEST)
        elif DOWN.search(text):
            # The buttons on the speaker can go below LOWEST. Never make it louder.
            new = min(now, max(now - STEP, LOWEST))
        else:
            return f"The volume is {now} percent. Say volume up, or volume down."

        if new == now:
            return f"The volume is already {now} percent."
        set_volume(new)
        return f"Volume is now {new} percent."
