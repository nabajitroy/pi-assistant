"""Saves the OpenAI key in the .env file, and tests it.

Run on the Pi: .venv/bin/python -m assistant.services.openai
"""

import os
from getpass import getpass

from ... import config
from .. import AIError
from . import OpenAIService

NAME = "OPENAI_API_KEY"


def remove_copies(key):
    """Return the key once. It is easy to paste it twice, because you cannot see it."""
    size = (key + key).find(key, 1)
    return key[:size]


def save_key(key, file):
    lines = file.read_text(encoding="utf-8").splitlines() if file.exists() else []
    lines = [line for line in lines if not line.startswith(f"{NAME}=")]
    new = file.with_suffix(".new")
    # Only this user may read the file.
    with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        out.write("\n".join([*lines, f"{NAME}={key}"]) + "\n")
    new.replace(file)


def main():
    key = getpass("Paste the OpenAI key and press Enter (you will not see it): ").strip()
    key = remove_copies("".join(key.split()))
    if not key.startswith("sk-"):
        print("That does not look like an OpenAI key. It starts with sk-. Nothing was saved.")
        return
    save_key(key, config.PROJECT_FOLDER / ".env")
    print("Saved. Testing it...")
    config.OPENAI_API_KEY = key
    try:
        print("OpenAI says:", OpenAIService().ask("Say hello in one short sentence."))
    except AIError as error:
        print("The test did not work:", error)


if __name__ == "__main__":
    main()
