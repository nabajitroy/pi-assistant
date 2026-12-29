# Music services

| Service | Name in `.env` | Cost | Account |
|---|---|---|---|
| Internet radio | `radio` | Free | No |
| Audius, independent artists | `audius` | Free | No |

## Choose the service

"Play music" uses the service in the `.env` file:

```text
MUSIC_SERVICE=radio
```

## Styles

| Service | Styles |
|---|---|
| Radio | hindi, romantic, bangla, michael jackson, english, classical |
| Audius | popular, relaxing, piano |

If your chosen service does not have a style, the Pi uses one that has it.

To add a radio style:

1. Add it with its stations to `STATIONS` in `assistant/music/radio.py`.
2. Add a phrase for it, such as "play jazz music", to `assistant/skills/music.py`.

## Files

| File | What it does |
|---|---|
| `assistant/skills/music.py` | Understands the voice commands |
| `assistant/music/__init__.py` | The list of services |
| `assistant/music/base.py` | What every service must be able to do |
| `assistant/music/playlist.py` | Shared code for services with sound addresses |
| `assistant/music/player.py` | Plays the sound |
| `assistant/music/radio.py` | Internet radio |
| `assistant/music/audius.py` | Audius |

## Add a service

1. Add a file in `assistant/music/`, such as `my_service.py`.
2. Make a class:
   - The service gives sound addresses: extend `PlaylistService`, and write `find_tracks`.
   - The service has its own player, like many paid ones: extend `MusicService`, and
     write every function in `base.py`.
3. Add it to `SERVICES` in `assistant/music/__init__.py`.
4. Put its name in `.env` as `MUSIC_SERVICE`.

Passwords and keys go in the `.env` file only. Never put them in the code.
Only use services in a way that their rules allow.
