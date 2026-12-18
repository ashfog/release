"""Score and bank checks that use neither downloads nor third-party recordings."""

import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from studio.music import MOODS, RATE, SFX, render
from tools import fetch_instruments


def cue(start, end, mood="mystery", sfx="none"):
    return dict(start=start, end=end, mood=mood, sfx=sfx)


class MusicTests(unittest.TestCase):
    def test_all_moods_and_effects(self):
        # Cross a 10 s mixing boundary and include a full end-of-shot swell.
        cues = [cue(i*3, (i+1)*3, MOODS[i % len(MOODS)], fx) for i, fx in enumerate(SFX)]
        voice = np.full(len(SFX)*3*RATE, .1, dtype=np.float32)
        music, fx, mix = render(voice, cues)
        for stem in music, fx, mix:
            self.assertEqual(stem.shape, (len(voice), 2))
            self.assertEqual(stem.dtype, np.float32)
            self.assertTrue(np.isfinite(stem).all())
        self.assertLess(np.abs(mix).max(), 1.)
        for item in cues:
            segment = slice(item["start"]*RATE, item["end"]*RATE)
            self.assertEqual(music[segment].any(), item["mood"] != "silence")
            self.assertEqual(fx[segment].any(), item["sfx"] != "none")

    def test_gaps_silence_and_ducking(self):
        cues = [cue(0, 2), cue(2, 3, "silence", "radio"), cue(4, 5, "resolve")]
        speech = np.full(5*RATE, .15, dtype=np.float32)
        music, fx, mix = render(speech, cues)
        self.assertFalse(music[2*RATE:4*RATE].any())
        self.assertTrue(fx[2*RATE:3*RATE].any())
        self.assertFalse(fx[3*RATE:4*RATE].any())
        self.assertTrue(mix[3*RATE:4*RATE].all())
        quiet_music, _, _ = render(np.zeros_like(speech), cues)
        self.assertLess(np.linalg.norm(music), np.linalg.norm(quiet_music))

    def test_seed_and_continuity(self):
        voice = np.zeros(3*RATE)
        continuous = [cue(0, 3)]
        split = [cue(0, 1), cue(1, 3)]
        score = render(voice, continuous)[0]
        np.testing.assert_array_equal(score, render(voice, split, seed=522)[0])
        self.assertFalse(np.array_equal(score, render(voice, continuous, seed=523)[0]))

    def test_invalid_audio_or_cues(self):
        for voice in ([], [np.nan], np.zeros((10, 2))):
            with self.assertRaises(ValueError):
                render(voice, [])
        for cues in ([cue(0, 0)], [cue(-1, 1)], [cue(0, 2)], [{}], [cue(0, np.inf)],
                     [cue(0, .5), cue(.49, 1)], [cue(0, 1, "oops")], [cue(0, 1, sfx="oops")]):
            with self.assertRaises(ValueError):
                render(np.zeros(RATE), cues)
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(FileNotFoundError, "fetch_instruments"):
                render(np.zeros(RATE), [cue(0, 1)], bank=directory)

    def test_bank_manifest_and_download(self):
        files = fetch_instruments.FILES
        self.assertEqual(len(files), 82)
        self.assertEqual(len(files), len({(kind, Path(path).name) for kind, path, _, _ in files}))
        for _, _, n, digest in files:
            self.assertGreater(n, 0)
            self.assertRegex(digest, "^[a-f0-9]{64}$")
        data = b"offline sample"
        item = ("keys", "Keys/one #1.wav", len(data), hashlib.sha256(data).hexdigest())
        with TemporaryDirectory() as directory:
            root = Path(directory)
            dest = root / "keys" / "one #1.wav"
            with patch.object(fetch_instruments, "urlopen", return_value=io.BytesIO(data)) as request:
                fetch_instruments.install(item, root, False)
                self.assertIn("one%20%231.wav", request.call_args.args[0])
            with patch.object(fetch_instruments, "urlopen") as request:
                fetch_instruments.install(item, root, True)
                dest.write_bytes(b"private replacement")
                with self.assertRaises(ValueError):
                    fetch_instruments.install(item, root, False)
                self.assertEqual(dest.read_bytes(), b"private replacement")
                request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
