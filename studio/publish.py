"""Produce copy-ready publication material. No network or posting credentials."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from urllib.parse import urlsplit


COVERS = {
    "youtube": "covers/wide.jpg",
    "x": "covers/wide.jpg",
    "douyin": "covers/portrait.jpg",
    "bilibili": "covers/standard.jpg",
    "generic": "covers/square.jpg",
}


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _list(values, field):
    if not isinstance(values, list):
        raise ValueError(f"{field} must be an array of strings")
    return list(dict.fromkeys(_text(x, field) for x in values))


def _timestamp(sec):
    hours, rest = divmod(math.floor(sec), 3600)
    minutes, seconds = divmod(rest, 60)
    return (f"{hours:02d}:" if hours else "") + f"{minutes:02d}:{seconds:02d}"


def _chapters(chapters, duration):
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be positive and finite")
    rows = []
    for start, name in chapters:
        start = float(start)
        if not math.isfinite(start) or not 0 <= start < duration:
            raise ValueError(f"Chapter starts outside the film at {start}")
        if (not rows and start != 0) or (rows and start <= rows[-1]["start"]):
            raise ValueError("Chapters must start at 0 and be strictly increasing")
        title = " ".join(_text(name, "chapter title").split())
        rows.append({"start": start, "time": _timestamp(start), "title": title})
    starts = [math.floor(row["start"]) for row in rows] + [duration]
    valid = len(rows) >= 3 and all(b - a >= 10 for a, b in zip(starts, starts[1:]))
    return rows, valid


def _sources(items):
    entries = []
    for item in items:
        url = _text(item["url"], "source URL")
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError(f"Source must have a public HTTP(S) URL: {url}")
        entries.append({"title": _text(item["title"], "source title"), "url": url})
    return entries


def _hashes(tags):
    labels = (re.sub(r"[^\w]", "", t) for t in tags)
    return " ".join(dict.fromkeys("#" + label for label in labels if label))


def _blocks(*paragraphs):
    return "\n\n".join(part.strip() for part in paragraphs if part and part.strip())


def _save(folder, name, content):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(content.strip() + "\n", encoding="utf-8", newline="\n")


def write_pack(
    editorial: dict,
    lang: str,
    chapters: list[tuple[float, str]],
    duration: float,
    output: Path,
) -> None:
    """Write one language beside its covers. Chapters and duration are in seconds."""
    if lang not in ("zh", "en"):
        raise ValueError("lang must be zh or en")
    cfg = editorial[lang]
    output = Path(output)
    zh = lang == "zh"
    title = _text(cfg["title"], "title")
    alt_titles = _list(cfg.get("alternates", []), "alternates")
    titles = list(dict.fromkeys([title, *alt_titles]))
    hook = _text(cfg["hook"], "hook")
    description = _text(cfg["description"], "description")
    tags = _list(cfg["tags"], "tags")
    cover = _list(cfg["cover"], "cover")
    alt_text = _text(cfg.get("cover_alt", " · ".join(cover)), "cover_alt")
    disclosure = _text(cfg["disclosure"], "disclosure")
    short = _text(cfg.get("short_disclosure", disclosure), "short_disclosure")
    sources = _sources(editorial.get("sources", []))
    source_text = "\n".join(f"{s['title']}\n{s['url']}" for s in sources)
    source_section = (("参考资料" if zh else "Sources") + "\n" + source_text) if sources else ""
    rows, yt_valid = _chapters(chapters, duration)
    chapter_text = "\n".join(f"{s['time']} {s['title']}" for s in rows)
    index = (("章节" if zh else "Chapters") + "\n" + chapter_text) if rows else ""
    pinned = cfg.get("pinned_comment", "")
    warnings = []
    if not yt_valid:
        warnings.append(
            "YouTube 手动章节条件未满足。已保留独立章节表，并从 YouTube 简介中省略时间码。"
            if zh else "The chapter list does not meet YouTube manual chapter criteria. See chapters.txt instead."
        )
    if duration > 140:
        warnings.append(
            "X 普通账户建议上传开场预告，在回复中附正片链接。核对账户实际时长和文件大小限制。"
            if zh else "For a standard X account, use the opening teaser and reply with the full film link. Check account limits."
        )
    if duration > 900:
        warnings.append(
            "超出抖音开放平台视频发布方案的 15 分钟范围。检查创作者端权限或另剪预告。"
            if zh else "This exceeds the 15-minute Douyin Open Platform publishing workflow. Check creator access or use a teaser."
        )
    platforms = {}
    for name, image in COVERS.items():
        custom = cfg.get("platforms", {}).get(name, {})
        headline = _text(custom.get("title", title), f"{name}.title")
        detail = _text(custom.get("description", description), f"{name}.description")
        default_n = {"x": 1, "youtube": 3, "douyin": 3, "generic": 4, "bilibili": 0}[name]
        hashtags = _hashes(_list(custom.get("hashtags", tags[:default_n]), f"{name}.hashtags"))
        if name == "x":
            body = _blocks(_text(custom.get("post", hook), "x.post"), short, hashtags)
            # A warning only. X uses weighted character counts, including URL handling.
            if sum(1 if ord(c) < 0x1100 else 2 for c in body) > 280:
                warnings.append("X 文案可能过长，请在发布页核对。" if zh else "Check X post length in the composer.")
            filename = "post.txt"
        elif name == "douyin":
            body = _blocks(_text(custom.get("caption", hook), "douyin.caption"), short, hashtags)
            filename = "caption.txt"
        else:
            body = _blocks(
                hook, detail, "" if name == "youtube" and not yt_valid else index,
                disclosure, source_section, hashtags,
            )
            filename = "description.txt"
        platforms[name] = {
            "title": headline, "cover": image, "cover_alt": alt_text,
            "hashtags": hashtags, "text_file": f"{name}/{filename}", "text": body,
        }
    checklist = [
        "核对标题、封面裁切、字幕语言、素材授权及平台的 AI 内容声明选项。" if zh else
        "Check title, thumbnail crop, subtitle language, usage rights and the platform's AI disclosure settings.",
        "按发布入口核对视频版本、规格与限制。封面路径以语言目录为准。" if zh else
        "Check the selected upload, format and limits. Cover paths are relative to this language directory.",
        *warnings,
    ]
    bundle = {
        "language": lang, "duration_seconds": duration, "title": title,
        "alternates": titles[1:], "hook": hook, "description": description,
        "cover": cover, "cover_alt": alt_text, "tags": tags, "disclosure": disclosure,
        "pinned_comment": pinned, "sources": sources, "chapters": rows,
        "youtube_chapters_included": yt_valid, "platforms": platforms, "warnings": warnings,
    }
    for name, p in platforms.items():
        folder = output / name
        _save(folder, "title.txt", p["title"])
        _save(folder, Path(p["text_file"]).name, p["text"])
        _save(folder, "cover.txt", p["cover"])
        _save(folder, "alt.txt", alt_text)
        _save(folder, "hashtags.txt", p["hashtags"])
        if name not in ("x", "douyin"):
            _save(folder, "tags.txt", ", ".join(tags))
        if name in ("youtube", "bilibili", "douyin"):
            _save(folder, "pinned-comment.txt", pinned)
    _save(output, "titles.txt", "\n".join(titles))
    _save(output, "tags.txt", ", ".join(tags))
    _save(output, "chapters.txt", chapter_text)
    _save(output, "sources.txt", source_text)
    _save(output, "disclosure.txt", disclosure)
    _save(output, "checklist.txt", "\n".join("- " + s for s in checklist))
    _save(output, "metadata.json", json.dumps(bundle, ensure_ascii=False, indent=2, allow_nan=False))
