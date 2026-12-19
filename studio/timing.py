"""Check the rendered edit against its own timeline and build a local listening page."""
import json
from pathlib import Path
from statistics import median
import subprocess

from .delivery import inspect, load, read
from .project import LANGUAGES
from .timeline import FPS, stamp

# A chapter offset and a clip offset can round differently when converted to seconds.
EPS = 1e-6


def check_edit(rows, duration, chapters, lang):
    """Return the expected Studio SRT. Measure timing without grading creative choices."""
    if not rows or abs(rows[-1]["end"] - duration) > .05:
        raise ValueError(f"{lang}: timeline and movie duration differ")
    previous = 0.
    headings = []
    subtitles = []
    for i, row in enumerate(rows):
        label = f"{lang} shot {i:04}"
        start, a, b, end = (row[k] for k in ("start", "voice_in", "voice_out", "end"))
        if abs(start - previous) > EPS or start < 0 or not start - EPS <= a < b <= end + EPS:
            raise ValueError(f"{label}: picture or voice bounds do not match")
        previous = end
        if row["chapter"] == len(headings) + 1:
            headings.append((start, row["heading"]))
        if not headings or row["chapter"] != len(headings) or row["heading"] != headings[-1][1]:
            raise ValueError(f"{label}: inconsistent chapter order or title")
        if "switch_at" in row and not a < row["switch_at"] < b:
            raise ValueError(f"{label}: cutaway outside the voice")
        for event in row.get("sounds", []):
            if not 0 <= event.get("at", 0) < end - start:
                raise ValueError(f"{label}: sound outside the picture")
        last = start
        if not row.get("captions"):
            raise ValueError(f"{label}: missing captions in timeline.json. Rebuild with the current studio.")
        for t, u, text in row["captions"]:
            if not last - EPS <= t < u <= end + EPS or not text.strip():
                raise ValueError(f"{label}: overlapping, empty or misplaced caption")
            subtitles.append(f"{len(subtitles)+1}\n{stamp(t)} --> {stamp(u)}\n{text}")
            last = u
    if len(chapters) != len(headings) or any(
        abs(t - u) > .002 or name != title
        for (t, name), (u, title) in zip(chapters, headings)
    ):
        raise ValueError(f"{lang}: chapter starts or titles differ from the movie")
    return "\n\n".join(subtitles)


def summary(rows):
    """Expose only the text and times needed by the offline page."""
    cues = []
    chapters = []
    for i, row in enumerate(rows):
        start, end = row["start"], row["end"]
        if row["chapter"] > len(chapters):
            chapters.append(dict(name=row["heading"], index=i, lengths=[]))
        chapters[-1]["lengths"].append(end - start)
        marks = []
        if "switch_at" in row:
            marks.append([row["switch_at"], "换镜"])
        for event in row.get("sounds", []):
            marks.append([start + event.get("at", 0), event["id"]])
        # A shorter frame sequence intentionally holds its final pose in video.plate.
        v = row["visual"]
        if v["kind"] == "sequence":
            still = start + v["frames"] / FPS
            if end - still >= 1 / FPS:
                marks.append([still, f"尾帧延续 {end-still:.2f} s"])
        cues.append(dict(start=start, end=end, voice=max(start, row["voice_in"]), stop=min(end, row["voice_out"]),
                         text=row["text"], chapter=row["chapter"], marks=sorted(marks),
                         captions=row["captions"]))
    for c in chapters:
        lengths = c.pop("lengths")
        c.update(count=len(lengths), duration=sum(lengths), median=median(lengths))
    return dict(chapters=chapters, cues=cues)


def timing(root, lang="both", decode=False):
    languages = LANGUAGES if lang == "both" else (lang,)
    if not set(languages) <= set(LANGUAGES):
        raise ValueError("Expected zh, en or both")
    data = {}
    order = None
    for language in languages:
        folder = root / language
        movie = folder / "film.mp4"
        rows = load(folder / "timeline.json")
        duration, chapters = inspect(movie)
        expected = check_edit(rows, duration, chapters, language)
        if read(folder / "subtitles.srt").rstrip("\n") != expected:
            raise ValueError(f"{language}: subtitles.srt differs from timeline.json")
        layout = [(row["chapter"], row.get("key")) for row in rows]
        if order is not None and order != layout:
            raise ValueError("Bilingual cue order differs. Check chapters, counts and keys, or use --lang.")
        order = layout
        if decode:
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-i", str(movie.resolve()),
                            "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
        data[language] = summary(rows)
        print(f"{language}  {len(chapters)} chapters  {len(rows)} cues  {duration:.3f} s")
    template = Path(__file__).resolve().parents[1] / "templates" / "timing.html"
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    output = root / ("timing.html" if lang == "both" else f"timing-{lang}.html")
    output.write_text(read(template).replace("__EDITS__", payload), encoding="utf-8")
    print(output)
    return output
