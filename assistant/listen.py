"""Records the mic and turns speech into text with Vosk."""

import json
import re
import subprocess
from collections import deque

from . import config

RATE = 16000
CHUNK_BYTES = RATE // 5 * 2  # 0.2 seconds of 16-bit mono sound
# Vosk is heavy work, so it only runs while the sound is louder than the noise.
SPEECH_LOUDNESS = 3.0
CHUNKS_BEFORE = 3  # Also use the 0.6 seconds before the loud part.
CHUNKS_AFTER = 6  # Stop after 1.2 quiet seconds.
MORE_CHUNKS = 25  # Wait 5 more seconds when a sentence sounds unfinished.
MOST_CHUNKS = 40  # Wait longer while somebody is speaking, but 8 seconds at most.
ENOUGH_CHUNKS = 5  # Wait only 1 more second when the text could be enough.
MAX_SOUND = 15 * RATE * 2  # Never keep more than 15 seconds of one question.
SPEECH_CHUNKS = 4  # This much new sound (0.8 seconds) is speech, not a short noise.
UNKNOWN = "[unk]"  # Vosk writes this for speech that is not in the phrase list.


def open_mic():
    """Start recording from the default mic. The sound comes out of stdout."""
    return subprocess.Popen(
        ["pw-record", "--raw", "--rate", str(RATE), "--channels", "1",
         "--format", "s16", "-"],
        stdout=subprocess.PIPE,
    )


class Listener:
    """Loads the speech model once. Loading is slow, so keep one Listener.

    phrases is a list of things the user may say. Vosk then guesses much less.
    Leave it empty to allow any words.
    """

    def __init__(self, phrases=(), new_recognizer=None, open_mic=open_mic, cleaner=None):
        self._new_recognizer = new_recognizer or self._load_model(phrases)
        self._open_mic = open_mic
        self._cleaner = cleaner or self._load_cleaner()
        self._fed = 0
        self._forget()

    def learn_noise(self, seconds=2):
        """Listen to the quiet room, to learn what the noise is like."""
        for _ in self._record(seconds):
            pass

    def listen(
        self, max_seconds=10, on_ready=None, skip_while=None, is_complete=None,
        is_enough=None,
    ):
        """Record until the speaker pauses. Return the text, or "" if none.

        max_seconds=None waits until somebody speaks.
        on_ready is called when the mic is really recording.
        skip_while: sound is thrown away as long as this returns True. Use it to
        open the mic early, while the Pi is still talking.
        is_complete gets the text so far. If it returns False, the Pi waits a
        little longer, because people pause in the middle of a sentence.
        is_enough also gets the text. If it returns True, the Pi waits only a moment
        for more words.
        Afterwards, self.sound is the speech, and self.raw is its text with [unk]
        for the words that Vosk does not know. self.spoke_again is True if somebody
        went on talking after the first words, also if Vosk wrote nothing.
        """
        recognizer = self._new_recognizer()
        heard = ""
        self._fed = 0  # How many bytes Vosk got.
        self._forget()
        again = 0
        waited = quiet = 0
        active = False  # True while somebody may be speaking.
        before = deque(maxlen=CHUNKS_BEFORE)
        for sound in self._record(max_seconds, on_ready, skip_while):
            text, ended = "", False
            noted = len(self.raw)
            if self._cleaner.loudness >= SPEECH_LOUDNESS:
                quiet = 0
                if not active:
                    active = True
                    sound = b"".join([*before, sound])
                    before.clear()
            else:
                quiet += 1
            if active:
                self.sound += sound
                self._fed += len(sound)
                # True means Vosk heard a pause after some speech.
                if recognizer.AcceptWaveform(sound):
                    ended = True
                    text = self._note(recognizer.Result())
                if quiet >= CHUNKS_AFTER:
                    active, ended = False, True
                    text = f"{text} {self._note(recognizer.FinalResult())}".strip()
            else:
                before.append(sound)

            if text:
                heard = f"{heard} {text}".strip()
                waited = 0
                if is_complete is None or is_complete(heard):
                    return heard
            elif heard:
                speaking = active and quiet == 0
                again += speaking
                self.spoke_again = again >= SPEECH_CHUNKS
                # Words that Vosk does not know are also words.
                more_words = len(self.raw) > noted or (is_enough and speaking)
                waited = 0 if more_words else waited + 1
                more = ENOUGH_CHUNKS if is_enough and is_enough(heard) else MORE_CHUNKS
                if waited >= (MOST_CHUNKS if speaking else more) or len(self.sound) > MAX_SOUND:
                    break
            elif ended:
                self._forget()  # Nothing useful.
        if active:
            heard = f"{heard} {self._note(recognizer.FinalResult())}".strip()
        return heard

    def _forget(self):
        self.raw, self.sound = "", bytearray()
        self.spoke_again = False
        self._start = self._fed  # Where self.sound starts.

    def _note(self, result):
        text, words = json.loads(result)["text"], json.loads(result).get("result", [])
        known = next((w for w in words if w["word"] != UNKNOWN), None)
        if not self.raw and known and text.startswith(UNKNOWN):
            # Cut what was said before the first known word. It may be private.
            place = max(self._start, int(known["start"] * RATE) * 2)
            del self.sound[: place - self._start]
            self._start = place
            text = re.sub(rf"^(?:{re.escape(UNKNOWN)}\s*)+", "", text)
        self.raw = f"{self.raw} {text}".strip()
        return self._read(result)

    def spot(self, words, own_words):
        """Listen while the Pi talks. Give the word that is heard, or None.

        It gives one answer for each 0.2 seconds, without an end.
        own_words is what the Pi is saying. Vosk must know these words too, or
        it takes them for the words we look for.
        """
        recognizer = self._new_recognizer([*words, *own_words])
        mic = self._open_mic()
        try:
            while chunk := mic.stdout.read(CHUNK_BYTES):
                # Do not wait for a pause, because the Pi's voice hides pauses.
                if recognizer.AcceptWaveform(chunk):
                    text = self._read(recognizer.Result())
                else:
                    text = self._read(recognizer.PartialResult(), "partial")
                word = next((w for w in words if f" {w} " in f" {text} "), None)
                if word:
                    recognizer.Reset()  # Do not find the same word again.
                yield word
            raise RuntimeError("The mic stopped. Is it plugged in?")
        finally:
            self._close(mic)

    def _record(self, max_seconds, on_ready=None, skip_while=None):
        """Give the cleaned sound, piece by piece."""
        self._cleaner.start()
        mic = self._open_mic()
        try:
            heard = 0
            while max_seconds is None or heard < max_seconds * RATE * 2:
                chunk = mic.stdout.read(CHUNK_BYTES)
                if not chunk:
                    raise RuntimeError("The mic stopped. Is it plugged in?")
                if heard == 0 and skip_while and skip_while():
                    continue
                if heard == 0 and on_ready:
                    on_ready()
                heard += len(chunk)
                yield self._cleaner.clean(chunk)
        finally:
            self._close(mic)

    @staticmethod
    def _close(mic):
        # Not terminate(): pw-record can hang on it when sound is still unread.
        mic.kill()
        mic.wait()
        mic.stdout.close()

    @staticmethod
    def _read(result, key="text"):
        words = json.loads(result)[key].split()
        return " ".join(word for word in words if word != UNKNOWN)

    @staticmethod
    def _load_cleaner():
        from .noise import NoiseCleaner

        return NoiseCleaner()

    @staticmethod
    def _load_model(phrases):
        # Imported here, so typing mode works without Vosk.
        from vosk import KaldiRecognizer, Model, SetLogLevel

        SetLogLevel(-1)
        model = Model(str(config.SPEECH_MODEL_FOLDER))

        def new_recognizer(phrases=phrases):
            if not phrases:
                return KaldiRecognizer(model, RATE)
            recognizer = KaldiRecognizer(model, RATE, json.dumps([*phrases, UNKNOWN]))
            recognizer.SetWords(True)  # Also tell when each word was said.
            return recognizer

        return new_recognizer
