"""Gives the weather for today or tomorrow."""

import re

from .. import config
from ..web import get_json
from .base import Skill

KEYWORDS = re.compile(
    r"\b(weather|forecast|temperature|rain|raining|umbrella|snow|snowing)\b"
)
# Words about time or manners. Removed before looking for a city name.
EXTRA_WORDS = re.compile(
    r"\b(?:(?:for|in|at|on)\s+)?(?:the\s+)?"
    r"(?:right now|now|today|tonight|tomorrow|morning|afternoon|evening|night|please)\b"
)
CITY = re.compile(r"\b(?:in|for|at)\s+(.+)$")

# Cities the Pi can understand by voice, such as ["london"]. Typing works for any
# city. Each city makes mistakes more likely: "date" was heard as "delhi".
CITIES = []

# Weather codes used by Open-Meteo.
CONDITIONS = {
    0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy",
    45: "fog", 48: "icy fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle",
    56: "freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "freezing rain",
    71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
    80: "light showers", 81: "showers", 82: "heavy showers",
    85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorms", 96: "thunderstorms with hail",
    99: "thunderstorms with hail",
}


def find_city_name(text):
    """Return the city in the question, or None."""
    text = " ".join(EXTRA_WORDS.sub(" ", text).split())
    match = CITY.search(text.strip(" ?.!,"))
    return match.group(1).strip() if match else None


class WeatherSkill(Skill):
    phrases = [
        "what is the weather", "what is the weather today",
        "what is the weather tomorrow", "weather today", "weather tomorrow",
        "will it rain today", "will it rain tomorrow",
        "what is the temperature", "do i need an umbrella",
        *(f"what is the weather in {city}" for city in CITIES),
        *(f"will it rain in {city} tomorrow" for city in CITIES),
    ]

    def __init__(self):
        self._home = None

    def matches(self, text):
        return bool(KEYWORDS.search(text))

    def handle(self, text):
        city = find_city_name(text)
        place = self._look_up(city) if city else self._get_home()
        if place is None:
            if city:
                return f"Sorry, I could not find {city}."
            return "Sorry, I could not find your location."

        name, latitude, longitude = place
        data = get_json(
            "https://api.open-meteo.com/v1/forecast",
            {
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 2,
            },
        )
        return self._describe(name, data, tomorrow="tomorrow" in text)

    def _get_home(self):
        """Find the home city once, then remember it until restart."""
        if self._home is None:
            if config.DEFAULT_CITY:
                self._home = self._look_up(config.DEFAULT_CITY)
            else:
                self._home = self._locate_by_ip()
        return self._home

    @staticmethod
    def _locate_by_ip():
        data = get_json("https://ipwho.is/")
        if not data.get("success"):
            return None
        return data["city"], data["latitude"], data["longitude"]

    @staticmethod
    def _look_up(city):
        data = get_json(
            "https://geocoding-api.open-meteo.com/v1/search",
            {"name": city, "count": 1},
        )
        results = data.get("results")
        if not results:
            return None
        return results[0]["name"], results[0]["latitude"], results[0]["longitude"]

    @staticmethod
    def _describe(name, data, tomorrow):
        daily = data["daily"]
        day = 1 if tomorrow else 0
        high = round(daily["temperature_2m_max"][day])
        low = round(daily["temperature_2m_min"][day])
        rain = daily["precipitation_probability_max"][day]

        if tomorrow:
            sky = CONDITIONS.get(daily["weather_code"][day], "mixed weather")
            reply = f"Tomorrow in {name}: {sky}."
        else:
            now = data["current"]
            sky = CONDITIONS.get(now["weather_code"], "mixed weather")
            degrees = round(now["temperature_2m"])
            reply = f"In {name} it is {degrees} degrees now, {sky}."

        reply += f" High of {high}, low of {low}."
        if rain is not None:
            reply += f" Chance of rain is {rain} percent."
        return reply
