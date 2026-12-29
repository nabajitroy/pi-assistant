"""Tells short jokes. Works without internet."""

import random
import re

from .base import Skill

# Add your own jokes here. Short sentences sound best.
JOKES = [
    "Why did the computer go to the doctor? It had a virus.",
    "Why was the computer cold? It left its windows open.",
    "What do you call a bear with no teeth? A gummy bear.",
    "Why did the bicycle fall over? It was two tired.",
    "What do you call cheese that is not yours? Nacho cheese.",
    "Why did the scarecrow win a prize? He was outstanding in his field.",
    "What do you call a sleeping dinosaur? A dino snore.",
    "Why can't you give a balloon to Elsa? Because she will let it go.",
    "What did one wall say to the other wall? I will meet you at the corner.",
    "Why did the math book look sad? It had too many problems.",
    "What do clouds wear under their shorts? Thunder pants.",
    "Why do bees have sticky hair? Because they use honey combs.",
    "What did the ocean say to the beach? Nothing. It just waved.",
    "Why did the tomato turn red? It saw the salad dressing.",
    "What is a robot's favourite snack? Computer chips.",
    "Why did the student eat his homework? The teacher said it was a piece of cake.",
    "How do you make an octopus laugh? With ten tickles.",
    "Why did the cookie go to the nurse? It felt crumby.",
    "What has ears but cannot hear? A field of corn.",
]


class JokeSkill(Skill):
    phrases = ["tell me a joke", "tell me another joke"]

    def __init__(self):
        self._left = []
        self._last = None

    def matches(self, text):
        return bool(re.search(r"\bjokes?\b", text))

    def handle(self, text):
        # Tell every joke once before any joke comes again.
        if not self._left:
            self._left = random.sample(JOKES, len(JOKES))
            if self._left[-1] == self._last:
                self._left.reverse()
        self._last = self._left.pop()
        return self._last
