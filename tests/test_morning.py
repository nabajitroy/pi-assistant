import unittest

from assistant.router import Router
from assistant.skills.base import Skill
from assistant.skills.morning import QUESTIONS, MorningSkill


class FakeSkill(Skill):
    def __init__(self, question, works=True):
        self.question, self.works = question, works

    def matches(self, text):
        return text == self.question

    def handle(self, text):
        if not self.works:
            raise OSError("no internet")
        return f"Answer {QUESTIONS.index(text)}."


class MorningTest(unittest.TestCase):
    def say(self, broken=()):
        others = [FakeSkill(q, q not in broken) for q in QUESTIONS]
        return Router([*others, MorningSkill()]).reply("good morning")

    def test_all_answers_in_order(self):
        self.assertEqual(self.say(), "Good morning. Answer 0. Answer 1. Answer 2.")

    def test_one_problem_does_not_stop_the_rest(self):
        with self.assertLogs(level="ERROR"):
            reply = self.say(broken=[QUESTIONS[1]])
        self.assertTrue(reply.startswith("Good morning. Answer 0. Answer 2. Sorry"))

    def test_real_skills_know_the_questions(self):
        router = Router()
        for question in QUESTIONS:
            self.assertTrue(router.understands(question), question)
        self.assertEqual(router.guess("morning"), "good morning")


if __name__ == "__main__":
    unittest.main()
