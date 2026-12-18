import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from studio.publish import write_pack


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "helios522" / "editorial.json"


class PublishTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.editorial = json.loads(EXAMPLE.read_text(encoding="utf-8-sig"))

    def read(self, filename):
        return (self.root / filename).read_text(encoding="utf-8").strip()

    def test_language_packs(self):
        for lang, start, name in [("zh", 12.98, "起飞"), ("en", 13.42, "Takeoff")]:
            with self.subTest(lang=lang):
                cfg = self.editorial[lang]
                path = self.root / lang
                wide = path / "covers" / "wide.jpg"
                wide.parent.mkdir(parents=True)
                wide.write_bytes(b"existing cover")
                write_pack(self.editorial, lang, [(0, "A"), (start, name), (26, "B")], 36, path)
                data = json.loads(self.read(path / "metadata.json"))
                self.assertEqual(data["language"], lang)
                self.assertEqual(self.read(path / "titles.txt").splitlines(),
                                 [cfg["title"], *cfg["alternates"]])
                self.assertEqual(data["chapters"][1]["start"], start)
                self.assertTrue(data["youtube_chapters_included"])
                self.assertIn(f"00:{int(start)} {name}", self.read(path / "youtube/description.txt"))
                self.assertEqual(set(data["platforms"]), {"youtube", "x", "bilibili", "douyin", "generic"})
                for key, platform in data["platforms"].items():
                    body = self.read(path / platform["text_file"])
                    self.assertEqual(body, platform["text"])
                    self.assertEqual(self.read(path / key / "alt.txt"), cfg["cover_alt"])
                    if key in ("x", "douyin"):
                        self.assertIn(cfg["short_disclosure"], body)
                        self.assertNotIn("00:00", body)
                    else:
                        self.assertIn(cfg["disclosure"], body)
                        self.assertIn(self.editorial["sources"][0]["url"], body)
                self.assertIn(cfg["platforms"]["x"]["post"], self.read(path / "x/post.txt"))
                self.assertIn(cfg["platforms"]["douyin"]["caption"], self.read(path / "douyin/caption.txt"))
                self.assertEqual(self.read(path / "bilibili/title.txt"), cfg["platforms"]["bilibili"]["title"])
                self.assertEqual(self.read(path / "douyin/cover.txt"), "covers/portrait.jpg")
                self.assertEqual(wide.read_bytes(), b"existing cover")
        self.assertNotEqual(self.read("zh/chapters.txt"), self.read("en/chapters.txt"))

    def test_short_preview(self):
        for chapters, duration in [
            ([(0, "A"), (12.3, "B")], 45),
            ([(0, "A"), (9.9, "B"), (22, "C")], 40),
            ([(0, "A"), (11, "B"), (22, "C")], 31.99),
        ]:
            with self.subTest(chapters=chapters):
                write_pack(self.editorial, "en", chapters, duration, self.root)
                self.assertNotIn("00:00", self.read("youtube/description.txt"))
                self.assertIn("00:00 A", self.read("chapters.txt"))
                self.assertIn("YouTube", self.read("checklist.txt"))

    def test_invalid_times_and_urls(self):
        for times in [[-1], [1], [0, 0], [0, 15, 11], [0, 60], [0, float("nan")]]:
            with self.subTest(times=times), self.assertRaises(ValueError):
                write_pack(self.editorial, "zh", [(t, "A") for t in times], 60, self.root)
        for duration in (0, -1, float("inf")):
            with self.assertRaises(ValueError):
                write_pack(self.editorial, "zh", [(0, "A")], duration, self.root)
        self.editorial["sources"][0]["url"] = "file:///local-only.pdf"
        with self.assertRaises(ValueError):
            write_pack(self.editorial, "zh", [(0, "A")], 60, self.root)
        self.assertFalse((self.root / "metadata.json").exists())

    def test_future_topic_without_platform_overrides(self):
        write_pack(self.editorial, "en", [], 45, self.root)
        cfg = {
            "title": "A", "alternates": ["B", "B"], "hook": "Look up.",
            "description": "An observation.", "cover": ["Night", "Sky"],
            "disclosure": "Simulated.", "tags": ["Night sky", "Night sky"],
        }
        write_pack({"en": cfg, "sources": []}, "en", [(0, "A"), (60, "B"), (3601, "C")],
                   3630, self.root)
        self.assertEqual(self.read("titles.txt"), "A\nB")
        self.assertEqual(self.read("x/post.txt"), "Look up.\n\nSimulated.\n\n#Nightsky")
        self.assertEqual(self.read("youtube/pinned-comment.txt"), "")
        self.assertEqual(self.read("generic/alt.txt"), "Night · Sky")
        self.assertIn("01:00:01 C", self.read("chapters.txt"))
        self.assertIn("Douyin", self.read("checklist.txt"))
        self.assertIn("X account", self.read("checklist.txt"))
