"""Font selection shared by scene graphics and publication typography."""
from functools import lru_cache
import os
from pathlib import Path

from PIL import ImageFont

ROOTS = [
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
    Path("/usr/share/fonts/opentype/noto"), Path("/usr/share/fonts/truetype/noto"),
    Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts"),
    Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"),
]
NAMES = {
    "b": ["msyhbd.ttc", "NotoSansCJK-Bold.ttc", "NotoSansSC-Bold.ttf", "PingFang.ttc"],
    "r": ["msyh.ttc", "NotoSansCJK-Regular.ttc", "NotoSansSC-Regular.ttf", "PingFang.ttc"],
    "e": ["segoeuib.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"],
    "l": ["segoeui.ttf", "Arial.ttf", "DejaVuSans.ttf"],
    "g": ["georgia.ttf", "Georgia.ttf", "DejaVuSerif.ttf"],
    "i": ["georgiai.ttf", "Georgia Italic.ttf", "DejaVuSerif-Italic.ttf"],
    "n": ["consolab.ttf", "Menlo.ttc", "DejaVuSansMono-Bold.ttf"],
    "display": ["impact.ttf", "Impact.ttf", "DejaVuSansCondensed-Bold.ttf", "DejaVuSans-Bold.ttf"],
}


@lru_cache(None)
def locate(name):
    env_name = "STUDIO_CJK_FONT" if name in ("b", "r") else "STUDIO_LATIN_FONT"
    if os.environ.get(env_name):
        return Path(os.environ[env_name]).expanduser().resolve()
    for leaf in NAMES[name]:
        for root in ROOTS:
            if (root / leaf).is_file():
                return root / leaf
    if name != "b":
        return locate("b")
    raise FileNotFoundError("Install Noto Sans CJK or set STUDIO_CJK_FONT to a .ttf/.otf/.ttc")


@lru_cache(240)
def font(sz, name="b"):
    path = locate(name)
    index = int(os.environ.get("STUDIO_CJK_INDEX", "2" if path.name.startswith("NotoSansCJK") else "0")) if name in ("b","r") else 0
    return ImageFont.truetype(str(path), max(1, int(sz)), index=index)


def fitted(label, width, height, face):
    lo, hi = 1, int(height * 2)
    while lo < hi:
        size = (lo + hi + 1) // 2
        a,b,c,d = font(size,face).getbbox(label)
        if c - a <= width and d - b <= height:
            lo = size
        else:
            hi = size - 1
    return font(lo,face)
