"""Removes steady background noise, such as hiss and USB whistle."""

import numpy as np

RATE = 16000
FRAME = 512
HOP = 128
GAIN = 2.5  # The mic is quiet, so make the voice louder.
FLOOR = 0.12  # Keep a little noise. Removing all of it hurts the voice.
HISTORY_FRAMES = 6 * RATE // HOP  # The noise is learned from the last 6 seconds.
QUIET_SHARE = 30  # The quietest 30 percent of the frames count as noise.


class NoiseCleaner:
    """Cleans 16-bit mono sound, piece by piece.

    What it learns about the noise is kept between recordings.
    loudness tells how loud the last piece was. 1 is about the same as the noise.
    """

    def __init__(self):
        self._window = np.hanning(FRAME)
        self._overlap = (self._window**2).sum() / HOP
        frequencies = np.fft.rfftfreq(FRAME, 1 / RATE)
        self._low = frequencies < 90
        self._voice = (frequencies >= 150) & (frequencies <= 1000)
        self._history = np.empty((0, FRAME // 2 + 1))
        self.start()

    def start(self):
        """Call this before each new recording."""
        self.loudness = 0.0
        self._input = np.zeros(0)
        self._tail = np.zeros(FRAME)
        self._previous = np.ones(FRAME // 2 + 1)

    def clean(self, chunk):
        """Return the cleaned sound. It comes out slightly later than it goes in."""
        sound = np.frombuffer(chunk, dtype=np.int16).astype(float)
        self._input = np.concatenate([self._input, sound])
        count = (len(self._input) - FRAME) // HOP + 1
        if count <= 0:
            return b""

        starts = np.arange(count) * HOP
        frames = self._input[starts[:, None] + np.arange(FRAME)] * self._window
        self._input = self._input[count * HOP :]
        spectrum = np.fft.rfft(frames, axis=1)
        power = np.abs(spectrum) ** 2
        noise = self._learn(power)
        self.loudness = float(
            power[:, self._voice].sum(axis=1).mean() / noise[self._voice].sum()
        )

        smooth = power.copy()
        smooth[:, 1:-1] = (power[:, :-2] + power[:, 1:-1] + power[:, 2:]) / 3
        ratio = smooth / noise
        output = np.concatenate([self._tail, np.zeros(count * HOP)])
        for i in range(count):
            signal = 0.9 * self._previous + 0.1 * np.maximum(ratio[i] - 1, 0)
            gain = np.maximum(signal / (1 + signal), FLOOR)
            self._previous = gain**2 * ratio[i]
            spectrum[i] *= np.where(self._low, 0, gain)
        for start, frame in zip(starts, np.fft.irfft(spectrum, n=FRAME, axis=1)):
            output[start : start + FRAME] += frame * self._window
        self._tail = output[count * HOP :]

        done = output[: count * HOP] * GAIN / self._overlap
        return np.clip(done, -32768, 32767).astype(np.int16).tobytes()

    def _learn(self, power):
        self._history = np.concatenate([self._history, power])[-HISTORY_FRAMES:]
        loudness = self._history.sum(axis=1)
        quiet = self._history[loudness <= np.percentile(loudness, QUIET_SHARE)]
        return quiet.mean(axis=0) + 1e-6
