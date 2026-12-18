"""Offline documentary scoring. Time is in seconds. All audio is 24 kHz float32."""

from functools import lru_cache
from pathlib import Path
import re

import numpy as np
from scipy import ndimage, signal
import soundfile as sf


RATE = 24_000
MOODS = ("mystery", "investigation", "explain", "tension", "silence", "memorial", "resolve")
SFX = ("none", "air", "click", "chime", "radio", "alarm", "impact", "swell")

# MIDI voicings for contrabass, lower cello, upper cello, violin and piano.
_CHORDS = (
    (38, 45, 53, 64, 69), (34, 41, 50, 60, 65), (41, 48, 57, 64, 69),
    (36, 43, 52, 62, 67), (31, 43, 53, 58, 69), (33, 45, 52, 61, 67),
    (38, 45, 53, 62, 65), (34, 46, 53, 57, 64), (36, 43, 51, 62, 67),
    (31, 38, 50, 57, 65), (38, 45, 54, 64, 69),
)
# Phrase length, target amplitude before dialogue ducking, chord progression.
_PALETTE = {
    "mystery": (6.5, .035, (0, 7, 4, 5, 0, 1, 9, 5)),
    "investigation": (6.35, .029, (0, 1, 4, 0, 7, 5, 0, 8)),
    "explain": (6.0, .024, (2, 3, 9, 1, 2, 3, 0, 5)),
    "tension": (4.95, .033, (0, 4, 5, 8, 4, 5, 9, 5)),
    "memorial": (7.3, .021, (1, 2, 3, 6, 7, 2, 3, 6)),
    "resolve": (6.4, .030, (6, 7, 2, 3, 4, 6, 1, 10)),
}
_BANDS = {
    "keys": (69, 4400), "vln": (200, 4500), "cello": (44, 3650),
    "bass": (34, 750), "bow": (90, 1600), "trem": (120, 2400),
    "harp": (110, 4600), "pizz": (34, 1700), "hit": (34, 2600), "air": (280, 5500),
}


def _filter(y, band, order=2):
    sos = signal.butter(order, band, fs=RATE, btype="bandpass", output="sos")
    return signal.sosfilt(sos, y, axis=0).astype("f4")


def _time(n):
    return np.arange(n, dtype="f4") / RATE


def _gate(t, attack, release):
    return (t / attack).clip(0, 1) * ((t[-1] - t) / release).clip(0, 1)


def _add(bus, at, source, gain, pan=.5):
    """Equal-power stereo placement with sample-accurate cropping at either end."""
    if at < 0:
        source = source[-at:]
        at = 0
    n = min(len(bus) - at, len(source))
    if n > 0:
        bus[at:at+n, 0] += source[:n] * (gain * np.sqrt(1 - pan))
        bus[at:at+n, 1] += source[:n] * (gain * np.sqrt(pan))


def _synth(kind, midi, alt):
    """Small deterministic oscillator bank for offline preview renders."""
    t = _time(RATE * (8 if kind in {"bass", "cello", "vln", "trem"} else 5))
    phase = (2 * np.pi * 440 * 2 ** ((midi - 69) / 12)) * t
    if kind == "hit":
        return np.sin(2 * np.pi * (54 + 20 * np.exp(-18*t)) * t) * np.exp(-5*t)
    if kind == "air":
        return np.random.default_rng(93).standard_normal(t.size, dtype="f4")
    if kind in {"keys", "harp", "bow", "pizz"}:
        rate = {"keys": 1.18, "harp": 1.70, "bow": 6.8, "pizz": 4.5}[kind]
        decay = np.exp(-rate*t)
        return (np.sin(phase) + .38*np.sin(2.001*phase + alt*.2)*decay
                + .16*np.sin(3.003*phase)*decay**2 + .32*np.sin(1.002*phase)) * decay
    phase += .1*np.sin(29*t)
    raw = np.sin(phase) + .35*np.sin(2*phase) + .21*np.sin(3*phase) + .4*np.sin(1.004*phase)
    return raw * (.72 + .28*np.cos(66*t) if kind == "trem" else 1)


def _instrument_bank(root):
    """Index per-bank samples once. Each render owns its cache and RNG."""
    index = {}
    if root is not None:
        for kind in _BANDS:
            rows = []
            for f in sorted((Path(root) / kind).glob("*.wav")):
                if kind in {"hit", "air"}:
                    rows.append((len(rows), f))
                    continue
                note = re.search(r"_([A-G])(#?)([0-9])_", f.stem)
                if not note:
                    continue
                letter, sharp, octave = note.groups()
                offset = 1 if kind in {"keys", "harp"} else 2
                midi = "C D EF G A B".index(letter) + bool(sharp) + 12*(int(octave) + offset)
                rows.append((midi, f))
            if not rows:
                raise FileNotFoundError(
                    f"Missing instrument {kind} in {root}. Run tools/fetch_instruments.py --out \"{root}\""
                )
            index[kind] = rows

    @lru_cache(maxsize=96)
    def sample(kind, pitch, alt=0):
        if not index:
            y = _synth(kind, pitch, alt)
        else:
            nearest = min(abs(midi - pitch) for midi, _ in index[kind])
            options = [(midi, f) for midi, f in index[kind] if abs(midi - pitch) == nearest]
            midi, path = options[alt % len(options)]
            raw, rate = sf.read(path, always_2d=True, dtype="float32")
            step = rate / RATE * 2**((pitch - midi) / 12)
            v = raw[:, :2].mean(axis=1)
            y = np.interp(np.arange(0, len(v), step), np.arange(len(v)), v)
        y = _filter(y, _BANDS[kind])
        threshold = .068 * np.max(abs(y))
        onset = int(np.argmax(abs(y) > threshold))
        y = y[max(0, onset - round(.012*RATE)):]
        peaks = y[:len(y)//2400*2400].reshape(-1, 2400)
        if not len(peaks) or not np.isfinite(y).all() or threshold == 0:
            raise ValueError(f"Invalid {kind} note at pitch {pitch}")
        return y / np.sqrt(np.max(np.mean(peaks**2, axis=1)))

    return sample


def _hall(rng):
    t = _time(round(3.7 * RATE))
    for _ in range(2):
        ir = _filter(rng.normal(size=len(t)) * np.exp(-2.28*t), (130, 5000))
        ir[:round(.039*RATE)] = 0
        yield ir / np.linalg.norm(ir)


def validate_theme(theme):
    if theme is None:
        return
    notes, beats = theme.get("notes"), theme.get("beats")
    if not isinstance(notes, list) or len(notes) != 4 or any(
            type(n) != int or not 48 <= n <= 84 for n in notes):
        raise ValueError("theme.notes requires four MIDI notes from 48 to 84")
    if not isinstance(beats, list) or len(beats) != 4 or any(
            type(b) not in (float, int) or not 0 <= b < 8 for b in beats
            ) or beats != sorted(set(beats)):
        raise ValueError("theme.beats requires four increasing positions in [0,8)")


def _phrase(mood, seconds, chord, turn, sample, rng, shift, hall, theme=None):
    """Play a single phrase with a release tail overlapping the next harmony."""
    frames = round(seconds * RATE)
    bar = np.zeros((frames + round(1.25*RATE), 2), "f4")
    beat = seconds / 8
    bass, low, high, top, key = _CHORDS[chord]

    def play(pos, kind, pitch, gain, length, pan=.5, attack=.015, release=.48, alt=0):
        at = round(pos*RATE)
        if at >= frames:
            return
        tonal = kind not in {"hit", "air"}
        src = sample(kind, pitch + shift if tonal else pitch, alt)
        n = min(len(src), round(length*RATE), len(bar) - at)
        if n < 2:
            return
        t = _time(n)
        env = _gate(t, attack, release)
        if kind in {"cello", "bass", "vln", "trem"}:
            env *= .46 + .54*np.sin(np.pi*t/t[-1]).clip(0, 1)**1.5
        _add(bar, at, src[:n]*env, gain, pan)

    # Long voices overlap, while pizzicato or spiccato articulate the beat.
    light = mood in {"explain", "investigation"}
    tense = mood == "tension"
    if mood != "memorial" or turn % 3 == 1:
        play(0, "bass", bass, .41 if light else .82, seconds+1.22, .47, .48, 1.18)
    play(.04, "cello", low, .48 if light else .63, seconds+1.18, .63, .53, 1.07)
    play(.41, "cello", high, .37, seconds+.54, .28, .75, .92)
    if not light:
        play(1.75*beat, "vln", top, .31, seconds, .32, .93, 1)
    if tense:
        play(2.8*beat, "trem", low+12, .39, seconds*.77, .43, .7, .62)
        if turn % 3 == 0:
            play(0, "hit", 1, .83, 2.6, .5, .004, .7)
    if light or tense:
        count = 16 if tense and seconds >= 4 else 8
        for j in range(count):
            if (tense and j % 8 in (2, 7)) or (not tense and turn % 3 == 2):
                continue
            pos = j * seconds/count + rng.uniform(-.011, .011)
            pitch = low + (0, 12, 7, 0, 7, 12, 0, 7)[j % 8]
            level = (1., .44, .5, .76, .6, .56, .7, .32)[j % 8] * rng.uniform(.85, 1.11)
            play(pos, "bow" if tense else "pizz", pitch, level*(.8 if tense else .36),
                 1.4, .58 if j % 2 else .34, .011, .49, alt=(j//3) % 2)
            if tense and j % 4 == 0:
                play(pos, "hit", 3, .19*level, .95, .57, .003, .2)

    # Reprise the descending theme over its tonic. Adapt it to the current chord.
    melody = (key, top, high, low+12)
    if chord in {0, 6}:
        melody = (69, 65, 64, 62)
    if light:
        melody = (high, top, key, top)
    entries = (.35, 1.83, 3.33, 5.35)
    if theme:
        entries = theme["beats"]
        # Preserve the episode's contour and adapt recurring pitches to this chord.
        scale = {n + octave for n in (low, high, top, key) for octave in (-12,0,12,24,36)}
        melody = theme["notes"] if chord == 0 else [
            min(scale, key=lambda p: (abs(n-p),p)) for n in theme["notes"]]
    if turn % 2 == 0 or mood in {"resolve", "memorial", "explain"}:
        for j, pitch in enumerate(melody):
            at = entries[j] * beat + rng.uniform(-.015, .015)
            gain = (1, .73, .72, .83)[j] * (.58 if tense else .85)
            play(at, "harp" if light else "keys", pitch, gain, beat*6+.32,
                 .46+.11*np.sin(j*2.17), .013, .87)

    # Natural room return without putting the narrator through reverb.
    dry = bar.copy()
    for ch, ir in enumerate(hall):
        source = .77*dry[:, ch] + .23*dry[:, 1-ch]
        bar[:, ch] += .57*signal.fftconvolve(source, ir)[:len(bar)]
    bar *= _gate(_time(len(bar)), .035, .47)[:, None]
    level = np.sqrt(np.mean(bar[:frames]**2))
    return bar * (_PALETTE[mood][1] * rng.uniform(.9, 1.05) / max(.32, level))


def _effect(bus, kind, sample, rng):
    if kind == "none":
        return
    t = _time(len(bus))
    if kind in {"air", "radio"}:
        radio = kind == "radio"
        n = min(len(t), round(.48*RATE)) if radio else len(t)
        band = (730, 2730) if radio else (64, 470)
        y = _filter(rng.standard_normal(n, dtype="f4"), band)
        y *= _gate(t[:n], .038 if radio else .56, .095 if radio else .64)
        _add(bus, 0, y, .01 / max(.04, np.sqrt(np.mean(y*y))))
    elif kind == "click":
        for pos, band in ((.0, (960, 3290)), (.058, (340, 1410))):
            u = _time(1392)
            noise = _filter(rng.standard_normal(len(u), dtype="f4"), band)
            _add(bus, round(pos*RATE), noise*_gate(u, .004, .043), .056)
    elif kind == "chime":
        for pos, pitch in ((0., 75), (.56, 70)):
            src = sample("keys", pitch)[:2*RATE]
            _add(bus, round(pos*RATE), src*_gate(_time(len(src)), .012, .52), .043)
    elif kind == "alarm":
        # Synthesized cue, not an archival or operational warning signal.
        u = _time(round(.285*RATE))
        x = 2*np.pi*425*u
        tone = (np.sin(x)+.22*np.sin(2*x)+.125*np.sin(3*x))*_gate(u, .022, .048)
        for pos in (.15, .65):
            _add(bus, round(pos*RATE), tone, .093)
    elif kind == "impact":
        _add(bus, 0, sample("hit", 1), .057)
        phase = 2*np.pi*(46 + 9*np.exp(-t*4))*t
        _add(bus, 0, np.sin(phase)*np.exp(-t*1.65)*_gate(t, .04, .15), .043)
    elif kind == "swell":
        # End both layers at the cut even for a shorter cymbal recording.
        limit = min(len(bus), round(2.65*RATE))
        air = sample("air", 1)[:limit]
        keys = sample("keys", 50)[:limit][::-1]
        _add(bus, len(bus)-len(air), air*_gate(t[:len(air)], .68, .25), .035, .64)
        _add(bus, len(bus)-len(keys), keys*_gate(t[:len(keys)], .4, .2), .047)
    bus *= _gate(t, .007, .060)[:, None]


def _events(cues, length):
    last = 0
    for i, cue in enumerate(cues):
        try:
            start, end = (round(float(cue[key])*RATE) for key in ("start", "end"))
            mood, sfx = cue["mood"], cue.get("sfx", "none")
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise ValueError(f"Cue {i} needs finite start and end times, and a mood") from exc
        if start < last or end <= start or end > length:
            raise ValueError(f"Cue {i} overlaps, is empty, or falls outside the narration")
        if mood not in MOODS or sfx not in SFX:
            raise ValueError(f"Cue {i} has unknown mood {mood!r} or effect {sfx!r}")
        last = end
        yield start, end, mood, sfx


def _mix(voice, music, fx):
    # Control signal sampled every 10 ms, with lookahead and a gentle release.
    padded = np.pad(voice, (0, -len(voice) % 240))
    rms = np.sqrt(np.mean(padded.reshape(-1, 240)**2, axis=1))
    duck = ndimage.gaussian_filter1d(ndimage.maximum_filter1d((rms/.085).clip(0, 1), 30), 13)
    result = np.empty_like(music)
    # Bound memory use on long films while carrying EQ filter state across chunks.
    eq = signal.butter(1, (720, 3650), fs=RATE, btype="bandpass", output="sos")
    state = np.zeros((len(eq), 2, 2))
    for start in range(0, len(voice), 10*RATE):
        stop = min(start + 10*RATE, len(voice))
        block = slice(start, stop)
        side = np.interp(np.arange(start, stop)/240, np.arange(len(duck)), duck)
        side = side.astype("f4")[:, None]
        middle, state = signal.sosfilt(eq, music[block], axis=0, zi=state)
        # Leave explicit silences silent, including the filter's residual tail.
        middle[~music[block].any(axis=1)] = 0
        music[block] -= .42 * side * middle
        music[block] *= 1.20 - .50 * side
        combined = voice[block, None] + fx[block] + music[block]
        result[block] = np.tanh(combined*1.21)/1.08
    return result


def render(voice, cues, bank=None, seed=522, theme=None, extra_fx=None):
    """Return music, sound effects and master, each shape (samples, 2), float32.

    Voice is mono at 24 kHz. Gaps are silent. Adjacent equal moods share a
    continuous musical phrase. A silence cue mutes music but still permits FX.
    """
    validate_theme(theme)
    voice = np.asarray(voice, dtype="f4")
    if voice.ndim != 1 or not voice.size or not np.isfinite(voice).all():
        raise ValueError("Expected a nonempty, finite mono 24 kHz waveform")
    events = list(_events(cues, len(voice)))
    rng = np.random.default_rng(seed)
    sample = _instrument_bank(bank)
    hall = list(_hall(rng))
    music = np.zeros((len(voice), 2), "f4")
    fx = np.zeros_like(music)
    spans = []
    for a, b, mood, effect in events:
        _effect(fx[a:b], effect, sample, rng)
        if mood != "silence":
            if spans and spans[-1][1:] == (a, mood):
                spans[-1] = (spans[-1][0], b, mood)
            else:
                spans.append((a, b, mood))

    shift = (0, -2, 2, -3, 3, 5)[int(seed) % 6]
    turns = dict.fromkeys(MOODS, 0)
    for j, (a, b, mood) in enumerate(spans):
        target, _, chords = _PALETTE[mood]
        count = max(1, round((b-a) / (RATE*target)))
        boundaries = np.linspace(a, b, count+1, dtype=int)
        for left, right in zip(boundaries, boundaries[1:]):
            turn = turns[mood]
            chord = chords[turn % len(chords)]
            if mood == "resolve" and right == b:
                chord = 10
            audio = _phrase(mood, (right-left)/RATE, chord, turn, sample, rng, shift, hall, theme)
            # Carry a short room tail into a new mood, never into a silent gap.
            limit = b
            if j+1 < len(spans) and spans[j+1][0] == b:
                limit = min(spans[j+1][1], b + RATE)
            n = min(len(audio), limit-left)
            music[left:left+n] += audio[:n]
            turns[mood] += 1

    for j, (a, b, _) in enumerate(spans):
        if j == 0 or spans[j-1][1] != a:
            n = min(round(.25*RATE), b-a)
            music[a:a+n] *= np.linspace(0, 1, n, dtype="f4")[:, None]
        if j+1 == len(spans) or spans[j+1][0] != b:
            n = min(round(.82*RATE), b-a)
            music[b-n:b] *= np.linspace(1, 0, n, dtype="f4")[:, None]
    if extra_fx is not None:
        if extra_fx.shape != fx.shape or not np.isfinite(extra_fx).all():
            raise ValueError("Extra stereo sound layer must match the narration")
        fx += extra_fx
        if np.max(np.abs(fx)) > 1:
            raise ValueError("Sound effects clip. Lower gain_db on overlapping sounds")
    master = _mix(voice, music, fx)
    sample.cache_clear()
    return music, fx, master
