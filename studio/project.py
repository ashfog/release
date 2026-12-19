"""Episode data stays in UTF-8 JSON. No templates execute user-supplied code."""
from pathlib import Path
import json
import re
from PIL import Image

from .delivery import asset, load
from .music import MOODS, SFX, validate_theme
from .recordings import catalogue, validate

LANGUAGES = ("zh", "en")
DIRECTION = ("view", "people", "action", "props", "placement", "setting", "movement", "feeling")


def frame_name(visual, number):
    return f'{visual["folder"]}/{number:05d}.{visual.get("ext","jpg")}'


def localize_shot(shot, lang):
    """Resolve shared or per-language timing without mutating the other cut."""
    def select(value, field):
        if not isinstance(value, dict):
            return value
        if set(value) != set(LANGUAGES):
            raise ValueError(f"{field} needs a shared value or both zh and en")
        return value[lang]

    take = dict(shot)
    take["pause"] = select(shot.get("pause", .34), "pause")
    visual = shot["visual"]
    if visual.get("kind") == "sequence":
        take["visual"] = dict(visual, folder=select(visual.get("folder"), "folder"),
                             frames=select(visual.get("frames"), "frames"))
    if "sounds" in shot:
        if not isinstance(shot["sounds"], list) or not all(isinstance(e, dict) for e in shot["sounds"]):
            raise ValueError("sounds must be a list of events")
        take["sounds"] = [dict(e, at=select(e.get("at", 0), "sounds.at")) for e in shot["sounds"]]
    return take


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def slug(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError("Use a short ASCII folder name with letters, numbers, - or _")
    return value


def new(folder, topic):
    code = slug(folder.name)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "art").mkdir()
    (folder / "sounds").mkdir()
    dump(folder / "sounds.json", {})
    templates = Path(__file__).resolve().parents[1] / "templates"
    (folder / "direction.md").write_text((templates / "direction.md").read_text(encoding="utf-8"),
                                         encoding="utf-8")
    empty = {"zh": "", "en": ""}
    chapter = {"title": empty, "shots": [
        {"text": empty, "visual": {"kind": "image", "file": "art/01.jpg", "brief": "",
         "cutaway": "art/02.jpg", "switch": {"zh": 0.5, "en": 0.5}}, "mood": "mystery", "sfx": "none"},
        {"text": empty, "visual": {"kind": "compare", "title": empty,
         "items": {"zh": ["", ""], "en": ["", ""]}}, "mood": "explain", "sfx": "none"},
        {"text": empty, "visual": {"kind": "image", "file": "art/03.jpg", "brief": ""},
         "mood": "resolve", "sfx": "none"},
    ]}
    for shot in chapter["shots"]:
        shot["direction"] = dict.fromkeys(DIRECTION,"")
    dump(folder / "project.json", {"id": code, "name": {"zh": topic, "en": ""}, "seed": 522,
        "theme": None,
        "art": {"wide": "art/wide.png", "portrait": "art/portrait.png"}, "chapters": [chapter]})
    fields = {"title": "", "alternates": [], "hook": "", "description": "", "cover": ["", ""],
              "tags": [], "disclosure": "", "pinned_comment": "", "platforms": {}}
    dump(folder / "editorial.json", {"zh": fields, "en": fields, "sources": []})
    (folder / "research.md").write_text(f"# {topic}\n\n"
        "| Claim / 事实 | Source + locator / 原文位置 | Confidence / 把握 | Shot / 镜头 |\n"
        "| --- | --- | --- | --- |\n", encoding="utf-8")
    print(f"Created {folder}. Fill both scripts, verify sources and supply art. See AGENTS.md.")


def bilingual(obj, label):
    for lang in LANGUAGES:
        value = obj.get(lang)
        if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value:
            raise ValueError(f"{label}.{lang} needs a nonempty single line")


def check(folder, preview=False, direction=False):
    doc = load(folder / "project.json")
    slug(doc["id"])
    validate_theme(doc.get("theme"))
    records = catalogue(folder)
    bilingual(doc["name"], "name")
    if not isinstance(doc.get("seed", 522), int) or doc.get("seed", 522) < 0:
        raise ValueError("seed must be a nonnegative integer")
    if not doc["chapters"]:
        raise ValueError("Empty film")
    if preview:
        doc["chapters"] = doc["chapters"][:1]
    for n, chapter in enumerate(doc["chapters"], 1):
        bilingual(chapter["title"], f"chapter {n}")
        if not chapter["shots"]:
            raise ValueError(f"Empty chapter {n}")
        for j, shot in enumerate(chapter["shots"], 1):
            key = f"shot {n}.{j}"
            bilingual(shot["text"], key)
            if "label" in shot:
                bilingual(shot["label"], key + ".label")
            plan = shot.get("direction", {})
            if not isinstance(plan, dict) or any(not isinstance(x,str) for x in plan.values()):
                raise ValueError(f"{key}: direction needs text fields")
            if direction:
                missing = [k for k in DIRECTION if not plan.get(k, "").strip()]
                if missing:
                    raise ValueError(f"{key}: missing direction fields {missing}")
            takes = [localize_shot(shot, lang) for lang in LANGUAGES]
            for take in takes:
                validate(take.get("sounds", []), records)
                if type(take["pause"]) not in (int, float) or not 0 <= take["pause"] <= 10:
                    raise ValueError(f"{key}: pause must be between 0 and 10 seconds")
            for field in ("caption", "speed"):
                settings = shot.get(field, {})
                if not isinstance(settings, dict) or set(settings) - set(LANGUAGES):
                    raise ValueError(f"{key}: {field} must use zh and/or en keys")
            if "caption" in shot:
                bilingual({**shot["text"], **shot["caption"]}, key + ".caption")
            if any(type(value) not in (float, int) or not .9 <= value <= 1.15
                   for value in shot.get("speed", {}).values()):
                raise ValueError(f"{key}: speed must be between 0.90 and 1.15")
            if shot["mood"] not in MOODS or shot.get("sfx", "none") not in SFX:
                raise ValueError(f"{key}: unknown music mood or sound effect")
            v = shot["visual"]
            if v["kind"] == "image":
                for field in (["file", "cutaway"] if "cutaway" in v else ["file"]):
                    with Image.open(asset(folder, v[field])) as im:
                        im.verify()
                if "cutaway" in v:
                    if ("switch" in v) == ("switch_seconds" in v):
                        raise ValueError(f"{key}: choose either switch or switch_seconds")
                    times = v.get("switch", v.get("switch_seconds"))
                    if not isinstance(times, dict) or set(times) != set(LANGUAGES):
                        raise ValueError(f"{key}: give cut times for zh and en")
                    limit = 1 if "switch" in v else float("inf")
                    if not all(type(t) in (int, float) and 0 < t < limit for t in times.values()):
                        raise ValueError(f"{key}: use positive seconds or cut fractions between 0 and 1")
                elif "switch_seconds" in v:
                    raise ValueError(f"{key}: switch_seconds needs a cutaway")
            elif v["kind"] == "sequence":
                if v.get("ext","jpg") not in ("png","jpg"):
                    raise ValueError(f"{key}: expected jpg or png sequence")
                folders = {}
                for take in takes:
                    seq = take["visual"]
                    if not isinstance(seq["folder"], str) or not seq["folder"].strip():
                        raise ValueError(f"{key}: expected a sequence folder")
                    if type(seq["frames"]) != int or not 1 <= seq["frames"] <= 24*600:
                        raise ValueError(f"{key}: invalid frame count")
                    for i in range(folders.get(seq["folder"], 0), seq["frames"]):
                        asset(folder,frame_name(seq,i))
                    folders[seq["folder"]] = seq["frames"]
            elif v["kind"] == "helios":
                from .helios_diagrams import diagram
                diagram(v["code"], "zh", 0, 0)
            else:
                from .graphics import validate_graphic
                validate_graphic(v)
    count = sum(len(c["shots"]) for c in doc["chapters"])
    print(f'{doc["id"]}  {len(doc["chapters"])} chapters  {count} bilingual shots')
    return doc
