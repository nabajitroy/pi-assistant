"""Turns sound into text."""

import io
import uuid
import wave

from ... import config
from .client import post

MODEL = "gpt-transcribe"
HINT = "A question or a command for a voice assistant."
RATE = 16000


def transcribe(sound):
    names = [config.ASSISTANT_NAME, *config.SPEECH_NAMES]
    fields = [("model", MODEL), ("languages[]", "en"), ("prompt", HINT),
              *(("keywords[]", n) for n in names)]
    body, content_type = make_form(fields, make_wav(sound))
    return post("audio/transcriptions", body, content_type).get("text", "").strip()


def make_wav(sound):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(sound)
    return buffer.getvalue()


def make_form(fields, wav):
    """Return the body and the content type of a form with one sound file.

    fields is a list of (name, value).
    """
    line = uuid.uuid4().hex
    parts = [
        f'--{line}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, value in fields
    ]
    head = (
        f'--{line}\r\nContent-Disposition: form-data; name="file"; filename="question.wav"\r\n'
        "Content-Type: audio/wav\r\n\r\n"
    ).encode()
    body = b"".join([*parts, head, wav, f"\r\n--{line}--\r\n".encode()])
    return body, f"multipart/form-data; boundary={line}"
