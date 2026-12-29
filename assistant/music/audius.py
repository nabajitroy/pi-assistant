"""Free songs by independent artists, from audius.co. Needs no account."""

import random
import re

from ..web import get_json
from .playlist import PlaylistService, Track

API = "https://api.audius.co/v1/tracks"
APP = {"app_name": "pi-assistant"}
# Skip short clips, and mixes that last for hours.
MIN_SECONDS, MAX_SECONDS = 90, 900
NAME_WORDS = 6


def make_name(title):
    """Turn a title with symbols into a short name to say."""
    words = re.findall(r"[^\W_]+(?:'[^\W_]+)?", title)
    return " ".join(words[:NAME_WORDS]) or "a song"


class AudiusService(PlaylistService):
    styles = ("popular", "relaxing", "piano")

    def find_tracks(self, style):
        if style in (None, "popular"):
            found = get_json(f"{API}/trending", {**APP, "limit": 50})
        else:
            found = get_json(f"{API}/search", {**APP, "query": style, "limit": 50})
        tracks = [
            Track(
                f"{make_name(item['title'])}, by {make_name(item['user']['name'])}",
                f"{API}/{item['id']}/stream?app_name={APP['app_name']}",
            )
            for item in found.get("data") or []
            if item.get("is_streamable")
            and not item.get("is_stream_gated")  # These cost money.
            and MIN_SECONDS <= item.get("duration", 0) <= MAX_SECONDS
        ]
        random.shuffle(tracks)
        return tracks
