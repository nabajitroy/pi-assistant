"""Turns text into speech with Piper and plays it."""

import io
import queue
import re
import subprocess
import threading
import time
import wave
from functools import lru_cache

from . import config

# A short silence first. The Bluetooth speaker cut up to 0.5 seconds in tests.
LEAD_SILENCE_SECONDS = 0.8
# After a pause, repeat a little, so no word is lost.
REPEAT_SECONDS = 0.5


def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def start_player():
    """Start a program that plays the WAV data it gets, on the default speaker."""
    return subprocess.Popen(["pw-play", "-"], stdin=subprocess.PIPE)


class Speech:
    """One text that is being said."""

    def __init__(self):
        self.ready = queue.Queue()  # Finished sentences. None is the end.
        self.player = None
        self.stopped = False
        self.go_on = threading.Event()  # Not set while the speech is paused.
        self.go_on.set()


class Speaker:
    """Loads the voice once. Loading is slow, so keep one Speaker."""

    def __init__(self, voice=None, start_player=start_player):
        self._voice = voice or self._load_voice()
        self._start_player = start_player
        self._lock = threading.Lock()  # Only one voice at a time.
        self._voice_lock = threading.Lock()  # Piper makes one sentence at a time.
        self._stop_lock = threading.Lock()
        self._speech = None  # What is being said now.
        # Remember recent sentences, so repeated replies play at once.
        self._make_audio = lru_cache(maxsize=32)(self._make_audio)

    def prepare(self, text):
        """Make the sound now, so say() can play it at once later."""
        for sentence in split_sentences(text):
            with self._voice_lock:
                self._make_audio(sentence)

    def say(self, text):
        """Speak the text. Makes the next sentence while one is playing."""
        with self._lock:
            speech = self._speech = Speech()
            try:
                self._say(text, speech)
            finally:
                self._speech = None

    def stop(self):
        """Stop talking now. Return False if the Pi was not talking."""
        speech = self._speech
        if not speech:
            return False
        with self._stop_lock:
            speech.stopped = True
            if speech.player:
                speech.player.kill()
        speech.go_on.set()
        speech.ready.put(None)  # Do not wait for the next sentence.
        return True

    def pause(self):
        """Be quiet until resume() or stop()."""
        speech = self._speech
        if speech:
            with self._stop_lock:
                speech.go_on.clear()
                if speech.player:
                    speech.player.kill()

    def resume(self):
        speech = self._speech
        if speech:
            speech.go_on.set()

    def _say(self, text, speech):
        worker = threading.Thread(
            target=self._make_all, args=(split_sentences(text), speech), daemon=True
        )
        worker.start()
        first = True
        while (item := speech.ready.get()) is not None and not speech.stopped:
            if isinstance(item, Exception):
                raise item
            rate, sound = item
            if first:
                sound = bytes(2 * int(rate * LEAD_SILENCE_SECONDS)) + sound
            self._play(rate, sound, speech)
            first = False

    def _play(self, rate, sound, speech):
        """Play the sound. After a pause, go on where it was."""
        while sound:
            speech.go_on.wait()
            with self._stop_lock:
                if speech.stopped:
                    return
                if not speech.go_on.is_set():
                    continue
                player = speech.player = self._start_player()
            started = time.monotonic()
            try:
                player.communicate(self._to_wav(rate, sound), timeout=60)
            except subprocess.TimeoutExpired:
                player.kill()
                player.wait()
                raise
            if not player.returncode:
                return
            if speech.stopped:
                return
            if player.returncode > 0:
                raise RuntimeError("Could not play the sound. Is the speaker on?")
            # A pause killed the player.
            played = max(0, time.monotonic() - started - REPEAT_SECONDS)
            sound = sound[2 * int(rate * played) :]

    def _make_all(self, sentences, speech):
        try:
            for sentence in sentences:
                if speech.stopped:
                    return
                with self._voice_lock:
                    sound = self._make_audio(sentence)
                speech.ready.put(sound)
            speech.ready.put(None)
        except Exception as error:
            speech.ready.put(error)

    def _make_audio(self, sentence):
        """Return (sample rate, 16-bit mono sound)."""
        chunks = list(self._voice.synthesize(sentence))
        if not chunks:
            return 16000, b""
        return chunks[0].sample_rate, b"".join(c.audio_int16_bytes for c in chunks)

    @staticmethod
    def _to_wav(rate, sound):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(sound)
        return buffer.getvalue()

    @staticmethod
    def _load_voice():
        # Imported here, so typing mode works without Piper.
        from piper import PiperVoice

        return PiperVoice.load(str(config.VOICE_FILE))
