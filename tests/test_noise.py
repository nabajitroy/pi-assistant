import unittest

try:
    import numpy as np

    from assistant.noise import NoiseCleaner
except ImportError:
    np = None


@unittest.skipUnless(np, "numpy is not installed")
class NoiseTest(unittest.TestCase):
    def test_noise_gets_quieter_and_voice_stays(self):
        rng = np.random.default_rng(1)
        rate = 16000
        sound = rng.normal(0, 300, rate * 4)
        voice = slice(rate * 2, rate * 3)
        sound[voice] += 3000 * np.sin(2 * np.pi * 500 * np.arange(rate) / rate)
        data = sound.astype(np.int16).tobytes()

        cleaner = NoiseCleaner()
        parts = [cleaner.clean(data[i : i + 6400]) for i in range(0, len(data), 6400)]
        out = np.frombuffer(b"".join(parts), dtype=np.int16).astype(float)

        def level(start, end):
            return out[int(start * rate) : int(end * rate)].std()

        self.assertGreater(level(2.2, 2.8), 3000)
        self.assertGreater(level(2.2, 2.8) / level(1, 1.8), 15)


if __name__ == "__main__":
    unittest.main()
