"""Construct independent timelines from measured speech. All times are seconds."""
from contextlib import ExitStack
import re

import numpy as np
import soundfile as sf

from .dialogue import prepare
from .music import RATE, render
from .project import dump, localize_shot
from .recordings import BUSES, catalogue, layers

FPS = 24
FRAME = RATE // FPS


def narration(path, lang, speed=1.0):
    x, rate = sf.read(path, dtype="float32")
    if rate != RATE:
        raise ValueError(f"{path}: expected 24000 Hz")
    try:
        return prepare(x, lang, speed)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def split_lines(text, lang, duration=None):
    """Choose cue boundaries jointly with their line breaks, preserving word units."""
    zh = lang == "zh"
    width = 19 if zh else 48
    text = " ".join(text.split())
    # Keep numeric groups, hyphenated identifiers and closing punctuation together.
    pattern = (
        r"[（(“‘《【「『]*(?:[a-zA-Z0-9]+(?:[-:/.,][a-zA-Z0-9]+)*"
        r"(?: *(?:号航班|英尺|公里|千米|小时|分钟|年|月|日|秒|号|米|人|名|岁))?"
        r"|第?[〇零一二三四五六七八九十百千万亿两]+[年月日点分秒次号名位圈架层米人]?"
        r"|\S)[，。；、？！：,.!?;:…％%”’》」』）】)]*"
    ) if zh else r"\S+"
    tokens = list(re.finditer(pattern, text))
    n = len(tokens)
    if not n:
        return []
    if duration is None:
        duration = len(text) / (4 if zh else 16)

    # Lower scores mark better places to finish a clause or a caption line.
    costs = [0.]
    sentences = [0]
    for i, token in enumerate(tokens):
        word = token.group().rstrip("”’》」』）】)\"")
        end = token.end()
        strong = bool(re.search(r"[。？！!?;；.]\Z", word))
        if i == n - 1 or strong:
            cost = 0.
        elif word.endswith(("，", "、", ",", ":", "：", "—")):
            cost = .8
        elif zh:
            cost = 3.8
            if text.startswith(("因为", "所以", "但是", "如果", "已经", "正在", "于是",
                                "开始", "直到", "其中", "没有", "却", "也", "才", "从"), end):
                cost = 1.7
            if word.endswith(("第", "从", "和", "与", "把", "的", "在", "向")) or text[end] in "的了着过":
                cost += 3
            if tokens[i + 1].group()[0].isdigit() and not word.endswith(("第", "年", "月")):
                cost = 1.5
        else:
            following = tokens[i + 1].group().lower()
            cost = 1.7 if following in {"but", "when", "before", "while", "and", "is", "was",
                                         "are", "have", "has", "that", "to", "through"} else 2.7
            if word.lower() in {"a", "an", "the", "of", "in", "on", "to", "for", "with", "and",
                               "its", "his", "her", "their", "this", "that", "by", "into", "at"}:
                cost += 4
        costs.append(cost)
        sentences.append(sentences[-1] + int(strong))

    # Find the least costly path through the clip. A cue has one or two lines.
    # A long unbreakable word can occupy a cue by itself.
    best = [0.] + [float("inf")] * n
    choices = [None] * (n + 1)
    for i, token in enumerate(tokens):
        start = token.start()
        for j in range(i + 1, n + 1):
            end = tokens[j - 1].end()
            size = end - start
            if size > width * 2 + 1 and j > i + 1:
                break
            seconds = duration * size / len(text)
            score = (best[i] + .65 + costs[j] + 1.6 * (sentences[j - 1] - sentences[i])
                     + .23 * (seconds - 3.4) ** 2
                     + 8 * max(0, 1.8 - seconds) ** 2 + 8 * max(0, seconds - 4.9) ** 2)
            if size < (5 if zh else 10):
                score += 6
            if score >= best[j]:
                continue
            label = text[start:end]
            if size > width and j > i + 1:
                options = []
                for k in range(i + 1, j):
                    left = tokens[k - 1].end() - start
                    right = end - tokens[k].start()
                    if max(left, right) <= width:
                        balance = abs(left - right) / size
                        options.append((.34 * costs[k] + 5 * balance ** 2, k))
                if not options:
                    continue
                penalty, k = min(options)
                score += .30 + penalty
                label = text[start:tokens[k - 1].end()] + "\n" + text[tokens[k].start():end]
            if score < best[j]:
                best[j] = score
                choices[j] = (i, label)

    parts = []
    while n:
        n, label = choices[n]
        parts.append(label)
    return parts[::-1]


def captions(x, text, lang, offset):
    """Estimate by text length, then prefer nearby pauses in the dry narration."""
    if not len(x):
        return []
    duration = len(x) / RATE
    parts = split_lines(text, lang, duration)
    if not parts:
        return []
    # Ten-millisecond bins with a short running mean suppress isolated zero crossings.
    hop = RATE // 100
    power = np.mean(np.pad(x*x, (0, -len(x) % hop)).reshape(-1, hop), axis=1)
    power /= max(float(np.percentile(power, 90)), 1e-10)
    energy = np.convolve(np.pad(power, 4, mode="edge"), np.ones(9) / 9, mode="valid")
    gaps = np.flatnonzero(np.diff(np.r_[False, power < .002, False])).reshape(-1, 2)
    if lang == "zh":
        # A displayed thousands group often corresponds to a single spoken unit.
        weights = [len(re.sub(r"(?<=\d),000", "千", "".join(s.split()))) for s in parts]
    else:
        weights = [len(s) for s in parts]
    estimates = np.r_[0., np.cumsum(weights) * duration / sum(weights)]
    cuts = [0.]
    # Preserve room for the next caption, even in a very fast clip.
    floor = min(1.65, .85 * np.min(np.diff(estimates)))
    for j, guess in enumerate(estimates[1:-1], 1):
        left = max(cuts[-1] + floor, guess - .75)
        right = min(estimates[j + 1] - floor, guess + .75)
        a, b = int(np.ceil(left * 100)), int(np.floor(right * 100)) + 1
        if a >= b:
            cuts.append(float(guess))
            continue
        frames = np.arange(a, b)
        penalty = np.minimum(1, energy[a:b] * 15) + (frames / 100 - guess) ** 2
        for start, stop in gaps:
            mid = (start + stop) // 2
            if a <= mid < b and stop - start >= 7:
                penalty[mid - a] -= min(.55, (stop - start) * .012)
        cuts.append((a + int(np.argmin(penalty))) / 100)
    cuts.append(duration)
    return [(offset + a, offset + b, s) for a, b, s in zip(cuts, cuts[1:], parts)]


def stamp(sec):
    whole, ms = divmod(round(sec*1000), 1000)
    minutes, seconds = divmod(whole, 60)
    return f"{minutes//60:02d}:{minutes%60:02d}:{seconds:02d},{ms:03d}"


def escape(value):
    return re.sub(r"([\\#;=])", r"\\\1", value)


def arrange(doc, lang, directory, clips, bank, episode=None):
    shots, chapters, subs = [], [], []
    records = catalogue(episode) if episode else {}
    has_sounds = any(s.get("sounds") for c in doc["chapters"] for s in c["shots"])
    meta = [";FFMETADATA1", "title=" + escape(doc["name"][lang])]
    elapsed = 0
    with ExitStack() as stack:
        stems = [stack.enter_context(sf.SoundFile(directory / (name+".wav"), "w", RATE, ch, subtype="PCM_24"))
                 for name, ch in (("narration",1), ("music",2), ("effects",2), ("mix",2))]
        writers = {name:stack.enter_context(sf.SoundFile(directory / (name+".wav"), "w", RATE, 2,
                                                        subtype="PCM_24"))
                   for name in BUSES if has_sounds}
        for ci, chapter in enumerate(doc["chapters"]):
            title = chapter["title"][lang]
            final = ci == len(doc["chapters"]) - 1
            start_frame = elapsed // FRAME
            start = elapsed / RATE
            chapters.append({"title": title, "start": start})
            cursor = round((.85 if ci == 0 else .36)*RATE)
            pieces = [np.zeros(cursor, "f4")]
            cues = []
            for j, source in enumerate(chapter["shots"]):
                shot = localize_shot(source, lang)
                index = len(shots)
                x = narration(clips / f"{index:04d}.wav", lang, shot.get("speed", {}).get(lang, 1.0))
                text = shot["text"][lang]
                begin = cursor / RATE
                text_in = (elapsed + cursor) / RATE
                text_out = (elapsed + cursor + len(x)) / RATE
                spoken = captions(x, shot.get("caption", {}).get(lang, text), lang, text_in)
                subs.extend(spoken)
                pause = round(shot["pause"]*RATE)
                pieces.extend([x, np.zeros(pause, "f4")])
                cursor += len(x)+pause
                viz = shot["visual"]
                cue = {"start": begin if j else 0., "end": cursor / RATE,
                       "mood": shot["mood"], "sfx": shot.get("sfx","none")}
                if shot.get("sounds"):
                    cue["sounds"] = shot["sounds"]
                cues.append(cue)
                row = {**cue, "chapter": ci+1, "heading": title, "visual": viz,
                       "direction":shot.get("direction",{}), "label":shot.get("label",{}).get(lang),
                       "captions": spoken,
                       "start": start+cue["start"], "end": start+cue["end"],
                       "voice_in": text_in, "voice_out": text_out, "text": text}
                if "key" in shot:
                    row["key"] = shot["key"]
                if "cutaway" in viz:
                    if "switch_seconds" in viz:
                        offset = viz["switch_seconds"][lang]
                        if not 0 < offset < len(x)/RATE:
                            raise ValueError(f"{lang} shot {index:04}: switch_seconds outside processed voice")
                        row["switch_at"] = text_in + offset
                    else:
                        row["switch_at"] = text_in + (text_out-text_in)*viz["switch"][lang]
                shots.append(row)
            pad = (round(1.65*RATE) if final else round(.52*RATE))
            pad += -(cursor+pad) % FRAME
            voice = np.concatenate([*pieces, np.zeros(pad, "f4")])
            elapsed += len(voice)
            cues[-1]["end"] = len(voice) / RATE
            shots[-1]["end"] = elapsed / RATE
            print(f'{lang}  {ci+1:02}  {title}  {len(voice)/RATE:.2f}s', flush=True)
            extra = None
            if has_sounds:
                extra = np.zeros((len(voice),2), "f4")
                for name, layer in layers(cues, records, len(voice), RATE):
                    if np.max(np.abs(layer)) > 1:
                        raise ValueError(f"{name} clips. Reduce gain_db")
                    writers[name].write(layer)
                    extra += layer
                del layer
            tracks = render(voice, cues, bank=bank, seed=doc.get("seed", 522)+ci,
                            theme=doc.get("theme"),extra_fx=extra)
            for writer, data in zip(stems, (voice, *tracks)):
                writer.write(data)
            del tracks, data
            meta.extend(["[CHAPTER]", f"TIMEBASE=1/{FPS}", f"START={start_frame}",
                         f"END={elapsed // FRAME}", "title="+escape(title)])
    dump(directory / "timeline.json", shots)
    dump(directory / "chapters.json", chapters)
    (directory / "chapters.ffmeta").write_text("\n".join(meta)+"\n", encoding="utf-8")
    srt = "".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{s}\n\n" for i, (a,b,s) in enumerate(subs,1))
    (directory / "subtitles.srt").write_text(srt, encoding="utf-8")
    return shots, subs, elapsed // FRAME
