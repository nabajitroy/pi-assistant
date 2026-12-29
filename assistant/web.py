"""Gets data from the internet."""

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree

MAX_BYTES = 2_000_000  # Never fill the small memory of the Pi.


def get_bytes(url, params=None, timeout=10):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES)


def is_working(url, timeout=6):
    """Return True if the address sends data. Made for endless radio streams."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return bool(response.read(1024))
    except OSError:
        return False


def get_json(url, params=None, timeout=10):
    return json.loads(get_bytes(url, params, timeout))


def get_feed_titles(url, timeout=10):
    """Return the titles in a news feed (RSS)."""
    root = ElementTree.fromstring(get_bytes(url, timeout=timeout))
    titles = (item.findtext("title") for item in root.findall("./channel/item"))
    return [title.strip() for title in titles if title and title.strip()]
