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
# Say this to wake the assistant: "computer" or "atri".
WAKE_WORD = os.getenv("WAKE_WORD", "").strip().lower() or "computer"
WAKE_WORDS_FILE = PROJECT_FOLDER / "data" / "wake_words.txt"

# Where "play music" gets its music. The names are in assistant/music/__init__.py.
MUSIC_SERVICE = os.getenv("MUSIC_SERVICE", "").strip().lower() or "radio"
