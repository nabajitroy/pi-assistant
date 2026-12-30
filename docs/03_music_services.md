# Music services

| Service | Name in `.env` | Cost | Account |
|---|---|---|---|
| Internet radio | `radio` | Free | No |
| Audius, independent artists | `audius` | Free | No |
| Any app on your phone, such as Amazon Music | `phone` | Your own plan | Only on the phone |

## Choose the service

"Play music" starts your phone, if it is connected with Bluetooth. If not, it uses
the service in the `.env` file:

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

## Phone music

The phone uses the Pi like a Bluetooth speaker. Pick songs in the app on the phone.

Pair once. On the Pi, run `bluetoothctl`, then type:

```text
discoverable on
pairable on
```

On the phone, open Bluetooth and choose the Pi. Answer `yes` on the Pi, then type
`trust` and the address of the phone. Type `discoverable off` at the end.

- "Computer, play music"
- "Computer, pause" and "computer, resume the music"
- "Computer, next song" and "computer, previous song"
- "Computer, stop the music"

The voice cannot search for a song on the phone. If the Pi does not hear you, turn
the music down on the phone.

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
| `assistant/music/phone.py` | Presses the music buttons of the phone |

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
