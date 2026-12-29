# Tech stack

| Part | Tool | Runs on |
|---|---|---|
| System | Raspberry Pi OS (64-bit) | Pi |
| Language | Python 3 | Pi |
| Record and play sound | ALSA (`arecord`, `aplay`) | Pi |
| Speech to text | Vosk, small model | Pi |
| Noise cleaning | Our own code, with NumPy | Pi |
| Thinking | Cloud AI API, provider not chosen yet | Internet |
| Text to speech | Piper | Pi |
| Memory | SQLite, comes with Python | Pi |
| Weather | Open-Meteo, no key | Internet |
| News | BBC news feeds, no key | Internet |
| Radio | Free internet stations, played with `ffplay` | Internet |
| Songs | Audius, no key | Internet |
| Home city | ipwho.is, uses the IP address | Internet |

## Why Python and not Node.js

- Most speech tools support Python first.
- Most Raspberry Pi guides use Python.
- Python comes with Raspberry Pi OS.

Node.js is still a good choice if we add a web page later.

## Hardware

- Raspberry Pi 3 Model B, 1 GB RAM.
- RAM is low, so use small speech models and few open apps.

## Still to check

- Speed with a 5V 2.5A charger. With weak power the Pi drops to half speed.
