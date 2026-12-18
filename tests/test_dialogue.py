"""Offline checks for narration dynamics, optional tempo and pause preservation."""

import shutil
import unittest
from unittest.mock import patch

import numpy as np

from studio.dialogue import RATE, prepare


def sine(freq=410, amplitude=.12):
    return (amplitude * np.sin(2 * np.pi * freq * np.arange(RATE) / RATE)).astype("f4")


class DialogueTests(unittest.TestCase):
    def test_unity_speed_keeps_timing_and_input_unchanged(self):
        x = np.concatenate([sine(), np.zeros(RATE), sine(), np.zeros(137)])
        original = x.copy()
        with patch("studio.dialogue.subprocess.check_output") as run:
            for lang in ("zh", "en"):
                y = prepare(x, lang)
                self.assertEqual(y.shape, x.shape)
                self.assertEqual(y.dtype, np.float32)
                self.assertFalse(np.shares_memory(x, y))
                self.assertTrue(np.isfinite(y).all())
                self.assertAlmostEqual(y[0], 0.)
                self.assertAlmostEqual(y[-1], 0.)
                self.assertLess(np.std(y[RATE + RATE // 2:2 * RATE]), 1e-6)
                self.assertAlmostEqual(np.std(y), .105, delta=.01)
            run.assert_not_called()
        np.testing.assert_array_equal(x, original)

    def test_highpass_and_compression(self):
        y = prepare(sine(18) + sine(), "en")
        spectrum = np.abs(np.fft.rfft(y))
        self.assertLess(spectrum[18], spectrum[410] * .12)
        # A fourfold contrast between lines is gentler after levelling.
        y = prepare(np.concatenate([sine(), 4 * sine()]), "en")
        ratio = np.std(y[RATE+4000:-4000]) / np.std(y[4000:RATE-4000])
        self.assertGreater(ratio, 1.)
        self.assertLess(ratio, 3.5)

    def test_quiet_inhalations_and_sparse_speech(self):
        x = np.concatenate([sine(), sine(1000, .002), sine()])
        quiet = slice(RATE+4000, 2*RATE-4000)
        chinese = np.std(prepare(x, "zh")[quiet])
        english = np.std(prepare(x, "en")[quiet])
        self.assertGreater(chinese, 0.)
        self.assertLess(chinese, .5*english)
        sparse = np.zeros(2*RATE, dtype="f4")
        sparse[:RATE//10] = sine()[:RATE//10]
        self.assertTrue(np.isfinite(prepare(sparse, "zh")).all())

    def test_bad_input(self):
        for x in (np.zeros(RATE), sine()[:100], [np.nan]*RATE, [np.inf]*RATE,
                  np.zeros((RATE, 2)), np.ones(RATE, dtype="complex64")):
            with self.assertRaises(ValueError):
                prepare(x, "en")
        with self.assertRaises(ValueError):
            prepare(sine(), "xx")
        for speed in (0, .89, 1.16, np.nan, np.inf, "1", True, None):
            with self.assertRaises(ValueError):
                prepare(sine(), "en", speed)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required for tempo test")
    def test_tempo_changes_duration_but_retains_pitch(self):
        x = np.tile(sine(), 2)
        for speed in (.9, 1.15):
            y = prepare(x, "en", speed)
            self.assertEqual(y.dtype, np.float32)
            self.assertAlmostEqual(len(y), len(x)/speed, delta=.06*RATE)
            pitch = np.argmax(np.abs(np.fft.rfft(y))) * RATE / len(y)
            self.assertAlmostEqual(pitch, 410., delta=1.5)

    def test_failed_tempo_is_not_silently_ignored(self):
        with patch("studio.dialogue.subprocess.check_output", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(RuntimeError, "ffmpeg"):
                prepare(sine(), "en", 1.01)


if __name__ == "__main__":
    unittest.main()
