"""Music from a phone that is connected to the Pi with Bluetooth.

The user picks the songs in any app on the phone, such as Amazon Music. The
sound comes by itself. This file only presses the buttons: play, pause, next.
"""

import json
import logging
import subprocess
import time

from .base import MusicError, MusicService

log = logging.getLogger(__name__)
PLAYER = "org.bluez.MediaPlayer1"
DEVICE = "org.bluez.Device1"
SENDS_MUSIC = "0000110a-0000-1000-8000-00805f9b34fb"  # Phones have this, speakers do not.
BUSCTL = ["busctl", "--system", "--timeout=3"]
# Later in a song than this, "previous" on a phone only starts it again.
RESTART_MS = 3000


def get_objects():
    """Return everything Bluetooth knows, or {} without Bluetooth."""
    try:
        result = subprocess.run(
            [*BUSCTL, "--json=short", "call", "org.bluez", "/",
             "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"],
            capture_output=True, encoding="utf-8", check=True, timeout=5,
        )
        return json.loads(result.stdout)["data"][0]
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def find_player():
    """Return the address and the state of the phone's player, or None."""
    players = [
        (path, {name: value["data"] for name, value in parts[PLAYER].items()})
        for path, parts in get_objects().items() if PLAYER in parts
    ]
    # With two phones, use the one that plays.
    return max(players, key=lambda p: p[1].get("Status") == "playing", default=None)


def find_stuck_phone():
    """Return a phone that is connected, but has lost its music link, or None."""
    for path, parts in get_objects().items():
        state = {name: value["data"] for name, value in parts.get(DEVICE, {}).items()}
        if state.get("Connected") and SENDS_MUSIC in state.get("UUIDs", []):
            return path
    return None


def reconnect(path):
    """Connect the phone again. Return its player, or None. Takes some seconds."""
    log.warning("The phone lost its music link. Connecting it again.")
    call = ["busctl", "--system", "--timeout=15", "call", "org.bluez", path, DEVICE]
    try:
        subprocess.run([*call, "Disconnect"], capture_output=True, check=True, timeout=20)
        time.sleep(2)
        subprocess.run([*call, "Connect"], capture_output=True, check=True, timeout=20)
    except (OSError, subprocess.SubprocessError) as error:
        log.error("Could not connect the phone again: %s", error)
        return None
    for _ in range(10):  # The player comes a moment later.
        if player := find_player():
            return player
        time.sleep(0.5)
    return None


def find_or_reconnect():
    player = find_player()
    if not player and (path := find_stuck_phone()):
        player = reconnect(path)
    return player


def press(path, button):
    """Press Play, Pause, Next, or Previous on the phone."""
    try:
        subprocess.run(
            [*BUSCTL, "call", "org.bluez", path, PLAYER, button],
            capture_output=True, check=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError) as error:
        # The phone may have left. That must not stop the assistant.
        log.error("The phone did not accept %s: %s", button, error)


def song_name(state):
    track = {name: value["data"] for name, value in state.get("Track", {}).items()}
    title, artist = track.get("Title", ""), track.get("Artist", "")
    if not title or not title.isascii():
        return "music from your phone"  # The voice only knows English letters.
    return f"{title}, by {artist}" if artist and artist.isascii() else title


class PhoneService(MusicService):
    def __init__(self):
        self._on = False
        self._paused = False
        self._buttons = []  # To press on resume().

    @property
    def is_on(self):
        return self._on

    def notice(self):
        """Look at the phone, because the user may also use it by hand.

        Return True if it plays now.
        """
        found = find_player()
        playing = found is not None and found[1].get("Status") == "playing"
        if playing:
            self._on, self._paused = True, False
        elif not self._paused:
            self._on = False
        return playing

    def is_connected(self):
        return find_or_reconnect() is not None

    def play(self, style=None):
        _, state = self._find()
        self._start([])
        return song_name(state)

    def next(self):
        self._find()
        self._start(["Next"])
        return "the next song"

    def previous(self):
        _, state = self._find()
        presses = 2 if state.get("Position", 0) > RESTART_MS else 1
        self._start(["Previous"] * presses)
        return "the previous song"

    def stop(self):
        if self._on and not self._paused:
            self._press(["Pause"])
        self._on = False
        self._buttons = []

    def pause(self):
        if self._on and not self._paused:
            self._press(["Pause"])
        self._paused = True

    def resume(self):
        was_paused, self._paused = self._paused, False
        if self._on and was_paused:
            buttons, self._buttons = self._buttons, []
            self._press([*buttons, "Play"])

    def _find(self):
        found = find_or_reconnect()
        if not found:
            raise MusicError("no phone is connected")
        return found

    def _start(self, buttons):
        self._on = True
        if self._paused:
            self._buttons = buttons
        else:
            self._press([*buttons, "Play"])

    def _press(self, buttons):
        found = find_player()  # The address changes when the phone comes back.
        if found:
            for button in buttons:
                press(found[0], button)
