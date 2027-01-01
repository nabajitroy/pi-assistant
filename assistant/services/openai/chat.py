"""Answers a question. Remembers the last few, so "and why?" works."""

import json
import re
import time
from collections import deque
from datetime import datetime

from ... import config
from .. import AIError
from .client import post

MODEL = "gpt-6-luna"  # Small and cheap.
MAX_TOKENS = 300
REMEMBER = 6  # Questions, each with its answer.
FORGET_SECONDS = 300
INSTRUCTIONS = (
    "You are {name}, a friendly voice assistant on a small home computer. "
    "Your answer is read out loud. Use one to three short sentences in simple "
    "English, without lists, symbols, links, or emojis. "
    "The question comes from a microphone, so some words may be wrong, above all "
    "names. If a name sounds like a person or place you know, answer about that one "
    "at once and say its name. If the question makes no sense, ask the user to say "
    "it again. "
    "You cannot look things up now. Say so when the answer may have changed. "
    "If you are not sure, say so. Never claim to know if a person is lying. "
    "It is {now}."
)


class Chat:
    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._messages = deque(maxlen=2 * REMEMBER)
        self._last = 0

    def ask(self, question):
        if self._clock() - self._last > FORGET_SECONDS:
            self._messages.clear()
        asked = {"role": "user", "content": question}
        answer = read_answer(post("responses", json.dumps({
            "model": MODEL,
            "instructions": INSTRUCTIONS.format(
                name=config.ASSISTANT_NAME, now=f"{datetime.now():%A, %d %B %Y, %H:%M}"
            ),
            "input": [*self._messages, asked],
            "max_output_tokens": MAX_TOKENS,
            "reasoning": {"effort": "none"},
            "text": {"verbosity": "low"},
            "store": False,  # OpenAI does not keep the answer for later use.
        }).encode()))
        self._messages += [asked, {"role": "assistant", "content": answer}]
        self._last = self._clock()
        return answer


def read_answer(response):
    text = " ".join(
        part.get("text") or part.get("refusal") or ""
        for item in response.get("output") or [] if item.get("type") == "message"
        for part in item.get("content") or []
    )
    text = " ".join(re.sub(r"[*#`_]", "", text).split())
    if response.get("status") == "incomplete" and (end := re.match(r".*[.!?]", text)):
        text = end.group()  # Do not stop in the middle of a sentence.
    if not text:
        raise AIError("Sorry, OpenAI gave no answer.")
    return text
