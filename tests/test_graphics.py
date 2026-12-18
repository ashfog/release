import unittest

from PIL import ImageChops

from studio.graphics import draw_graphic, validate_graphic


def graphic(kind, count=2):
    data = {
        "kind": kind,
        "title": {"zh": "客舱空气从哪里来？", "en": "How does air enter the cabin?"},
    }
    if count:
        data["items"] = {
            "zh": ["引入空气", "调节温度", "送入客舱", "排出空气"][:count],
            "en": ["Bring in fresh air", "Adjust temperature", "Air enters the cabin",
                   "Regulate the outflow"][:count],
        }
    return data


class GraphicTests(unittest.TestCase):
    def test_bilingual_shapes(self):
        for n in (2, 3, 4):
            validate_graphic(graphic("steps", n))
        validate_graphic(graphic("title", 0))
        validate_graphic(graphic("title"))
        validate_graphic(graphic("compare"))
        for bad in (
            None, {}, graphic("unknown"), graphic("steps", 1), graphic("compare", 3),
            {**graphic("steps"), "items": {"en": ["A"] * 5, "zh": ["甲"] * 5}},
            {**graphic("steps"), "items": {"en": ["A", "B"], "zh": ["甲"] * 3}},
            {**graphic("steps"), "items": {"en": ["A", " "], "zh": ["甲", "乙"]}},
            {**graphic("compare"), "items": ["A", "B"]},
            {**graphic("title"), "title": {"en": "A"}},
            {**graphic("title"), "title": {"en": "A", "zh": 1}},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_graphic(bad)

    def test_animation_and_caption_margins(self):
        for kind, count in (("title", 0), ("title", 1), ("steps", 4), ("compare", 2)):
            for lang in ("zh", "en"):
                with self.subTest(kind=kind, count=count, lang=lang):
                    spec = graphic(kind, count)
                    a = draw_graphic(spec, lang, 0, 0)
                    b = draw_graphic(spec, lang, 2.5, .7)
                    self.assertEqual(b.size, (1280, 720))
                    self.assertEqual(b.mode, "RGB")
                    self.assertIsNotNone(ImageChops.difference(a, b).getbbox())
                    for box in [(0, 0, 1280, 78), (0, 558, 1280, 720)]:
                        self.assertEqual(len(b.crop(box).getcolors()), 1)
                    self.assertEqual(a.tobytes(), draw_graphic(spec, lang, 0, 0).tobytes())

    def test_long_labels_stay_within_their_column(self):
        spec = graphic("steps", 4)
        for lang in ("zh", "en"):
            original = draw_graphic(spec, lang, 2, 1)
            spec["items"][lang][0] *= 5
            longer = draw_graphic(spec, lang, 2, 1)
            left, top, right, bottom = ImageChops.difference(original, longer).getbbox()
            self.assertGreaterEqual(left, 48)
            self.assertLessEqual(right, 344)
            self.assertGreater(top, 371)
            self.assertLess(bottom, 558)

    def test_invalid_clock_and_language(self):
        for lang, t, u in [("es", 0, 0), ("zh", float("nan"), 1), ("en", 2, float("inf"))]:
            with self.assertRaises(ValueError):
                draw_graphic(graphic("title"), lang, t, u)
