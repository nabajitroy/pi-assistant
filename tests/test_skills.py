"""Run from the project folder: python3 -m unittest discover tests"""

import logging
import unittest
from unittest.mock import patch

from assistant.router import Router
from assistant.skills.base import Skill
from assistant.skills.weather import find_city_name

FORECAST = {
    "current": {"temperature_2m": 21.4, "weather_code": 3},
    "daily": {
        "weather_code": [3, 61],
        "temperature_2m_max": [25.0, 19.0],
        "temperature_2m_min": [15.0, 12.0],
        "precipitation_probability_max": [10, 80],
    },
}


def fake_web(url, params=None, timeout=10):
    if "ipwho" in url:
        return {"success": True, "city": "Hometown", "latitude": 1, "longitude": 2}
    if "geocoding" in url:
        if params["name"] == "nowhere":
            return {}
        return {"results": [{"name": "Paris", "latitude": 3, "longitude": 4}]}
    return FORECAST


class BrokenSkill(Skill):
    def matches(self, text):
        return True

    def handle(self, text):
        raise OSError("no internet")


class RouterTest(unittest.TestCase):
    def test_picks_the_right_skill(self):
        router = Router()
        cases = {
            "What time is it?": "ClockSkill",
            "What\u2019s the date": "ClockSkill",
            "what is the weather today": "WeatherSkill",
            "will it rain tomorrow": "WeatherSkill",
        }
        for text, expected in cases.items():
            lowered = text.lower().replace("\u2019", "'")
            found = next(s for s in router.skills if s.matches(lowered))
            self.assertEqual(type(found).__name__, expected, text)

    def test_every_phrase_has_a_skill(self):
        router = Router()
        for skill in router.skills:
            self.assertTrue(skill.phrases)
            for phrase in skill.phrases:
                found = next(s for s in router.skills if s.matches(phrase))
                self.assertIs(found, skill, phrase)

    def test_guess(self):
        cases = {
            "what is it": "what time is it",
            "is it": "what time is it",
            "next": "next station",
            "what is": "what is",
            "tell me": "tell me",
            "will it": "will it",
            "what is the date": "what is the date",
            "rain tomorrow": "rain tomorrow",
            "what is the": "what is the",
            "is": "is",
            "open the door": "open the door",
        }
        for heard, expected in cases.items():
            self.assertEqual(Router().guess(heard), expected, heard)

    def test_unknown_question(self):
        self.assertIn("do not know", Router().reply("open the door"))

    def test_broken_skill_does_not_crash(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.assertIn("went wrong", Router([BrokenSkill()]).reply("hi"))


class WeatherTest(unittest.TestCase):
    def test_find_city_name(self):
        cases = {
            "weather in new york": "new york",
            "weather in london tomorrow?": "london",
            "weather for tomorrow in paris please": "paris",
            "what is the weather for today": None,
            "will it rain in the morning": None,
            "weather": None,
        }
        for text, expected in cases.items():
            self.assertEqual(find_city_name(text), expected, text)

    @patch("assistant.skills.weather.config.DEFAULT_CITY", "")
    @patch("assistant.skills.weather.get_json", side_effect=fake_web)
    def test_replies(self, _):
        router = Router()
        self.assertIn("In Hometown it is 21 degrees", router.reply("weather"))
        self.assertIn(
            "Tomorrow in Paris: light rain", router.reply("weather in paris tomorrow")
        )
        self.assertIn("could not find nowhere", router.reply("weather in nowhere"))


if __name__ == "__main__":
    unittest.main()
