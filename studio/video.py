"""Cut illustrations on narration cues. Draw explanatory motion in scene space."""
from io import BytesIO
import subprocess
from PIL import Image, ImageDraw, ImageOps

from .delivery import asset, inspect
from .fonts import fitted, font
from .graphics import draw_graphic
from .project import frame_name
from .timeline import FPS

SIZE = (1280, 720)
ART_FPS = FPS


def plate(episode, row, lang, t):
    visual = row["visual"]
    if visual["kind"] == "image":
        key = "cutaway" if t >= row.get("switch_at", float("inf")) else "file"
        with Image.open(asset(episode, visual[key])) as im:
            return ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), SIZE,
                                Image.Resampling.LANCZOS)
    elapsed = t-row["start"]
    if visual["kind"] == "sequence":
        # Keep real motion at 24 fps. Short sequences hold their last pose.
        number = min(visual["frames"]-1,max(0,int(elapsed*FPS + 1e-6)))
        with Image.open(asset(episode,frame_name(visual,number))) as im:
            return ImageOps.fit(im.convert("RGB"), SIZE, Image.Resampling.LANCZOS)
    u = max(0., min(1., elapsed/(row["end"]-row["start"])))
    if visual["kind"] == "helios":
        from .helios_diagrams import diagram
        return diagram(visual["code"], lang, elapsed, u)
    return draw_graphic(visual, lang, elapsed, u)


def overlay(im, row, lang, caption, show_heading):
    face = "b" if lang == "zh" else "e"
    d = ImageDraw.Draw(im, "RGBA")
    if show_heading:
        heading = row["heading"]
        ft = font(20,face)
        if ft.getlength(heading) > 750:
            ft = fitted(heading,750,21,face)
        w = round(ft.getlength(heading))
        d.rectangle((44,26,150+w,68),fill=(4,20,32,215))
        d.rectangle((44,26,48,68),fill="#ffc478")
        d.text((64,46),f'{row["chapter"]:02}',font=font(20,"n"),fill="#ffc478",anchor="lm")
        d.line((108,37,108,56),fill="#54666e")
        d.text((127,46),heading,font=ft,fill="#fffaf1",anchor="lm")
    if row.get("label"):
        label = row["label"]
        ft = font(20,face)
        if ft.getlength(label) > 390:
            ft = fitted(label,390,20,face)
        w = round(ft.getlength(label))
        d.rectangle((1202-w,26,1236,68),fill=(4,20,32,215))
        d.text((1219,46),label,font=ft,fill="#ffe4b1",anchor="rm")
    if caption:
        for y in range(540,720):
            d.line((0,y,1280,y),fill=(1,9,17,round(192*((y-540)/180)**.8)))
        lines = caption.splitlines()
        size = 29 if lang == "zh" else 28
        while size>12 and max(font(size,face).getlength(s) for s in lines)>1130:
            size -= 1
        for j,line in enumerate(lines):
            d.text((640,655-39*(len(lines)-j-1)),line,fill="#fffefa",font=font(size,face),
                   stroke_width=2,stroke_fill="#081622",anchor="mm")
    return im


def images(episode, lang, shots, subs, count):
    i = k = 0
    previous = None
    for frame in range((count*ART_FPS + FPS-1)//FPS):
        t = frame / ART_FPS
        while i+1 < len(shots) and t >= shots[i]["end"]:
            i += 1
        while k < len(subs) and t >= subs[k][1]:
            k += 1
        caption = subs[k][2] if k < len(subs) and subs[k][0] <= t else ""
        row = shots[i]
        show = i != len(shots)-1
        key = (i, t >= row.get("switch_at", float("inf")), caption)
        if key != previous or row["visual"]["kind"] != "image":
            im = overlay(plate(episode,row,lang,t),row,lang,caption,show)
            buffer = BytesIO()
            im.save(buffer,"JPEG",quality=95,subsampling=0)
            encoded = buffer.getvalue()
            previous = key
        yield encoded


def film(episode, lang, directory, shots, subs, count):
    duration = count / FPS
    filters = (
        f"tpad=stop_mode=clone:stop_duration=0.25,fps={FPS},trim=end_frame={count},"
        "scale=1920:1080:flags=lanczos:out_color_matrix=bt709:out_range=limited,"
        f"setsar=1,format=yuv420p,fade=in:d=0.22,fade=out:st={duration-.92:.6f}:d=0.86"
    )
    movie = directory / "film.mp4"
    temp = directory / "rendering.mp4"
    cmd = [
        "ffmpeg","-hide_banner","-loglevel","error","-y","-threads","3","-filter_threads","4",
        "-f","image2pipe","-framerate",str(ART_FPS),"-vcodec","mjpeg","-i","-",
        "-i",str(directory / "mix.wav"),"-f","ffmetadata","-i",str(directory / "chapters.ffmeta"),
        "-map","0:v:0","-map","1:a:0","-map_metadata","2","-map_chapters","2",
        "-metadata:s:a:0","language="+("zho" if lang=="zh" else "eng"),
        "-vf",filters,"-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
        "-c:v","libx264","-threads","4","-preset","veryfast","-crf","17","-g","72",
        "-c:a","aac","-ar","48000","-b:a","192k","-movflags","+faststart",str(temp),
    ]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as process:
        with process.stdin as pipe:
            for encoded in images(episode,lang,shots,subs,count):
                pipe.write(encoded)
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode,cmd)
    actual,chapters = inspect(temp)
    if abs(actual-duration) > .05 or len(chapters) != shots[-1]["chapter"]:
        raise RuntimeError(f"Unexpected duration or chapters: {actual}, {len(chapters)}")
    temp.replace(movie)
    print(movie)
    return movie
