"""Music services. Each service is one file in this folder.

To add a service, see docs/03_music_services.md.
"""

from .audius import AudiusService
from .base import MusicError, MusicService
from .phone import PhoneService
from .radio import RadioService

# The name to use for MUSIC_SERVICE in the .env file, and its class.
SERVICES = {
    "radio": RadioService,
    "audius": AudiusService,
    "phone": PhoneService,
}

__all__ = ["SERVICES", "MusicError", "MusicService"]
