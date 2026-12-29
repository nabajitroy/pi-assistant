import unittest
from unittest.mock import patch

from assistant.router import Router
from assistant.skills.news import INDIA, WORLD, make_speakable
from assistant.web import get_feed_titles

FEED = b"""<?xml version="1.0"?><rss><channel><title>BBC</title>
<item><title><![CDATA[One & two]]></title></item>
<item><title> </title></item><item><title>Three</title></item>
</channel></rss>"""


class NewsTest(unittest.TestCase):
    def test_feed_titles(self):
        with patch("assistant.web.get_bytes", return_value=FEED):
            self.assertEqual(get_feed_titles("x"), ["One & two", "Three"])

    def test_make_speakable(self):
        cases = {
            "Can AI help?": "Can AI help?",
            "'Big win' for India's team": "Big win for India's team.",
            "\u2018Big win\u2019 for India\u2019s team": "Big win for India's team.",
        }
        for title, expected in cases.items():
            self.assertEqual(make_speakable(title), expected)

    def test_india_and_world(self):
        with patch("assistant.skills.news.get_feed_titles") as get:
            get.return_value = ["One", "Two", "Three", "Four"]
            reply = Router().reply("what is the news")
            self.assertEqual(reply, "Here is the India news from the BBC. One. Two. Three.")
            get.assert_called_with(INDIA)
            self.assertIn("world news", Router().reply("world news"))
            get.assert_called_with(WORLD)
            get.return_value = []
            self.assertIn("could not find", Router().reply("world news"))


if __name__ == "__main__":
    unittest.main()
