"""Four cover dimensions from two purpose-composed, text-free key art plates."""
from pathlib import Path
import subprocess
import tempfile
from PIL import Image, ImageDraw
from .fonts import fitted

SIZES = {"wide":(1920,1080), "portrait":(1080,1920), "standard":(1440,1080), "square":(1080,1080)}


def type_layer(lang, headings, name):
    w,h = SIZES[name]
    vertical = name == "portrait"
    square = name == "square"
    im = Image.new("RGBA", (w,h))
    draw = ImageDraw.Draw(im)
    start = int(h * (.47 if vertical else .4))
    for line in range(start,h):
        alpha = int(217 * ((line-start)/(h-start))**.91)
        draw.line((0,line,w,line),fill=(2,10,24,alpha))
    ix = round(w*(.072 if vertical else .055))
    y = int(h*(.615 if vertical else .588))
    scale = min(w,h)
    face = "display" if lang=="en" else "b"
    def label(txt,x,y,width,height,ink,role,stroke=0):
        ft = fitted(txt,width,height,role)
        x0,y0,x1,y1 = ft.getbbox(txt)
        draw.text((x-x0+3,y-y0+7),txt,font=ft,fill=(4,11,19,163),stroke_width=stroke)
        draw.text((x-x0,y-y0),txt,font=ft,fill=ink,stroke_width=stroke,stroke_fill=ink)
        return x1-x0,y1-y0
    gold = "#ffbe52"
    line_h = int(scale*(.073 if vertical else .071))
    draw.rectangle((ix,y,ix+int(scale*.012),y+line_h),fill=gold)
    label(headings[0],ix+int(scale*.039),y,int(w*.78),line_h,gold,face,1)
    y+=line_h+int(scale*.038)
    ht = int(scale*(.152 if vertical else .163 if square else .18))
    label(headings[1],ix,y,int(w*(.86 if vertical or square else .84)),ht,"#fff6df",face,2 if lang=="zh" else 1)
    return im


def make_covers(wide,portrait,lang,headings,output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    if not isinstance(headings,list) or len(headings)!=2 or any(not x.strip() or "\n" in x for x in headings):
        raise ValueError("Specify two nonempty single-line cover headlines")
    with tempfile.TemporaryDirectory() as tmp:
        layer=Path(tmp)/"type.png"
        for label,(w,h) in SIZES.items():
            asset=portrait if label in ("portrait","square") else wide
            type_layer(lang,headings,label).save(layer)
            crop_y="(ih-oh)*0.23" if label=="square" else "(ih-oh)*0.5"
            vf=(f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop={w}:{h}:(iw-ow)/2:{crop_y},setsar=1[art];[art][1:v]overlay=format=rgb,format=yuvj444p")
            subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(Path(asset).resolve()),
                "-i",str(layer),"-filter_complex",vf,"-q:v","2","-frames:v","1",str(output/(label+".jpg"))],check=True)
