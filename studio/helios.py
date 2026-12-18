"""Rebuild the locked Helios 522 edit from portable art, timings and a final mix."""
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .fonts import font
from .helios_diagrams import diagram

FPS = 24
ANIMATION_FPS = 8
TITLES = {
    "zh": "太阳神航空 522 号航班 · 万米高空的沉默",
    "en": "Helios 522 | Silence over the Aegean",
}

# The subtitle renderer works in the art's native coordinate system.
ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: CN,{body},36,&H00FFFFFF,&H00FFFFFF,&H180F0C07,&H70000000,1,0,0,0,100,100,0,0,1,1.6,1,2,30,30,43,1
Style: EN,{latin},39,&H00FFFFFF,&H00FFFFFF,&H180F0C07,&H70000000,0,0,0,0,100,100,0,0,1,1.6,1,2,28,28,42,1
Style: Tag,{mono},21,&H00FFFEF5,&H00FFFFFF,&H45150F0A,&H00000000,1,0,0,0,100,100,1,0,1,0,0,7,0,0,0,1
Style: Info,{body},22,&H00FFFEF5,&H00FFFFFF,&H65150905,&H00000000,1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
Style: Data,{mono},34,&H0089D6FF,&H00FFFFFF,&H66130F09,&H30000000,1,0,0,0,100,100,1,0,1,1,1,7,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""

LABELS = {
    (0, '01'): ('11:24    爱琴海上空', '11:24    Over the Aegean'),
    (0, '02'): ('希腊空军   /   F-16', 'Hellenic Air Force   /   F-16'),
    (0, '03'): ('11:32    机长座位空着', '11:32    Captain’s seat vacant'),
    (0, '17'): ('约 11:49    第十圈', 'About 11:49    Tenth circuit'),
    (1, '05'): ('04:25    拉纳卡机场', '04:25    Larnaca Airport'),
    (1, '21'): ('维修记录', 'The technical log'),
    (1, '07'): ('地面气密性测试', 'Ground leak check'),
    (2, 'window'): ('巡航中的客舱', 'The cabin at cruise'),
    (3, '08'): ('115 名乘客   /   6 名机组成员', '115 passengers   /   6 crew'),
    (3, '09'): ('起飞前准备', 'Preflight preparation'),
    (3, '10'): ('09:07    拉纳卡起飞', '09:07    Departure from Larnaca'),
    (4, '11'): ('机组联络运行中心', 'The crew calls operations'),
    (4, '12'): ('地面工程师', 'On the ground'),
    (5, '16'): ('客舱高度约 14,000 英尺', 'Cabin altitude   /   14,000 ft'),
    (6, '11'): ('缺氧   /   判断力受损', 'Hypoxia   /   Impaired judgment'),
    (6, '03'): ('调查组的推断', 'The board’s assessment'),
    (7, '13'): ('空中交通管制', 'Air traffic control'),
    (7, '14'): ('11:24    双机拦截', '11:24    Interception'),
    (8, '03'): ('11:32    来自战斗机的报告', '11:32    Report from the fighter'),
    (9, '15'): ('飞机离开等待航线', 'Leaving the hold'),
    (9, '02'): ('约 7,000 英尺', 'Approximately 7,000 ft'),
    (9, '20'): ('12:03    希腊格拉马蒂科附近', '12:03    Near Grammatiko, Greece'),
    (10, '22'): ('事故调查', 'The investigation'),
    (10, '10'): ('验证飞行示意', 'Reconstruction flight'),
    (11, '07'): ('维修与交接', 'Maintenance and handover'),
}

FIRST_ANGLES = {
    (0, 1): '14',
    (0, 3): '25',
    (5, 0): '01',
    (5, 6): '16',
    (6, 0): '01',
}

CUTAWAYS = {
    (0, 1): '02',
    (0, 3): '26',
    (0, 5): '18',
    (1, 2): '06',
    (1, 3): '07',
    (4, 4): '12',
    (5, 0): '16',
    (5, 6): '25',
    (6, 6): '19',
    (7, 1): '15',
    (7, 5): '02',
    (8, 2): '18',
    (8, 5): '17',
    (9, 1): '19',
    (10, 0): '03',
    (10, 2): '22',
    (11, 0): '21',
    (11, 5): '19',
}

# Normalized focal points for the tighter, static cut on selected long shots.
FOCUS = {
    "01": (.50, .46), "02": (.69, .50), "03": (.70, .55),
    "05": (.47, .65), "06": (.64, .56), "07": (.52, .25),
    "08": (.46, .61), "09": (.54, .36), "10": (.49, .42),
    "11": (.45, .34), "12": (.38, .52), "13": (.68, .62),
    "14": (.62, .44), "15": (.43, .55), "16": (.48, .44),
    "17": (.54, .50), "18": (.52, .48), "19": (.51, .43),
    "21": (.35, .62), "22": (.36, .62),
}


def _stamp(t: float) -> str:
    n = round(t * 100)
    return f"{n // 360000}:{n // 6000 % 60:02}:{n // 100 % 60:02}.{n % 100:02}"


def _overlay(chapter: dict, lang: str) -> str:
    """Time the captions, locator labels and navigation separately."""
    num = chapter["num"]
    duration = chapter["duration"]
    english = lang == "en"
    body = font(22, "e" if english else "b").getname()[0]
    mono = font(21, "n").getname()[0]
    latin = font(39, "l").getname()[0]
    if latin == "Segoe UI":
        latin = "Segoe UI Semibold"
    lines = [ASS_HEADER.format(body=body, mono=mono, latin=latin)]

    def event(start, stop, text, style="Tag", layer=1):
        lines.append(
            f"Dialogue: {layer},{_stamp(start)},{_stamp(stop)},{style},,0,0,0,,{text}\n"
        )

    def rect(x, y, w, h, color, alpha, start, stop):
        event(
            start, stop,
            r"{\an7\pos(0,0)\bord0\shad0\p1\c&H" + color + r"&\alpha&H" + alpha
            + "&}m " + f"{x} {y} l {x+w} {y} {x+w} {y+h} {x} {y+h}",
            layer=0,
        )

    # Both navigation bars disappear with the cut to the sunset runway.
    end = chapter["shots"][-1][0] if num == 11 else duration
    rect(37, 27, 554 if english else 444, 42, "20190A", "22", 0, end)
    rect(37, 27, 5, 42, "71BFFF", "00", 0, end)
    event(0, end, r"{\pos(57,37)\c&H8DD0FF&}HCY 522  /  " + f"{num+1:02}")
    event(0, end, r"{\pos(247,35)}" + chapter["title"], "Info")
    rect(1001, 27, 237, 42, "20190A", "2A", 0, end)
    notice = "RECONSTRUCTION" if english else "画面与音效为模拟重现"
    event(0, end, r"{\an5\pos(1120,48)\fs18}" + notice, "Tag" if english else "Info")

    for a, b, caption in chapter["subs"]:
        event(a, b, caption.replace("\n", r"\N"), "EN" if english else "CN", 3)

    for a, b, tag in chapter["shots"]:
        if not (tag.isdigit() or tag == "window"):
            continue
        for j in range(36):
            alpha = round(255 - 208 * min(1, j / 23) ** 1.35)
            rect(0, 540 + j * 5, 1280, 5, "180E04", f"{alpha:02X}", a, b)
        label = LABELS.get((num, tag))
        if label:
            words = label[english]
            width = min(532, round(font(24, "e" if english else "b").getlength(words)) + 55)
            start, stop = a + .52, min(b - .16, a + 5.13)
            rect(50, 491, width, 52, "20190A", "19", start, stop)
            rect(50, 491, 5, 52, "71BFFF", "00", start, stop)
            event(start, stop, r"{\pos(72,502)\fs25}" + words, "Info")

    if num == 11:
        start, stop = end + 1, duration - 2.16
        dedication = "In memory of the 121 people on board" if english else "纪念机上的 121 人"
        event(start, stop, r"{\an5\pos(640,289)\fs60\bord2\fad(1500,900)}14  AUG  2005", "Data")
        event(start, stop, r"{\an5\pos(640,366)\fs36\bord2\fad(1500,900)}" + dedication, "Info")
    return "".join(lines)


def _cue_time(chapter, j, lang, default):
    """Cut at the spoken subject, using each language's own caption times."""
    key = chapter["num"], j
    indices = {
        (0, 1): (3, 5), (0, 2): (5, 7), (0, 3): (7, 9),
        (3, 0): (1, 1), (6, 0): (1, 1), (5, 6): (-1, -1),
    }
    if key in indices:
        index = indices[key][lang == "en"]
        return chapter["subs"][index][0] - .06
    if key == (0, 5):
        return chapter["chair"]
    if key == (5, 0):
        return chapter["mask"]
    return default


def _detail(path, angle):
    x, y = FOCUS[angle]
    left = int(max(0, min(1280 - 944, 1280 * x - 472)))
    top = int(max(0, min(720 - 530, 720 * y - 265)))
    return subprocess.check_output([
        "ffmpeg", "-v", "error", "-nostdin", "-i", str(path),
        "-vf", f"crop=944:530:{left}:{top},scale=1280:720:flags=lanczos,setsar=1",
        "-frames:v", "1", "-q:v", "1", "-c:v", "mjpeg", "-f", "image2pipe", "-",
    ])


def _frames(art, chapter, lang):
    """Yield JPEG frames at the reference animation rate, including spoken cutaways."""
    fps = ANIMATION_FPS
    for j, (a, b, tag) in enumerate(chapter["shots"]):
        frames = range(round(a * fps), round(b * fps))
        if not (tag.isdigit() or tag == "window"):
            for i in frames:
                t = max(0, i / fps - a)
                image = diagram(tag, lang, t, t / (b - a))
                buffer = BytesIO()
                image.save(buffer, format="JPEG", quality=93, subsampling=0)
                yield buffer.getvalue()
            continue

        key = chapter["num"], j
        angle = FIRST_ANGLES.get(key, {"window": "19", "04": "25"}.get(tag, tag))
        path = art / f"frame{angle}.jpg"
        first = second = path.read_bytes()
        if key in CUTAWAYS:
            second = (art / f"frame{CUTAWAYS[key]}.jpg").read_bytes()
        elif b - a > 6.4 and angle in FOCUS:
            second = _detail(path, angle)
        change = round(fps * _cue_time(chapter, j, lang, a + (b - a) * .55))
        for i in frames:
            yield first if i < change else second


def _probe(path, stream, fields):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", stream,
        "-show_entries", "stream=" + fields, "-of", "json", str(path),
    ]))
    if not info.get("streams"):
        raise ValueError(f"Missing stream {stream} in {path}")
    return info["streams"][0]


def _encode(work, art, chapter, lang):
    num = chapter["num"]
    duration = chapter["duration"]
    count = round(duration * FPS)
    name = f"chapter{num}"
    (work / f"{name}.ass").write_text(_overlay(chapter, lang), encoding="utf-8-sig")
    lead, fade = {9: (2, 1.85), 11: (1.4, 1.35)}.get(num, (.42, .38))
    filters = (
        "tpad=stop_mode=clone:stop_duration=0.5,"
        "scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=limited,"
        f"setsar=1,format=yuv420p,fps={FPS},ass={name}.ass:fontsdir=fonts,"
        f"fade=in:d=0.38,fade=out:st={duration-lead:.6f}:d={fade}"
    )
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", "3",
        "-filter_threads", "4", "-f", "image2pipe", "-framerate", str(ANIMATION_FPS),
        "-vcodec", "mjpeg", "-i", "-", "-an", "-vf", filters, "-frames:v", str(count),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-threads", "4",
        "-pix_fmt", "yuv420p", "-g", "72", "-video_track_timescale", "24000", f"{name}.mp4",
    ]
    with subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE) as process:
        with process.stdin as pipe:
            for frame in _frames(art, chapter, lang):
                pipe.write(frame)
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, cmd)
    got = int(_probe(work / f"{name}.mp4", "v:0", "nb_frames")["nb_frames"])
    if got != count:
        raise RuntimeError(f"{name} expected {count} frames, encoded {got}")


def _mux(work, chapters, lang, audio, codec):
    metadata = [";FFMETADATA1", "title=" + TITLES[lang]]
    playlist = ["ffconcat version 1.0"]
    start = 0
    for chapter in chapters:
        count = round(chapter["duration"] * FPS)
        playlist.extend([f"file chapter{chapter['num']}.mp4", f"duration {count/FPS:.9f}"])
        metadata.extend([
            "[CHAPTER]", f"TIMEBASE=1/{FPS}", f"START={start}", f"END={start+count}",
            "title=" + chapter["title"],
        ])
        start += count
    (work / "edit.txt").write_text("\n".join(playlist) + "\n", encoding="utf-8")
    (work / "chapters.txt").write_text("\n".join(metadata) + "\n", encoding="utf-8")
    audio_args = ["-c:a", "copy"] if codec == "aac" else ["-c:a", "aac", "-b:a", "192k"]
    subprocess.run([
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "concat", "-i", "edit.txt",
        "-i", str(audio), "-f", "ffmetadata", "-i", "chapters.txt",
        "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "2", "-map_chapters", "2",
        "-metadata:s:a:0", "language=" + ("zho" if lang == "zh" else "eng"),
        "-c:v", "copy", *audio_args, "-movflags", "+faststart", "film.mp4",
    ], cwd=work, check=True)


def rebuild(project: Path, lang: str, audio: Path, output: Path, preview: bool = False) -> Path:
    """Render the first chapter or the full film using a duration-matched premix."""
    if lang not in TITLES:
        raise ValueError("Expected language 'zh' or 'en'")
    project = Path(project).resolve()
    audio = Path(audio).resolve(strict=True)
    output = Path(output).resolve()
    if output.suffix.lower() != ".mp4" or output == audio:
        raise ValueError("Choose a separate .mp4 output file")
    chapters = [
        json.loads((project / "timing" / f"{lang}{i}.tim").read_text(encoding="utf-8-sig"))
        for i in range(1 if preview else 12)
    ]
    total = sum(chapter["duration"] for chapter in chapters)
    track = _probe(audio, "a:0", "codec_name,duration")
    actual = float(track["duration"])
    if abs(actual - total) > .10:
        raise ValueError(f"{lang} mix lasts {actual:.3f}s, expected {total:.3f}s")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="helios-", dir=output.parent) as folder:
        work = Path(folder)
        (work / "fonts").mkdir()
        for key in ("STUDIO_CJK_FONT", "STUDIO_LATIN_FONT"):
            if os.environ.get(key):
                path = Path(os.environ[key]).expanduser()
                shutil.copyfile(path, work / "fonts" / (key + path.suffix))
        for chapter in chapters:
            print(f"{lang} {chapter['num'] + 1}/{len(chapters)}", flush=True)
            _encode(work, project / "art", chapter, lang)
        _mux(work, chapters, lang, audio, track["codec_name"])
        (work / "film.mp4").replace(output)
    return output
