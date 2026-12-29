import unittest
from unittest.mock import patch

from assistant.router import Router


class VolumeTest(unittest.TestCase):
    def ask(self, text, now):
        with (
            patch("assistant.skills.volume.get_volume", return_value=now),
            patch("assistant.skills.volume.set_volume") as set_volume,
        ):
            reply = Router().reply(text)
        new = set_volume.call_args.args[0] if set_volume.called else None
        return new, reply

    def test_changes(self):
        cases = [
            ("volume up", 60, 75),
            ("volume up", 95, 100),
            ("volume down", 60, 45),
            ("volume down", 30, 25),
            ("full volume", 60, 100),
            ("make it louder", 60, 75),
            ("volume up", 100, None),
            ("volume down", 25, None),
            ("volume down", 20, None),
            ("volume up", 20, 35),
            ("volume", 60, None),
        ]
        for text, now, expected in cases:
            new, reply = self.ask(text, now)
            self.assertEqual(new, expected, (text, now))
            self.assertIn(f"{expected or now} percent", reply)

    def test_volume_alone_is_not_complete(self):
        self.assertFalse(Router().understands("volume"))
        self.assertTrue(Router().understands("volume down"))


if __name__ == "__main__":
    unittest.main()
