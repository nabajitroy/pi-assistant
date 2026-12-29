"""Free internet radio. Needs no account."""

from ..web import is_working
from .playlist import PlaylistService, Track

DEFAULT_STYLE = "hindi"

# For each style: the name to say, and the address of the stream.
# The first station of a style plays first.
STATIONS = {
    "hindi": [
        Track("Hindi Gold Radio", "https://azuracast.vibesounds.in:8010/radio.mp3"),
        Track("Bollywood 2010s", "https://drive.uber.radio/uber/bollywood2010s/icecast.audio"),
        Track("Radio Bolly FM", "http://stream.radiobollyfm.in:8201/hd"),
    ],
    "romantic": [
        Track("Radio Gaana", "https://sp14.instainternet.com/8044/stream"),
        Track("The Heart, love songs", "https://listen.181fm.com/181-heart_128k.mp3"),
        Track("Monte Carlo love songs", "http://edge.radiomontecarlo.net/rmcweb006"),
    ],
    "bangla": [
        Track("Mellow Bangla", "https://radio.mellowbangla.com/stream"),
        Track("Radio Foorti", "https://radiofoorti.fm/api/stream"),
    ],
    "michael jackson": [
        Track("Nostalgie Michael Jackson", "https://streaming.nrjaudio.fm/ou87iagk7oiu"),
        Track("Radio 105 Michael Jackson", "https://icy.unitedradio.it/um2908.mp3"),
        Track("Exclusively Michael Jackson",
              "https://streaming.exclusive.radio/er/michaeljackson/icecast.audio"),
    ],
    "english": [
        Track("Heart 80s", "https://media-ssl.musicradio.com/Heart80sMP3"),
        Track("1000 Hits 80s", "http://c2.auracast.net:8048/stream"),
    ],
    "classical": [
        Track("Classic FM Calm", "https://media-ice.musicradio.com/ClassicFMCalmMP3"),
    ],
}


class RadioService(PlaylistService):
    styles = tuple(STATIONS)

    def __init__(self):
        super().__init__()
        self._style = None

    def find_tracks(self, style):
        return STATIONS[style or DEFAULT_STYLE]

    def play(self, style=None):
        style = style or DEFAULT_STYLE
        with self._lock:
            # The same style again goes on with the station that played last.
            first = self._place if style == self._style else 0
            self._tracks = self.find_tracks(style)
            self._style = style
            self._failures = 0
            return self._go(first, step=1)

    def is_working(self, track):
        return is_working(track.url)
