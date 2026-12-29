import unittest

from assistant.router import Router
from assistant.skills.jokes import JOKES


class JokesTest(unittest.TestCase):
    def test_no_joke_repeats_until_all_are_told(self):
        router = Router()
        told = [router.reply("tell me a joke") for _ in range(len(JOKES) * 3)]
        for start in range(0, len(told), len(JOKES)):
            self.assertEqual(set(told[start : start + len(JOKES)]), set(JOKES))
        for one, two in zip(told, told[1:]):
            self.assertNotEqual(one, two)


if __name__ == "__main__":
    unittest.main()
