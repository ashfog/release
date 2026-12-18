"""These tests never load a model, import PyTorch, or use the network."""

import hashlib
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

from studio import speech
from tools import fetch_voices


def _wav(path, rate=24000, width=3):
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, width, rate, 0, "NONE", ""))
        audio.writeframes(b"\x01" * width * 500)


class SpeechTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.models = Path(folder.name) / "models"
        self.out = Path(folder.name) / "配音"

    def _mock_models(self, lang):
        for name in speech._required(lang):
            f = self.models / name
            f.parent.mkdir(exist_ok=True, parents=True)
            f.touch()

    def test_assets_and_preset(self):
        self.assertEqual(speech.VOICE_WEIGHTS, {"am_michael": .72, "am_fenrir": .28})
        for lang in ("zh", "en"):
            self.assertTrue(set(speech._required(lang)) <= fetch_voices.FILES[lang].keys())
            for path, (size, digest) in fetch_voices.FILES[lang].items():
                self.assertGreater(size, 0)
                self.assertRegex(digest, "^[0-9a-f]{64}$")
                self.assertTrue(fetch_voices.asset_url(path).startswith("https://"))

    def test_bad_input_and_missing_models(self):
        with self.assertRaises(ValueError):
            speech.synthesize([], "en", self.out, self.models)
        with self.assertRaisesRegex(ValueError, "0001"):
            speech.synthesize(["hello", "  "], "en", self.out, self.models)
        with self.assertRaises(ValueError):
            speech.synthesize(["hello"], "invalid", self.out, self.models)
        with self.assertRaises(FileNotFoundError):
            speech.synthesize(["你好"], "zh", self.out, self.models)

    def test_wave_bit_depth(self):
        self.out.mkdir()
        path = self.out / "0000.wav"
        _wav(path, width=2)
        with self.assertRaisesRegex(ValueError, "PCM_24"):
            speech._validate_clip(path)

    def test_isolated_worker_and_numbered_results(self):
        self._mock_models("zh")
        texts = ["夜里。", "没有回答。"]
        before = os.getenv("HF_HUB_OFFLINE")

        def worker(command, **kwargs):
            self.assertEqual(command[-3], "zh")
            self.assertEqual(json.loads(kwargs["input"]), texts)
            self.assertEqual(kwargs["env"]["HF_HUB_OFFLINE"], "1")
            for n in range(len(texts)):
                _wav(Path(command[-2]) / f"{n:04d}.wav")

        with patch("studio.speech.subprocess.run", side_effect=worker) as run:
            speech.synthesize(texts, "zh", self.out, self.models)
        run.assert_called_once()
        self.assertEqual(os.getenv("HF_HUB_OFFLINE"), before)
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["0000.wav", "0001.wav"])

    def test_invalid_batch_does_not_replace_previous_take(self):
        self._mock_models("en")
        self.out.mkdir()
        old = self.out / "0000.wav"
        old.write_bytes(b"prior version")

        def bad_worker(command, **_):
            _wav(Path(command[-2]) / "0000.wav")
            _wav(Path(command[-2]) / "0001.wav", rate=16000)

        with patch("studio.speech.subprocess.run", side_effect=bad_worker):
            with self.assertRaises(ValueError):
                speech.synthesize(["One.", "Two."], "en", self.out, self.models)
        self.assertEqual(old.read_bytes(), b"prior version")

    def test_fetch_verifies_and_never_publishes_bad_bytes(self):
        path = self.models / "test.bin"
        body = b"offline fixture"
        args = ("https://example.invalid/test", path, len(body), hashlib.sha256(body).hexdigest())
        with patch.object(fetch_voices, "urlopen", return_value=io.BytesIO(b"X" * len(body))):
            with self.assertRaises(ValueError):
                fetch_voices.fetch(*args)
        self.assertFalse(path.exists())
        with patch.object(fetch_voices, "urlopen", return_value=io.BytesIO(body)):
            fetch_voices.fetch(*args)
        with patch.object(fetch_voices, "urlopen") as request:
            fetch_voices.fetch(*args, verify_only=True)
            path.write_bytes(b"local changes")
            with self.assertRaises(ValueError):
                fetch_voices.fetch(*args)
            request.assert_not_called()

    def test_fetch_resumes_or_restarts_after_truncation(self):
        body = b"abcdefghij"
        for status in (200, 206):
            path = self.models / f"model-{status}.bin"
            resumed = io.BytesIO(body[3:] if status == 206 else body)
            resumed.status = status
            resumed.headers = {"Content-Range": "bytes 3-9/10"}
            with (patch.object(fetch_voices, "urlopen", side_effect=[io.BytesIO(body[:3]), resumed]) as request,
                  patch.object(fetch_voices.time, "sleep")):
                fetch_voices.fetch("https://example.invalid/model", path, len(body), hashlib.sha256(body).hexdigest())
            self.assertEqual(request.call_args.args[0].get_header("Range"), "bytes=3-")
            self.assertEqual(path.read_bytes(), body)


if __name__ == "__main__":
    unittest.main()
