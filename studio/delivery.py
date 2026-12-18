"""Build publicity files from the actual export, never inferred script timings."""
import json
from pathlib import Path
import shutil
import subprocess

from .covers import make_covers
from .publish import write_pack


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def load(path):
    return json.loads(read(path))


def asset(folder, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError(f"Use an episode-relative filename: {name!r}")
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError(f"Asset missing or outside the episode: {name}")
    return path


def inspect(movie):
    movie = Path(movie).resolve(strict=True)
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-of", "json", "-show_chapters", "-show_format",
        "-show_streams", str(movie),
    ]))
    if not {"audio", "video"} <= {s["codec_type"] for s in info["streams"]}:
        raise ValueError("The master needs both video and audio")
    chapters = [(float(c["start_time"]), c.get("tags", {}).get("title", "")) for c in info["chapters"]]
    return float(info["format"]["duration"]), chapters


def package(episode, lang, movie, output, subtitles=None, chapters_file=None):
    duration, chapters = inspect(movie)
    if chapters_file:
        chapters = [(float(c["start"]), c["title"]) for c in load(chapters_file)]
    if not chapters:
        raise ValueError("No chapters. Supply --chapters with a JSON list of {start, title} entries")
    art = load(episode / "project.json")["art"]
    editorial = load(episode / "editorial.json")
    write_pack(editorial, lang, chapters, duration, output)
    make_covers(asset(episode, art["wide"]), asset(episode, art["portrait"]),
                lang, editorial[lang]["cover"], output / "covers")
    if subtitles:
        target = output / "subtitles.srt"
        if subtitles.resolve() != target.resolve():
            shutil.copyfile(subtitles, target)
    print(f"{lang}  {duration:.2f} s  {len(chapters)} chapters  {output}")
