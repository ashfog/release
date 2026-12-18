from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from studio.timeline import RATE, arrange, captions, split_lines


class CaptionTests(unittest.TestCase):
    def test_no_orphaned_closing_clause(self):
        text = "他看得见副驾驶座位上，有人俯在操纵装置上。可旁边的机长座位，空着。"
        parts = split_lines(text, "zh", 7.52)
        self.assertEqual(parts, [
            "他看得见副驾驶座位上，\n有人俯在操纵装置上。",
            "可旁边的机长座位，空着。",
        ])

    def test_balance_two_lines_without_punctuation(self):
        text = "飞机还在继续飞行前方的机场已经近在眼前航班仍未下降"
        parts = split_lines(text, "zh", 4)
        self.assertEqual(len(parts), 1)
        first, second = parts[0].splitlines()
        self.assertLessEqual(abs(len(first) - len(second)), 5)
        self.assertEqual(first + second, text)

    def test_spoken_numbers_and_display_numbers(self):
        text = "现在是 11:24，F-16 看到 34,000 英尺高空的波音 737，目击了异常。"
        parts = split_lines(text, "zh", 8)
        joined = "\n".join(parts)
        for unit in ("11:24", "F-16", "34,000 英尺", "737"):
            self.assertIn(unit, joined)
        self.assertEqual("".join(joined.split()), "".join(text.split()))

    def test_altitude_phrases_and_measurement_units(self):
        air = "飞机上的空气一直在流动。发动机压缩过的空气，经过调节，送进客舱。与此同时，一部分空气从机身后部的排气活门流出。"
        self.assertEqual(split_lines(air, "zh", 11.62)[-1],
                         "与此同时，一部分空气\n从机身后部的排气活门流出。")
        height = "比如，飞机飞在 34,000 英尺的高空。正常增压时，乘客感受到的气压，可能只相当于海拔 8,000 英尺左右。"
        x = np.full(round(11.63 * RATE), .1, dtype="f4")
        for center in (4.45, 8.4):
            x[round((center - .19) * RATE):round((center + .19) * RATE)] = 0
        first, second, third = captions(x, height, "zh", 0)
        self.assertEqual(first[2], "比如，飞机飞在\n34,000 英尺的高空。")
        self.assertIn("8,000 英尺", third[2])
        self.assertAlmostEqual(first[1], 4.45, places=2)
        self.assertAlmostEqual(second[1], 8.4, places=2)

    def test_english_sentences_and_word_boundaries(self):
        text = ("Two Greek Air Force fighters have caught up with the airliner. "
                "One pilot moves in close enough to see through the cockpit windows.")
        parts = split_lines(text, "en", 7.81)
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].endswith("airliner."))
        self.assertEqual(" ".join(" ".join(parts).split()), text)
        for part in parts:
            self.assertLessEqual(len(part.splitlines()), 2)
            for line in part.splitlines():
                self.assertLessEqual(len(line), 48)
                self.assertGreater(len(line.split()), 1)

    def test_realistic_opening_lengths(self):
        for lang, duration, text in [
            ("zh", 12.88, "二零零五年八月十四日，上午十一点二十四分。爱琴海上空，一架波音七三七，正在第六次绕过同一段航线。"),
            ("en", 10.94, "August fourteenth, two thousand five. Eleven twenty-four in the morning. "
             "High above the Aegean, a Boeing seven thirty-seven is on its sixth circuit of a holding pattern."),
        ]:
            with self.subTest(lang=lang):
                x = np.full(round(duration * RATE), .1, dtype="f4")
                rows = captions(x, text, lang, 2.75)
                self.assertEqual(rows[0][0], 2.75)
                self.assertAlmostEqual(rows[-1][1], 2.75 + duration)
                for start, end, part in rows:
                    self.assertTrue(2 <= end - start <= 5)
                    for line in part.splitlines():
                        self.assertLessEqual(len(line), 19 if lang == "zh" else 48)
                        self.assertGreaterEqual(len(line), 4)
                for previous, following in zip(rows, rows[1:]):
                    self.assertEqual(previous[1], following[0])
                self.assertEqual("".join(text.split()), "".join("".join(p.split()) for _, _, p in rows))

    def test_align_to_pause_at_different_gains(self):
        text = "呼叫一直没有回应。飞机仍在原地盘旋。"
        x = np.ones(6 * RATE, dtype="f4")
        x[3 * RATE] = 0  # A single zero crossing is not a natural break.
        x[round(3.18 * RATE):round(3.62 * RATE)] = 0
        for gain in (.005, .7):
            first, second = captions(gain * x, text, "zh", 12)
            self.assertAlmostEqual(first[1], 15.4, places=2)
            self.assertEqual(first[1], second[0])

    def test_fast_clip_and_unbreakable_identifier(self):
        word = "A" * 55
        self.assertEqual(split_lines(word, "en"), [word])
        x = np.ones(RATE // 5, dtype="f4")
        self.assertEqual(captions(x, "谁？", "zh", 1), [(1, 1.2, "谁？")])
        self.assertEqual(captions(x, "   ", "en", 0), [])

    def test_display_override_does_not_change_spoken_script(self):
        shot = {"text": {"zh": "五二二号航班。", "en": "Flight five twenty-two."},
                "caption": {"zh": "522 号航班。"}, "mood": "resolve", "visual": {}}
        title = {"zh": "尾声", "en": "Epilogue"}
        doc = {"name": title, "chapters": [{"title": title, "shots": [shot]}]}

        def silent_tracks(voice, *args, **kwargs):
            return [np.zeros((len(voice), 2), dtype="f4")] * 3

        with TemporaryDirectory() as folder, \
             patch("studio.timeline.narration", return_value=np.ones(RATE, dtype="f4")), \
             patch("studio.timeline.render", side_effect=silent_tracks):
            for lang, expected in (("zh", "522 号航班。"), ("en", "Flight five twenty-two.")):
                rows, subs, _ = arrange(doc, lang, Path(folder), Path(folder), None)
                self.assertEqual(rows[0]["text"], shot["text"][lang])
                self.assertEqual(subs[0][2], expected)
                self.assertIn(expected, (Path(folder) / "subtitles.srt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
