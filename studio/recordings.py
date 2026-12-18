"""Cue local recordings or designed sound effects by shot, with provenance."""
import math
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from .delivery import asset, load

KINDS = ("field", "foley", "synthesis", "archive")
BUSES = ("ambience", "action", "transition")


def catalogue(episode):
    file = episode / "sounds.json"
    if not file.is_file():
        return {}
    records = load(file)
    if not isinstance(records, dict):
        raise ValueError("sounds.json must be keyed by clip id")
    for name, r in records.items():
        for key in ("file", "kind", "creator", "source", "rights"):
            if not isinstance(r.get(key), str) or not r[key].strip():
                raise ValueError(f"{name}: document {key} in sounds.json")
        if r["kind"] not in KINDS:
            raise ValueError(f"{name}: choose field, foley, synthesis or archive")
        path = asset(episode, r["file"])
        info = sf.info(path)
        if info.channels not in [1, 2] or info.frames <= 0:
            raise ValueError(f"{name}: need a nonempty mono or stereo sound file")
        r["_path"] = path
    return records


def validate(events, records):
    if not isinstance(events, list):
        raise ValueError("sounds must be a list")
    for e in events:
        if e.get("id") not in records or e.get("bus") not in BUSES:
            raise ValueError("Unknown sound id or bus")
        for key, low, high, default in (("at",0,600,0),("gain_db",-96,6,-18),("pan",-1,1,0)):
            x = e.get(key, default)
            if type(x) not in (float, int) or not low <= x <= high:
                raise ValueError(f"Invalid {key}")


def place(bus, event, record, start, end, rate):
    """Place one event relative to the picture cut. Ring out into the next shot."""
    offset = round((start+event.get("at", 0))*rate)
    if offset < 0 or offset >= round(end*rate):
        raise ValueError(f"{event['id']} starts outside its shot")
    with sf.SoundFile(record["_path"]) as data:
        frames = math.ceil((len(bus)-offset) * data.samplerate / rate)
        x = data.read(frames, dtype="float32", always_2d=True)
        if data.samplerate != rate:
            g = math.gcd(rate, data.samplerate)
            x = resample_poly(x,rate//g,data.samplerate//g,axis=0)
    x = x[:len(bus)-offset]
    if not x.size or not np.isfinite(x).all():
        raise ValueError(f"Invalid sound {event['id']}")
    n = len(x)
    fade = min(n // 2,round(rate*.012))
    if fade:
        x[:fade] *= np.linspace(0,1,fade)[:,None]
        x[-fade:] *= np.linspace(1,0,fade)[:,None]
    pan = event.get("pan",0)
    gains = np.sqrt([1-max(0,pan),1+min(0,pan)])
    bus[offset:offset+n] += x*gains*10**(event.get("gain_db",-18)/20)


def layers(rows, records, length, rate):
    """Yield separate stereo stems one at a time to bound memory use."""
    for name in BUSES:
        bus = np.zeros((length,2),"f4")
        for row in rows:
            for event in row.get("sounds",[]):
                if event["bus"] == name:
                    place(bus,event,records[event["id"]],row["start"],row["end"],rate)
        yield name,bus
