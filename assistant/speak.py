"""Turns text into speech with Piper and plays it."""

import io
import queue
import re
import subprocess
import threading
import wave
from functools import lru_cache

from . import config

# A short silence first. The Bluetooth speaker cut up to 0.5 seconds in tests.
LEAD_SILENCE_SECONDS = 0.8


def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def play_wav(data):
    """Play WAV data on the default speaker."""
    subprocess.run(["pw-play", "-"], input=data, check=True, timeout=60)


class Speaker:
    """Loads the voice once. Loading is slow, so keep one Speaker."""

    def __init__(self, voice=None, play=play_wav):
        self._voice = voice or self._load_voice()
        self._play = play
        self._lock = threading.Lock()  # Only one voice at a time.
        # Remember recent sentences, so repeated replies play at once.
        self._make_audio = lru_cache(maxsize=32)(self._make_audio)

    def prepare(self, text):
        """Make the sound now, so say() can play it at once later."""
        for sentence in split_sentences(text):
            self._make_audio(sentence)

    def say(self, text):
        """Speak the text. Makes the next sentence while one is playing."""
        with self._lock:
            self._say(text)

    def _say(self, text):
        ready = queue.Queue()
        worker = threading.Thread(
            target=self._make_all, args=(split_sentences(text), ready), daemon=True
        )
        worker.start()
        first = True
        while (item := ready.get()) is not None:
            if isinstance(item, Exception):
                raise item
            self._play(self._to_wav(*item, silence=first))
            first = False

    def _make_all(self, sentences, ready):
        try:
            for sentence in sentences:
                ready.put(self._make_audio(sentence))
            ready.put(None)
        except Exception as error:
            ready.put(error)

    def _make_audio(self, sentence):
        """Return (sample rate, 16-bit mono sound)."""
        chunks = list(self._voice.synthesize(sentence))
        if not chunks:
            return 16000, b""
        return chunks[0].sample_rate, b"".join(c.audio_int16_bytes for c in chunks)

    @staticmethod
    def _to_wav(rate, sound, silence):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            if silence:
                wav.writeframes(bytes(2 * int(rate * LEAD_SILENCE_SECONDS)))
            wav.writeframes(sound)
        return buffer.getvalue()

    @staticmethod
    def _load_voice():
        # Imported here, so typing mode works without Piper.
        from piper import PiperVoice

        return PiperVoice.load(str(config.VOICE_FILE))
