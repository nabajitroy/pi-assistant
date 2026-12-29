"""Reads the newest BBC headlines."""

import re

from ..web import get_feed_titles
from .base import Skill

INDIA = "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml"
WORLD = "https://feeds.bbci.co.uk/news/world/rss.xml"
HOW_MANY = 3


def make_speakable(title):
    """Clean a headline, so it sounds right out loud."""
    title = title.replace("\u2018", "'").replace("\u2019", "'")
    # Remove quote marks, but keep the one in words like "India's".
    title = re.sub(r"[\"\u201c\u201d]|(?<!\w)'|'(?!\w)", "", title)
    title = " ".join(title.split())
    return title if title.endswith((".", "!", "?")) else f"{title}."


class NewsSkill(Skill):
    phrases = ["what is the news", "tell me the news", "world news"]

    def matches(self, text):
        return bool(re.search(r"\b(news|headlines?)\b", text))

    def handle(self, text):
        world = "world" in text
        titles = get_feed_titles(WORLD if world else INDIA)[:HOW_MANY]
        if not titles:
            return "Sorry, I could not find any news."
        start = f"Here is the {'world' if world else 'India'} news from the BBC."
        return " ".join([start, *map(make_speakable, titles)])
