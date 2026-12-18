"""Compare the exported images to the spoken script in a local, offline report."""
from base64 import b64encode
from html import escape
from pathlib import Path
import subprocess

from .delivery import inspect, load
from .timeline import stamp


def review(movie, timeline, output):
    duration, chapters = inspect(movie)
    rows = load(timeline)
    if not rows or abs(rows[-1]["end"]-duration) > .05:
        raise ValueError("Timeline and export differ in length. Choose matching files")
    if len(chapters) != rows[-1]["chapter"]:
        raise ValueError("Chapter count mismatch")
    if Path(output).suffix.lower() != ".html":
        raise ValueError("Use an .html output")
    body = ["""<!doctype html><html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>镜头复核 · Picture review</title><style>
body{background:#0b1b29;color:#f2ecd9;font:18px/1.6 system-ui;margin:auto;padding:4%;max-width:1200px}
h1{font-size:30px}h2{font-size:21px;color:#ffc478;margin-top:2.5em}
article{display:grid;grid-template-columns:1fr 1fr;gap:1.3em;padding:1em 0;border-top:1px solid #415463;break-inside:avoid}
figure{margin:0}img{width:100%;display:block}small,figcaption{color:#82d8d0}
@media(max-width:660px){article{display:block}figure{margin:.8em 0}}
</style><h1>镜头与旁白 · Picture review</h1>"""]
    previous = 0
    for n, shot in enumerate(rows):
        if previous != shot["chapter"]:
            previous = shot["chapter"]
            body.append(f'<h2>{previous:02d} &nbsp;{escape(shot["heading"])}</h2>')
        start, stop = shot["voice_in"], shot["voice_out"]
        points = [start, stop]
        if "switch_at" in shot:
            points.insert(1, shot["switch_at"])
        elif shot["visual"]["kind"] != "image":
            points.insert(1, (start+stop)/2)
        text = escape(shot["text"])
        note = escape(shot["visual"].get("brief", ""))
        body.append(f'<article><div><small>#{n:04d}　{stamp(start)} → {stamp(stop)}</small>'
                    f'<p>{text}</p><p>{note}</p></div><div>')
        for a,b in zip(points,points[1:]):
            t = (a+b)/2
            jpg = subprocess.check_output([
                "ffmpeg","-nostdin","-v","error","-threads","2","-ss",f"{t:.6f}",
                "-i",str(Path(movie).resolve()),"-frames:v","1","-vf","scale=640:-2",
                "-f","image2pipe","-vcodec","mjpeg","-q:v","3","-",
            ])
            if not jpg:
                raise ValueError(f"No image at {t:.2f}s")
            encoded = b64encode(jpg).decode("ascii")
            body.append(f'<figure><img alt="{stamp(t)}" src="data:image/jpeg;base64,{encoded}">'
                        f'<figcaption>{stamp(t)}</figcaption></figure>')
        body.append("</div></article>")
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text("\n".join(body)+"</html>",encoding="utf-8")
    print(output)
