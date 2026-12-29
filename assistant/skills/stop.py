"""Stops the music when the user only says "stop".

While the Pi talks, "computer stop" stops the voice. main.py does that.
"""

from .base import Skill


class StopSkill(Skill):
    phrases = ["stop"]

    def matches(self, text):
        return text == "stop"

    def handle(self, text):
        return self.ask("stop the music")
