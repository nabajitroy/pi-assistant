"""OpenAI: understands any question and answers it.

client.py  sends things to OpenAI and explains problems
speech.py  turns sound into text
chat.py    answers a question
Run "python -m assistant.services.openai" to save the key.
"""

from .chat import Chat
from .speech import transcribe


class OpenAIService:
    def __init__(self):
        self._chat = Chat()

    def transcribe(self, sound):
        """Turn 16-bit mono sound into text. Raises AIError."""
        return transcribe(sound)

    def ask(self, question):
        """Return a short answer to say out loud. Raises AIError."""
        return self._chat.ask(question)
