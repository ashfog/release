"""Bilingual timing and export checks using temporary assets only."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from studio.delivery import load
from studio.project import check, dump, localize_shot, new
from studio.timeline import RATE, arrange
from studio.timing import check_edit, summary, timing


class TimingTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.row = dict(start=0., end=3., voice_in=.4, voice_out=2.5,
                        chapter=1, heading="一", text="开始。停止。", key="flow",
                        visual=dict(kind="sequence", frames=48),
                        captions=[[.4, 1., "开始"], [1., 2.5, "停止"]])

    def test_independent_cut_and_pause_after_voice_processing(self):
        v = dict(kind="image", cutaway="stop.jpg", switch_seconds={"zh": .8, "en": .35})
        shot = dict(key="stop", visual=v, mood="explain", pause={"zh": .65, "en": .15},
                    text={"zh": "停了。", "en": "It stopped."})
        doc = dict(name=shot["text"], chapters=[dict(title=shot["text"], shots=[shot, shot])])
        def silence(voice, *args, **kwargs):
            return [np.zeros((len(voice), 2), dtype="f4")] * 3
        with patch("studio.timeline.narration", return_value=np.ones(RATE, dtype="f4")), \
             patch("studio.timeline.render", side_effect=silence):
            for lang in ("zh", "en"):
                rows, _, _ = arrange(doc, lang, self.root, self.root, None)
                row = rows[0]
                self.assertEqual(row["key"], "stop")
                self.assertAlmostEqual(row["switch_at"], .85 + v["switch_seconds"][lang])
                self.assertAlmostEqual(rows[1]["start"] - row["voice_out"], shot["pause"][lang])
            v["switch_seconds"]["en"] = 1.
            with self.assertRaisesRegex(ValueError, "en shot 0000"):
                arrange(doc, "en", self.root, self.root, None)

    def test_resolve_frame_sequences_and_sounds_without_mutating_project(self):
        visual = dict(kind="sequence", folder={"zh":"a", "en":"b"}, frames={"zh":1, "en":2})
        shot = dict(visual=visual, sounds=[dict(at={"zh":.1, "en":.35})], pause=.5)
        original = copy.deepcopy(shot)
        self.assertEqual(localize_shot(shot, "en")["visual"], dict(kind="sequence", folder="b", frames=2))
        self.assertEqual(localize_shot(shot, "zh")["sounds"][0]["at"], .1)
        self.assertEqual(shot, original)
        for field in ["folder", "frames"]:
            with self.assertRaisesRegex(ValueError, field):
                localize_shot(dict(shot, visual=dict(visual, **{field:{"zh":1}})), "en")
        with self.assertRaisesRegex(ValueError, "sounds.at"):
            localize_shot(dict(shot, sounds=[dict(at={"en":0})]), "zh")

    def test_preflight_both_languages(self):
        folder = self.root / "film"
        new(folder, "本期")
        path = folder / "project.json"
        doc = load(path)
        title = doc["name"] = {"zh":"本期", "en":"Film"}
        shot = dict(text=title, mood="explain", pause={"zh":.25, "en":0},
                    visual=dict(kind="sequence", folder={"zh":"a", "en":"b"}, frames={"zh":1, "en":2}))
        doc["chapters"] = [dict(title=title, shots=[shot])]
        for name in ["a", "b"]:
            (folder / name).mkdir()
            (folder / name / "00000.jpg").touch()
        dump(path, doc)
        with self.assertRaisesRegex(ValueError, "00001"):
            check(folder)
        (folder / "b/00001.jpg").touch()
        check(folder)
        shot["pause"]["en"] = True
        dump(path, doc)
        with self.assertRaisesRegex(ValueError, "pause"):
            check(folder)

    def test_cutaway_requires_exactly_one_timing_mode(self):
        folder = self.root / "cut"
        new(folder, "镜头")
        doc = load(folder / "project.json")
        title = doc["name"] = {"zh":"镜头", "en":"Cut"}
        Image.new("RGB", (32, 18), "white").save(folder / "art/still.png")
        v = dict(kind="image", file="art/still.png", cutaway="art/still.png",
                 switch_seconds={"zh":.7, "en":.4})
        doc["chapters"] = [dict(title=title, shots=[dict(text=title, visual=v, mood="silence")])]
        dump(folder / "project.json", doc)
        check(folder)
        v["switch"] = {"zh":.35, "en":.5}
        dump(folder / "project.json", doc)
        with self.assertRaisesRegex(ValueError, "choose either"):
            check(folder)

    def test_offsets_for_effect_and_cut_are_distinct(self):
        row = dict(self.row, visual={"kind":"image"}, switch_at=1.2,
                   sounds=[dict(id="clunk", at=.4)])
        self.assertEqual(summary([row])["cues"][0]["marks"], [[.4,"clunk"],[1.2,"换镜"]])
        row["sounds"][0]["at"] = row["end"]
        with self.assertRaisesRegex(ValueError, "sound"):
            check_edit([row], 3., [(0., "一")], "zh")

    def test_review_uses_actual_chapter_boundaries_and_all_subtitles(self):
        row = self.row
        self.assertIn("停止", check_edit([row], 3., [(0., "一")], "zh"))
        for value, match in [(dict(start=.1), "bounds"), (dict(voice_out=3.1), "bounds"),
                             (dict(switch_at=2.8), "cutaway"), (dict(captions=[]), "captions"),
                             (dict(captions=[[.4,2.,"开"],[1.,2.5,"关"]]), "overlapping")]:
            with self.assertRaisesRegex(ValueError, match):
                check_edit([dict(row, **value)], 3., [(0., "一")], "zh")
        for chapter in [(.1,"一"), (0.,"二")]:
            with self.assertRaisesRegex(ValueError, "chapter"):
                check_edit([row], 3., [chapter], "zh")
        second = dict(row, start=3.00000000000001, end=4., voice_in=3., voice_out=4.,
                      captions=[[3., 4., "收束"]])
        check_edit([row, second], 4., [(0., "一")], "zh")
        data = summary([row, second])
        self.assertEqual(data["cues"][0]["marks"], [[2., "尾帧延续 1.00 s"]])
        self.assertEqual(data["cues"][1]["voice"], second["start"])
        self.assertAlmostEqual(data["chapters"][0]["median"], 2.)

    @patch("studio.timing.inspect", return_value=(3., [(0., "一")]))
    def test_bilingual_report_handles_text_as_data_and_rejects_stale_files(self, probe):
        row = dict(self.row, text="水位</script><script>oops</script>")
        for lang in ("zh","en"):
            d = self.root / lang
            d.mkdir()
            dump(d / "timeline.json", [row])
            srt = check_edit([row], 3., [(0., "一")], lang)
            (d / "subtitles.srt").write_text(srt+"\n\n", encoding="utf-8-sig")
        page = timing(self.root).read_text(encoding="utf-8")
        self.assertNotIn("<script>oops", page)
        payload = json.loads(page.split('id="edits">')[1].split("</script>")[0])
        self.assertEqual(payload["zh"]["cues"][0]["text"], row["text"])
        dump(d / "timeline.json", [dict(row, key="new")])
        with self.assertRaisesRegex(ValueError, "order"):
            timing(self.root)
        (d / "subtitles.srt").write_text("另一个版本", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "subtitles"):
            timing(self.root)
        self.assertEqual(timing(self.root, "zh").name, "timing-zh.html")
