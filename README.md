# Pi Assistant

A voice assistant for Raspberry Pi. It listens, talks back, and points out
when two things you said do not match.

It does **not** prove that someone is lying. No voice tool can do that reliably.

## How it works

Mic -> Speech to text -> Cloud AI + mismatch check -> Text to speech -> Speaker

## Folders

| Path | What it is for |
|---|---|
| `docs/` | Simple guides |
| `assistant/` | The Python code |
| `deploy/` | Makes the assistant start by itself |
| `assistant/skills/` | One file per feature |
| `assistant/services/` | Online services with a key. See `docs/04_openai.md` |
| `assistant/music/` | One file per music service. See `docs/03_music_services.md` |
| `tests/` | Checks that the code works |
| `models/` | Speech files, downloaded later |
| `data/` | Saved conversations, private |

## Try it by typing

```bash
python3 -m assistant.main
```

## Talk to it on the Pi

First time only:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m piper.download_voices --download-dir models en_US-lessac-low
```

Also download `vosk-model-small-en-us-0.15` from alphacephei.com/vosk/models
and unzip it into `models/`.

Every time (press Enter, then talk):

```bash
.venv/bin/python -m assistant.main --talk
```

## Wake it by voice

```bash
.venv/bin/python -m assistant.main --wake
```

Say "computer" and your question, like "computer, what time is it".
Press Ctrl+C to stop.

Say "computer stop" to stop it while it talks. When it hears its name, it is
quiet for 2 seconds. Then say "stop" again if needed. If it does not hear you,
turn the volume down or move the speaker away from the mic.

When it is not talking, "computer stop" stops the music.

### Reminders

- "Computer, remind me to drink water in ten minutes"
- "Computer, remind me to take my medicine at eight in the evening"
- "Computer, what are my reminders"
- "Computer, cancel all reminders"

By voice, the Pi knows the things in `TASKS` in `assistant/skills/reminders.py`.
Add your own with `REMINDERS` in the `.env` file. Reminders are saved in `data/`.

### Use "Atri" instead

This is less reliable, because the speech tool does not know the word.

1. Teach it how you say the name: `.venv/bin/python -m assistant.main --teach-name`
2. Put `WAKE_WORD=atri` in the `.env` file, or `WAKE_WORD=atri,computer` for both names.
3. To go back, change it to `WAKE_WORD=computer`.

## Start by itself

Set it up once on the Pi:

```bash
mkdir -p ~/.config/systemd/user
cp deploy/pi-assistant.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now pi-assistant
```

| To do this | Run this on the Pi |
|---|---|
| Stop it now | `systemctl --user stop pi-assistant` |
| Start it now | `systemctl --user start pi-assistant` |
| Load new code | `systemctl --user restart pi-assistant` |
| See what it hears | `journalctl _SYSTEMD_USER_UNIT=pi-assistant.service -f` |
| Never start by itself | `systemctl --user disable --now pi-assistant` |

It says "I am ready" when it has started. Your questions are kept in the
Pi's system log. Speech without the wake word is not.

## Add a skill

1. Add a file in `assistant/skills/`.
2. Make a class that extends `Skill` from `base.py`.
3. Write `matches(text)` and `handle(text)`.
4. To speak without being asked, like a timer, call `self.announce(text)`.
   To use another skill, call `self.ask(text)`.
5. Fill `phrases` with things to say. By voice, the Pi only knows these words.
   Put endings, like "in ten minutes", in `parts`.

It loads by itself. Skills are checked in file name order.

## Build steps

- [x] 0. Router, clock, and weather, by typing
- [x] 1. Set up the Pi (`docs/01_setup_pi.md`)
- [x] 2. Test the mic and speaker
- [x] 3. Make the Pi speak
- [x] 4. Make the Pi understand speech
- [x] 4b. Wake word: say "computer"
- [x] 4c. Start by itself
- [x] 4d. Timer
- [x] 4e. Volume by voice
- [x] 4f. Jokes
- [x] 4g. News headlines
- [x] 4h. Hindi internet radio
- [x] 4i. Music services: radio and Audius
- [x] 4j. Good morning: date, weather, and news
- [x] 4k. Say "computer stop" to stop its voice
- [x] 4l. Reminders
- [x] 4m. Phone music over Bluetooth, with voice buttons
- [x] 5. Connect the cloud AI (OpenAI)
- [ ] 6. Remember what was said
- [ ] 7. Find statements that do not match

## Rules

- Ask people before you record them.
- Do not use this for hiring, police, or relationship decisions.
