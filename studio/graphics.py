"""Bilingual animated diagrams. Only y=78…557 is drawn over the base colour."""
from functools import lru_cache
from math import cos, isfinite, pi, sin, tau
import re

from PIL import Image, ImageColor, ImageDraw

from .fonts import font


DARK, PANEL, DIM = "#0a1b2a", "#122d40", "#395569"
PAPER, CYAN, GOLD, MUTED = "#fff4d9", "#77d6cd", "#ffc478", "#adc2cb"
TOP, HEIGHT = 78, 480


def validate_graphic(visual: dict) -> None:
    """Require the same semantic structure in both cuts."""
    if not isinstance(visual, dict) or visual.get("kind") not in ("title", "steps", "compare"):
        raise ValueError("Expected a title, steps or compare graphic")
    kind = visual["kind"]
    titles = visual.get("title")
    items = visual.get("items", {"en": [], "zh": []})
    for lang in ("zh", "en"):
        title = titles.get(lang) if isinstance(titles, dict) else None
        if not isinstance(title, str) or not title.strip():
            raise ValueError(f"Missing graphic title.{lang}")
        words = items.get(lang) if isinstance(items, dict) else None
        if not isinstance(words, list) or any(not isinstance(s, str) or not s.strip() for s in words):
            raise ValueError(f"Expected a list of non-empty strings in items.{lang}")
        if kind == "compare" and len(words) != 2:
            raise ValueError("A comparison needs exactly two items")
        if kind == "steps" and not 2 <= len(words) <= 4:
            raise ValueError("A sequence needs two to four steps")
    if len(items["zh"]) != len(items["en"]):
        raise ValueError("The two languages must have the same number of items")


def _ease(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def _mix(a, b, p):
    return tuple(round(x + (y - x) * p)
                 for x, y in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


@lru_cache(160)
def _label(text, face, size, width, height, max_lines, left):
    """Cache a high-resolution glyph mask. Wrap at words or CJK characters."""
    text = re.sub(r"[\r\n\t]+", " ", text.strip())
    tokens = re.findall(r"\s+|[A-Za-z0-9À-ž][A-Za-z0-9À-ž’'./%-]*|.", text)
    for i in range(len(tokens) - 1, 0, -1):
        if tokens[i][0] in "，。、！？：；】）》”％,.;!?)":
            tokens[i - 1] += tokens.pop(i)

    def layout(px, limit=width):
        ft = font(px, face)
        lines = [""]
        for token in tokens:
            line = (lines[-1] + token).lstrip()
            if ft.getlength(line.rstrip()) > 2 * limit and lines[-1]:
                lines.append(token.strip())
                if len(lines) > max_lines:
                    return None
            else:
                lines[-1] = line
        lines = [s.strip() for s in lines]
        boxes = [ft.getbbox(s) for s in lines]
        w = max(r - l for l, _, r, _ in boxes)
        pitch = max(round(px * 1.2), max(b - t for _, t, _, b in boxes) + 2)
        h = pitch * (len(lines) - 1) + boxes[-1][3] - boxes[0][1]
        if w <= limit * 2 and 0 < h <= height * 2:
            return ft, lines, boxes, w, h, pitch

    lo, hi, best = 1, size * 2, None
    while lo <= hi:
        mid = (lo + hi) // 2
        result = layout(mid)
        if result:
            best, lo = result, mid + 1
        else:
            hi = mid - 1
    if best is None:
        raise ValueError("Shorten the graphic label")
    # Balance line lengths without reducing the type size or adding a line.
    if len(best[1]) > 1:
        lo, hi = 1, width - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            result = layout(best[0].size, mid)
            if result and len(result[1]) <= len(best[1]):
                best, hi = result, mid - 1
            else:
                lo = mid + 1
    ft, lines, boxes, w, h, pitch = best
    mask = Image.new("L", (w, h))
    ink = ImageDraw.Draw(mask)
    for row, (line, (l, _, r, _)) in enumerate(zip(lines, boxes)):
        x = 0 if left else (w - (r - l)) // 2
        ink.text((x - l, row * pitch - boxes[0][1]), line, font=ft, fill=255)
    return mask


@lru_cache(1)
def _paper():
    field = Image.new("RGB", (2560, HEIGHT * 2), DARK)
    pen = ImageDraw.Draw(field)
    for x in range(40, 1280, 40):
        for y in range(120, 550, 40):
            a, b = 2 * x, 2 * (y - TOP)
            pen.ellipse((a - 2, b - 2, a + 2, b + 2), "#193448")
    return field


def _point(x, y):
    return round(2 * x), round(2 * (y - TOP))


class _Plate:
    """Draw at twice the delivery resolution to antialias the small moving parts."""

    def __init__(self, lang, t, u):
        self.image = _paper().copy()
        self.pen = ImageDraw.Draw(self.image)
        self.face = "e" if lang == "en" else "b"
        self.t, self.u = t, u

    def text(self, s, x, y, size, width, height, color=PAPER, lines=1, face=None, left=False):
        mask = _label(s, face or self.face, size, width, height, lines, left)
        a, b = _point(x, y)
        self.image.paste(color, (a if left else a - mask.width // 2, b - mask.height // 2), mask)

    def line(self, points, color=DIM, width=1):
        self.pen.line([_point(x, y) for x, y in points], color, width=round(width * 2))

    def dot(self, x, y, r, fill=None, edge=None, width=1):
        self.pen.ellipse([_point(x-r, y-r), _point(x+r, y+r)], fill, edge, round(width * 2))

    def ticks(self, x, y, r, count, color):
        for j in range(count):
            a = j * tau / count
            length = 9 if j % 5 == 0 else 4
            self.line([(x + k * cos(a), y + k * sin(a)) for k in (r, r + length)], color)

    def title(self, title, items):
        # Orthographic projection of a rotating graticule, with the near and
        # far halves of the orbital path drawn on opposite sides of the sphere.
        x, y, r = 265, 318, 127
        self.dot(x, y, 179, edge="#25465b")
        self.ticks(x, y, 165, 120, DIM)
        tilt, spin = -.38, .15 * self.t + .45 * self.u

        def rotate(a, b):
            return x + a * cos(tilt) - b * sin(tilt), y + a * sin(tilt) + b * cos(tilt)

        def orbit(q):
            return rotate(212 * cos(q), 43 * sin(q))

        self.line([orbit(i * pi / 120) for i in range(120, 241)], GOLD, 2)
        self.dot(x, y, r, PANEL, CYAN, 2)
        for j in range(-4, 5):
            latitude = j * pi / 10
            self.line([rotate(r * cos(latitude) * sin(k * pi / 80), r * sin(latitude))
                       for k in range(-40, 41)], DIM if j else CYAN, 1)
        for j in range(10):
            longitude = (j * pi / 10 + spin) % pi - pi / 2
            self.line([rotate(r * sin(longitude) * cos(k * pi / 80), r * sin(k * pi / 80))
                       for k in range(-40, 41)], "#407185")
        self.line([rotate(0, -151), rotate(0, 151)], MUTED, 1)
        for pole in (-151, 151):
            self.dot(*rotate(0, pole), 5, CYAN)
        self.line([orbit(i * pi / 120) for i in range(121)], GOLD, 2)
        q = pi * (.90 - .79 * _ease(self.u))
        self.dot(*orbit(q), 11, DARK, GOLD, 2)
        self.dot(*orbit(q), 6, GOLD)
        top = 292 if items else 318
        self.text(title, 520, top + 9 * (1 - _ease(self.u * 5)), 76, 690, 212,
                  lines=3, face="g" if self.face == "e" else "b", left=True)
        self.line([(520, top - 131), (587 + 113 * _ease(self.u * 3), top - 131)], GOLD, 4)
        if items:
            self.text("   ·   ".join(items), 520, 466, 32, 690, 90, CYAN, 2,
                      face="l" if self.face == "e" else "r", left=True)

    def dial(self, x, y, label, accent, progress):
        ring = _mix(DIM, accent, progress)
        self.dot(x, y, 77, DARK, "#26495c")
        self.ticks(x, y, 65, 60, ring)
        self.dot(x, y, 58, PANEL, ring, 2)
        self.text(label, x, y, 57, 90, 55, _mix(MUTED, accent, progress), face="n")
        angle = .72 * self.t + .65 * self.u - 1.1 + x * .004
        trail = [(x + 77 * cos(angle - i * .035), y + 77 * sin(angle - i * .035))
                 for i in range(26)]
        self.line(trail, ring, 2)
        self.dot(*trail[0], 4.5, ring)

    def steps(self, items):
        count, y = len(items), 294
        spacing = min(510, 1184 / count)
        xs = [640 + spacing * (j - (count - 1) / 2) for j in range(count)]
        for j, x in enumerate(xs):
            phase = self.u * count - j
            lit = _ease((phase + .19) / .32) if j else 1
            if j + 1 < count:
                a, b = x + 90, xs[j + 1] - 90
                pos = a + (b - a) * _ease((phase - .39) / .51)
                self.line([(a, y), (b, y)], DIM, 2)
                if pos > a:
                    self.line([(a, y), (pos, y)], CYAN, 3)
                c = _mix(DIM, CYAN, _ease((phase - .70) / .20))
                self.line([(b-11, y-9), (b, y), (b-11, y+9)], c, 3)
                if a < pos < b:
                    self.dot(pos, y, 5, GOLD)
            self.dial(x, y, f"{j+1:02}", GOLD, lit)
            self.text(items[j], x, 456 + (1 - lit) * 6, 36, int(spacing - 30), 132,
                      _mix(MUTED, PAPER, lit), 3)

    def compare(self, items):
        # Equally sized lenses convey two alternatives without implying a ratio.
        x, y = 640, 294
        for j, (label, accent, sign) in enumerate(zip(items, [CYAN, GOLD], [-1, 1])):
            cx = x + sign * 291
            lit = _ease((self.u - j * .32 + .07) / .26)
            self.line([(x, y), (cx, y)], DIM, 2)
            self.line([(x, y), (x + sign * 214 * lit, y)], accent, 3)
            self.dial(cx, y, "AB"[j], accent, lit)
            self.text(label, cx, 453, 39, 520, 136, _mix(MUTED, PAPER, lit), 3)
        self.line([(x, 203), (x, 517)], "#26495c")
        corners = [(x, y - 24), (x + 18, y), (x, y + 24), (x - 18, y)]
        self.pen.polygon([_point(*p) for p in corners], PANEL)
        self.line([corners[-1], *corners], MUTED, 2)
        self.dot(x, y, 5, PAPER)


def draw_graphic(visual: dict, lang: str, t: float, u: float) -> Image.Image:
    """Return an independent RGB frame at elapsed seconds t and normalized progress u."""
    validate_graphic(visual)
    if lang not in ("zh", "en") or not (isfinite(t) and isfinite(u)):
        raise ValueError("Expected zh or en and finite animation times")
    frame = _Plate(lang, max(t, 0), max(0, min(1, u)))
    title = visual["title"][lang]
    items = visual.get("items", {}).get(lang, [])
    if visual["kind"] == "title":
        frame.title(title, items)
    else:
        frame.text(title, 640, 136, 48, 1136, 94, lines=2)
        if visual["kind"] == "steps":
            frame.steps(items)
        else:
            frame.compare(items)
    final = Image.new("RGB", (1280, 720), DARK)
    final.paste(frame.image.resize((1280, HEIGHT), Image.Resampling.LANCZOS), (0, TOP))
    return final
