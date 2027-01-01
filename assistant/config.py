"""Reads settings from the .env file, if there is one."""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass  # Typing mode works without python-dotenv.

PROJECT_FOLDER = Path(__file__).resolve().parent.parent

# Leave empty to find the city from the internet address (IP).
DEFAULT_CITY = os.getenv("DEFAULT_CITY", "").strip()

VOICE_FILE = PROJECT_FOLDER / "models" / "en_US-lessac-low.onnx"

# The folder name of a Vosk model inside models/.
SPEECH_MODEL = os.getenv("SPEECH_MODEL", "").strip() or "vosk-model-small-en-us-0.15"
SPEECH_MODEL_FOLDER = PROJECT_FOLDER / "models" / SPEECH_MODEL

ASSISTANT_NAME = "Atri"
# Say this to wake the assistant: "computer", "atri", or both: "atri,computer".
WAKE_WORD = os.getenv("WAKE_WORD", "").strip().lower() or "computer"
WAKE_WORDS_FILE = PROJECT_FOLDER / "data" / "wake_words.txt"

# More things to be reminded of, by voice.
REMINDERS = [t.strip().lower() for t in os.getenv("REMINDERS", "").split(",") if t.strip()]
REMINDERS_FILE = PROJECT_FOLDER / "data" / "reminders.json"

# The key for the cloud AI. Without it, the Pi only knows its own skills.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
# Names that are hard to spell. They help the cloud AI to hear them right.
SPEECH_NAMES = [n.strip() for n in os.getenv("SPEECH_NAMES", "").split(",") if n.strip()]

# Where "play music" gets its music. The names are in assistant/music/__init__.py.
MUSIC_SERVICE = os.getenv("MUSIC_SERVICE", "").strip().lower() or "radio"
