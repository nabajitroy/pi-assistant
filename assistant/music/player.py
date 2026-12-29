"""Plays one sound address at a time with ffplay."""

import atexit
import signal
import subprocess
import threading
import time

# Percent of the speaker volume. If the music is loud, the Pi cannot hear you.
MUSIC_VOLUME = 35


def start_process(url):
    return subprocess.Popen(
        ["ffplay", "-nodisp", "-vn", "-autoexit", "-loglevel", "error",
         "-volume", str(MUSIC_VOLUME),
         "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "10",
         url],
        stdin=subprocess.DEVNULL,
    )


class Player:
    """on_end(seconds) is called when a sound ends by itself."""

    def __init__(self, on_end):
        self._on_end = on_end
        self._lock = threading.RLock()
        self._process = None
        self._waiting = None  # An address to start on resume().
        self._paused = False
        atexit.register(self.stop)

    def play(self, url):
        with self._lock:
            self.stop()
            if self._paused:
                self._waiting = url
            else:
                self._start(url)

    def stop(self):
        with self._lock:
            self._waiting = None
            process, self._process = self._process, None
            if process:
                process.kill()
                process.wait()

    def pause(self):
        with self._lock:
            self._paused = True
            if self._process:
                self._process.send_signal(signal.SIGSTOP)  # Freeze it.

    def resume(self):
        with self._lock:
            self._paused = False
            if self._process:
                self._process.send_signal(signal.SIGCONT)
            elif self._waiting:
                url, self._waiting = self._waiting, None
                self._start(url)

    def _start(self, url):
        process = self._process = start_process(url)
        threading.Thread(target=self._watch, args=(process,), daemon=True).start()

    def _watch(self, process):
        started = time.monotonic()
        process.wait()
        with self._lock:
            if self._process is not process:
                return  # We stopped it ourselves.
            self._process = None
        self._on_end(time.monotonic() - started)
