import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from assistant.main import NOT_HEARD, make_wake_reader
from assistant.router import Router
from assistant.services import AIError
from assistant.services.openai import client
from assistant.services.openai.__main__ import remove_copies, save_key
from assistant.services.openai.chat import FORGET_SECONDS, Chat, read_answer
from assistant.services.openai.speech import transcribe
from assistant.think import load_ai
from assistant.wake import WakeWord

no_phone = patch("assistant.music.phone.get_objects", return_value={})
setUpModule = no_phone.start
tearDownModule = no_phone.stop


def message(text, **more):
    content = [{"type": "output_text", "text": text}]
    return {"status": "completed", "output": [{"type": "message", "content": content}]} | more


class ClientTest(unittest.TestCase):
    def setUp(self):
        client._used.update(day=None, count=0)
        for name, new in {
            "assistant.config.OPENAI_API_KEY": "sk-test",
            "assistant.services.openai.client.urllib.request.urlopen": self.open,
        }.items():
            patcher = patch(name, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.answer = {}

    def open(self, request, timeout):
        self.request = request
        if isinstance(self.answer, Exception):
            raise self.answer
        return io.BytesIO(json.dumps(self.answer).encode())

    def fail(self, status, **error):
        body = io.BytesIO(json.dumps({"error": error}).encode())
        self.answer = urllib.error.HTTPError("url", status, "", {}, body)
        with self.assertRaises(AIError) as caught, self.assertLogs(level="ERROR") as logs:
            client.post("responses", b"{}")
        self.assertNotIn("sk-", str(logs.output))
        return str(caught.exception)

    def test_problems_are_explained(self):
        self.assertIn("key does not work", self.fail(401, message="Incorrect: sk-te***"))
        for code in ("credit_balance_exhausted", "project_spend_limit_exceeded"):
            self.assertIn("no credit", self.fail(429, code=code))
        self.assertIn("no credit", self.fail(429, type="insufficient_quota", code=None))
        self.assertIn("busy", self.fail(429, code="rate_limit_exceeded"))
        self.assertIn("busy", self.fail(503))
        self.answer = OSError("no internet")
        with self.assertRaisesRegex(AIError, "cannot reach"), self.assertLogs(level="ERROR"):
            client.post("responses", b"{}")

    def test_daily_limit(self):
        with patch.object(client, "MAX_REQUESTS_A_DAY", 2):
            client.post("x", b"")
            client.post("x", b"")
            with self.assertRaisesRegex(AIError, "too many"):
                client.post("x", b"")

    def test_transcribe(self):
        self.answer = {"text": " Atri, why is the sky blue? "}
        with patch("assistant.config.SPEECH_NAMES", ["Asha Bhosle"]):
            self.assertEqual(transcribe(b"\1\2" * 100), "Atri, why is the sky blue?")
        for name in (b"Atri", b"Asha Bhosle"):
            self.assertIn(b'name="keywords[]"\r\n\r\n' + name + b"\r\n", self.request.data)
        self.assertTrue(self.request.full_url.endswith("/v1/audio/transcriptions"))
        self.assertIn(b'name="model"\r\n\r\ngpt-transcribe\r\n', self.request.data)
        self.assertIn(b"RIFF", self.request.data)
        line = self.request.get_header("Content-type").split("boundary=")[1].encode()
        self.assertTrue(self.request.data.endswith(b"--" + line + b"--\r\n"))

    def test_chat_remembers_and_forgets(self):
        now = [1000]
        chat = Chat(clock=lambda: now[0])
        sent = lambda: json.loads(self.request.data)
        self.answer = message("Blue light **scatters**.")
        self.assertEqual(chat.ask("Why is the sky blue?"), "Blue light scatters.")
        self.assertIs(sent()["store"], False)
        chat.ask("And at night?")
        self.assertEqual([m["role"] for m in sent()["input"]], ["user", "assistant", "user"])
        now[0] += FORGET_SECONDS + 1
        chat.ask("Hello")
        self.assertEqual(len(sent()["input"]), 1)

    def test_answers(self):
        self.assertEqual(read_answer(message("One. Two. Thr", status="incomplete")), "One. Two.")
        with self.assertRaises(AIError):
            read_answer({"output": [{"type": "reasoning"}]})


class FakeAI:
    def __init__(self, heard="", error=None):
        self.heard, self.error, self.asked = heard, error, []

    def transcribe(self, sound):
        self.asked.append(sound)
        if self.error:
            raise AIError(self.error)
        return self.heard

    def ask(self, question):
        self.asked.append(question)
        return "An answer."


class FakeListener:
    def __init__(self, raw, spoke_again=False):
        self.raw, self.sound = raw, bytearray(b"sound")
        self.spoke_again = spoke_again

    def listen(self, is_complete, is_enough, **_):
        text = " ".join(word for word in self.raw.split() if word != "[unk]")
        self.complete, self.enough = is_complete(text), is_enough(text)
        return text


class FakeSpeaker:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)

    def stop(self):
        return False


@patch("builtins.print")
class QuestionTest(unittest.TestCase):
    def read(self, raw, ai, **options):
        self.speaker, self.listener = FakeSpeaker(), FakeListener(raw, **options)
        return make_wake_reader(
            self.listener, WakeWord(["a tree"]), self.speaker, Router(ai=ai))()

    def test_unknown_question_goes_online(self, _):
        ai = FakeAI("Atri, why is the sky blue?")
        self.assertEqual(self.read("a tree [unk] is the [unk]", ai), "why is the sky blue?")
        self.assertEqual(ai.asked, [b"sound"])
        # It waits a moment, because the question may go on.
        self.assertEqual((self.listener.complete, self.listener.enough), (False, True))

    def test_speech_without_words_goes_online(self, _):
        ai = FakeAI("Why is the sky blue?")
        self.assertEqual(self.read("a tree", ai, spoke_again=True), "Why is the sky blue?")
        ai = FakeAI("private")
        self.assertEqual(self.read("private talk", ai, spoke_again=True), "")
        self.assertEqual(ai.asked, [])

    def test_says_so_when_nothing_was_understood(self, _):
        self.assertEqual(self.read("a tree [unk]", FakeAI("Atri.")), "")
        self.assertEqual(self.speaker.said, [NOT_HEARD])

    def test_these_stay_on_the_pi(self, _):
        for raw, expected in {
            "a tree what time is it": "what time is it",
            "a tree stop": "stop",
            "a tree": "",
            "private talk [unk]": "",
            "[unk] private a tree [unk]": "",
        }.items():
            ai = FakeAI("something")
            self.assertEqual(self.read(raw, ai), expected, raw)
            self.assertEqual(ai.asked, [], raw)
        # Words in front of the name are never sent.
        ai = FakeAI("something")
        self.read("[unk] a tree [unk]", ai)
        self.assertEqual(ai.asked, [])

    def test_waits_for_the_time_of_a_reminder(self, _):
        self.read("a tree remind me", FakeAI("Atri, remind me to eat in 5 minutes."))
        self.assertEqual((self.listener.complete, self.listener.enough), (False, False))

    def test_wrong_sentences_of_vosk_go_online(self, _):
        ai = FakeAI("Atri, why is the sky blue?")
        self.assertEqual(self.read("a tree what is a joke", ai), "why is the sky blue?")
        router = Router()
        for text in ("tell me a joke", "remind me to drink water in ten minutes",
                     "remind me to go to bed at ten p m tomorrow", "set a timer for one hour"):
            self.assertTrue(router.is_spoken_command(text), text)
        for text in ("what is a joke", "remind me", "what time is it up out the"):
            self.assertFalse(router.is_spoken_command(text), text)

    def test_no_internet(self, _):
        ai = FakeAI(error="No internet.")
        self.assertEqual(self.read("a tree [unk] [unk]", ai), "")
        self.assertEqual(self.speaker.said, ["No internet."])
        # The Pi can still guess its own commands.
        self.assertEqual(self.read("a tree what is it", ai), "what time is it")

    def test_a_spoken_quit_does_not_end_the_program(self, _):
        self.assertEqual(self.read("a tree [unk]", FakeAI("Atri, quit.")), "stop")

    def test_router(self, _):
        ai = FakeAI()
        router = Router(ai=ai)
        self.assertEqual(router.reply("Why is the sky blue?"), "An answer.")
        self.assertEqual(router.reply("Who sang the first song?"), "An answer.")
        self.assertIn("For how long", router.reply("Set a timer."))
        self.assertIn("It is", router.reply("What time is it?"))
        self.assertIn("no music", router.reply("Stop."))
        self.assertEqual(len(ai.asked), 2)

    def test_remove_name(self, _):
        wake = WakeWord(["a tree"])
        for text in ("Atri, who are you?", "Hey Atri who are you?", "A tree. Who are you?"):
            self.assertEqual(wake.remove_name(text).lower(), "who are you?")
        self.assertEqual(wake.remove_name("Atri."), "")
        self.assertEqual(wake.remove_name("Attributes of a tree"), "Attributes of a tree")

    def test_key(self, _):
        with patch("assistant.config.OPENAI_API_KEY", ""):
            self.assertIsNone(load_ai())
        for pasted in ("sk-abc", "sk-abcsk-abc", "sk-abcsk-abcsk-abc"):
            self.assertEqual(remove_copies(pasted), "sk-abc")
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / ".env"
            file.write_text("WAKE_WORD=atri\nOPENAI_API_KEY=old\n")
            save_key("sk-new", file)
            self.assertEqual(file.read_text(), "WAKE_WORD=atri\nOPENAI_API_KEY=sk-new\n")


if __name__ == "__main__":
    unittest.main()
