import json
import unittest
from unittest.mock import patch

from assistant.music import phone
from assistant.router import Router
from assistant.skills.music import MusicSkill


class FakePhone:
    def __init__(self, status="playing", position=1000):
        self.state = {
            "Status": status, "Position": position,
            "Track": {"Title": {"data": "Jantra"}, "Artist": {"data": "Zubeen Garg"}},
        }
        self.pressed = []

    def find(self):
        return "/player0", self.state

    def press(self, path, button):
        self.pressed.append(button)
        if button in ("Play", "Pause"):
            self.state["Status"] = "playing" if button == "Play" else "paused"


class PhoneTest(unittest.TestCase):
    def setUp(self):
        self.phone = FakePhone()
        for name, new in {
            "assistant.music.phone.find_player": lambda: self.phone.find(),
            "assistant.music.phone.get_objects": dict,
            "assistant.music.phone.press": lambda *args: self.phone.press(*args),
        }.items():
            patcher = patch(name, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.music = MusicSkill()

    def say(self, text):
        """Do what main.py does for one question. Return reply and buttons."""
        self.phone.pressed.clear()
        self.music.pause("question")
        reply = self.music.handle(text) if text else ""
        self.music.resume("question")
        return reply, list(self.phone.pressed)

    def test_song_waits_during_a_question(self):
        self.assertEqual(self.say("")[1], ["Pause", "Play"])

    def test_pause_and_resume(self):
        self.assertEqual(self.say("pause"), ("Music paused.", ["Pause"]))
        self.assertEqual(self.say("")[1], [])  # Another question.
        self.assertEqual(self.say("resume the music"), ("Okay.", ["Play"]))

    def test_next_and_previous(self):
        self.assertEqual(
            self.say("next song"), ("Playing the next song.", ["Pause", "Next", "Play"]))
        self.assertEqual(self.say("previous song")[1], ["Pause", "Previous", "Play"])
        self.phone.state["Position"] = 60000
        self.assertEqual(
            self.say("previous song")[1], ["Pause", "Previous", "Previous", "Play"])

    def test_next_after_pause_plays_again(self):
        self.say("pause")
        self.assertEqual(self.say("next song")[1], ["Next", "Play"])

    def test_stop_and_continue(self):
        self.assertEqual(self.say("stop the music"), ("Music stopped.", ["Pause"]))
        self.assertEqual(self.say("")[1], [])
        self.assertEqual(
            self.say("continue the music"), ("Playing Jantra, by Zubeen Garg.", ["Play"]))

    def test_pause_by_hand_is_respected(self):
        self.say("")
        self.phone.state["Status"] = "paused"
        self.assertEqual(self.say("")[1], [])

    def test_play_by_hand_after_a_spoken_pause(self):
        self.say("pause")
        self.phone.state["Status"] = "playing"
        self.assertEqual(self.say("")[1], ["Pause", "Play"])

    def test_radio_replaces_the_phone(self):
        with (
            patch("assistant.music.radio.is_working", return_value=True),
            patch("assistant.music.player.Player.play"),
        ):
            reply, pressed = self.say("play the radio")
        self.assertIn("Hindi Gold", reply)
        self.assertEqual(pressed, ["Pause"])

    def test_play_music_uses_the_phone_first(self):
        self.phone.state["Status"] = "paused"
        self.assertEqual(
            self.say("play music"), ("Playing Jantra, by Zubeen Garg.", ["Play"]))
        with (
            patch("assistant.music.radio.is_working", return_value=True),
            patch("assistant.music.player.Player.play"),
        ):
            self.assertIn("Hindi Gold", self.say("play hindi songs")[0])
            self.assertIn("Hindi Gold", self.say("play the radio")[0])
            self.phone.find = lambda: None
            self.assertIn("Hindi Gold", self.say("play music")[0])

    def test_phone_leaves_after_a_pause(self):
        self.say("pause")
        self.phone.find = lambda: None
        self.assertIn("cannot reach your phone", self.say("resume the music")[0])

    def test_reconnects_a_stuck_phone(self):
        self.say("pause")
        good, self.phone.find = self.phone.find, lambda: None

        def connect(path):
            self.assertEqual(path, "/phone")
            self.phone.find = good
            return good()

        with (
            patch("assistant.music.phone.find_stuck_phone", return_value="/phone"),
            patch("assistant.music.phone.reconnect", side_effect=connect),
        ):
            self.assertEqual(self.say("resume the music"), ("Okay.", ["Play"]))

    def test_no_phone(self):
        self.phone.find = lambda: None
        self.assertIn("no music", self.say("pause")[0])
        with patch("assistant.config.MUSIC_SERVICE", "phone"), self.assertLogs(level="ERROR"):
            self.assertIn("could not find", self.say("play music")[0])

    def test_words(self):
        router = Router()
        for text in ("pause", "pause the music", "resume the music", "continue the music"):
            self.assertTrue(router.understands(text), text)
        self.assertEqual(phone.song_name({"Track": {"Title": {"data": "\u0917\u093e\u0928\u093e"}}}),
                         "music from your phone")


class FindPlayerTest(unittest.TestCase):
    def test_prefers_the_phone_that_plays(self):
        def state(status):
            return {phone.PLAYER: {"Status": {"type": "s", "data": status}}}

        answer = json.dumps({"data": [{"/a": state("paused"), "/b": state("playing"), "/c": {}}]})
        with patch("assistant.music.phone.subprocess.run") as run:
            run.return_value.stdout = answer
            self.assertEqual(phone.find_player(), ("/b", {"Status": "playing"}))

    def test_stuck_phone_is_not_the_speaker(self):
        def device(connected, *uuids):
            return {phone.DEVICE: {"Connected": {"data": connected}, "UUIDs": {"data": uuids}}}

        for objects, expected in (
            ({"/speaker": device(True), "/phone": device(True, phone.SENDS_MUSIC)}, "/phone"),
            ({"/speaker": device(True), "/phone": device(False, phone.SENDS_MUSIC)}, None),
        ):
            with patch("assistant.music.phone.get_objects", return_value=objects):
                self.assertEqual(phone.find_stuck_phone(), expected)

    def test_no_bluetooth(self):
        with patch("assistant.music.phone.subprocess.run", side_effect=FileNotFoundError):
            self.assertIsNone(phone.find_player())


if __name__ == "__main__":
    unittest.main()
