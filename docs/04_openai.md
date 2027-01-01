# OpenAI

With an OpenAI key, you can ask almost anything. Without it, the Pi only knows
its own skills.

## What goes where

| You say | Who understands it | Who answers |
|---|---|---|
| A command the Pi knows, like the time | The Pi | The Pi |
| Anything else after the name | OpenAI | A skill if one fits, or else OpenAI |

Only what you say after the name is sent. The Pi can also hear its name by mistake.

## Set it up

1. Make an account at platform.openai.com. ChatGPT Plus does not include this.
2. Add a small credit under Billing. Keep auto recharge off.
3. Make a key under API keys.
4. On the Pi, in the project folder:

```bash
.venv/bin/python -m assistant.services.openai
systemctl --user restart pi-assistant
```

The key is saved in `.env`. Never put it in the code, in a chat, or on GitHub.
To turn OpenAI off, remove the line `OPENAI_API_KEY` from `.env` and restart.

## Files

| File in `assistant/services/openai/` | What it does |
|---|---|
| `client.py` | Sends requests, explains problems, and has a daily limit |
| `speech.py` | Turns sound into text |
| `chat.py` | Answers questions, and remembers the last few for 5 minutes |
| `__main__.py` | Saves and tests the key |

`assistant/think.py` chooses the AI. For another AI, add a folder in
`assistant/services/` with the same two functions, `transcribe` and `ask`.

AI can be wrong. Do not trust it alone for health or money questions.
