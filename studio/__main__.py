"""Run python -m studio --help in the repository root."""
import argparse
from pathlib import Path
import subprocess
import sys

from .delivery import package
from .fonts import font
from .project import LANGUAGES, check, new
from .speech import synthesize
from .timeline import arrange
from .video import film


def doctor():
    print("Python", sys.version.split()[0])
    for exe in ("ffmpeg", "ffprobe"):
        print(subprocess.check_output([exe, "-version"]).decode(errors="replace").splitlines()[0])
    for option, key in (("-encoders", "libx264"), ("-filters", " ass ")):
        if key not in subprocess.check_output(["ffmpeg","-hide_banner",option]).decode(errors="replace"):
            raise RuntimeError(f"FFmpeg lacks {key.strip()}")
    for role in ("b", "e", "n", "display"):
        print(role, font(24,role).getname())
    print("Renderer ready. Optional TTS models and instruments are checked separately.")


def build(args, doc, lang):
    target = args.out / doc["id"]
    if args.draft:
        target /= "draft"
    if args.preview:
        target /= "preview"
    directory = target / lang
    directory.mkdir(parents=True, exist_ok=True)
    bank = None if args.draft else args.bank
    if bank is not None and not bank.is_dir():
        raise FileNotFoundError(f"Missing {bank}. See docs/music.md or use --draft for a temporary score")
    if args.voices:
        clips = args.voices / lang
    else:
        clips = directory / "clips"
        texts = [s["text"][lang] for c in doc["chapters"] for s in c["shots"]]
        synthesize(texts,lang,clips,args.models)
    edit = arrange(doc,lang,directory,clips,bank,episode=args.episode)
    movie = film(args.episode,lang,directory,*edit)
    if not (args.preview or args.draft or args.film_only):
        package(args.episode,lang,movie,target / "publish" / lang,directory / "subtitles.srt")


def main():
    parser = argparse.ArgumentParser(prog="python -m studio")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("doctor", help="check fonts and video toolchain")
    init = actions.add_parser("new", help="create an empty bilingual episode")
    init.add_argument("episode", type=Path)
    init.add_argument("--topic", required=True)
    validate = actions.add_parser("check", help="validate narration, storyboards, music and scene files")
    validate.add_argument("--direction",action="store_true",help="also require the eight storyboard notes for every cue")
    produce = actions.add_parser("build", help="measure speech, score, edit, render and package")
    replay = actions.add_parser("replay", help="reproduce the locked Helios edit from a premix")
    publish = actions.add_parser("publish", help="create local publication files from a final master")
    qc = actions.add_parser("review", help="extract frame pairs and the script for visual QA")
    qc.add_argument("directory",type=Path,help="language directory containing film.mp4 and timeline.json")
    rhythm = actions.add_parser("timing", help="check the cut and compare pacing in an offline player")
    rhythm.add_argument("directory", type=Path, help="build directory containing zh/ and/or en/")
    rhythm.add_argument("--lang", choices=(*LANGUAGES, "both"), default="both")
    rhythm.add_argument("--decode", action="store_true", help="also decode each movie in full")
    for sub in (validate, produce, publish):
        sub.add_argument("episode", type=Path)
    for sub in (validate,produce):
        sub.add_argument("--preview",action="store_true",help="first chapter only")
    for sub in (produce,replay):
        sub.add_argument("--lang",choices=(*LANGUAGES,"both"),default="both")
        sub.add_argument("--out",type=Path,default=Path("build"))
    produce.add_argument("--models",type=Path,default=Path("models"))
    produce.add_argument("--voices",type=Path,help="read numbered WAVs from zh/ and en/ instead of TTS")
    produce.add_argument("--bank",type=Path,default=Path("assets/orch"))
    produce.add_argument("--draft",action="store_true",help="temporary synthesized score and no publication pack")
    produce.add_argument("--film-only",action="store_true",help="leave editorial and cover work until after review")
    replay.add_argument("--audio",type=Path,help="full mix or full MP4 for a single language")
    publish.add_argument("--lang",choices=LANGUAGES,required=True)
    publish.add_argument("--video",type=Path,required=True)
    publish.add_argument("--subtitles",type=Path)
    publish.add_argument("--chapters",type=Path,help="override embedded chapters with JSON")
    publish.add_argument("--out",type=Path,required=True,help="destination for this language")
    args = parser.parse_args()
    if args.action == "doctor":
        doctor()
    elif args.action == "new":
        new(args.episode,args.topic)
    elif args.action == "review":
        from .review import review
        d = args.directory
        review(d / "film.mp4",d / "timeline.json",d / "review.html")
    elif args.action == "timing":
        from .timing import timing
        timing(args.directory, args.lang, args.decode)
    elif args.action == "publish":
        package(args.episode,args.lang,args.video,args.out,args.subtitles,args.chapters)
    elif args.action == "check":
        check(args.episode,args.preview,args.direction)
    else:
        languages = LANGUAGES if args.lang == "both" else [args.lang]
        if args.action == "replay":
            from .helios import rebuild
            if args.audio and len(languages)>1:
                parser.error("Full mixes have language-specific timing. Use --lang zh or --lang en")
            root = Path(__file__).resolve().parents[1] / "examples" / "helios522"
            for lang in languages:
                audio = args.audio or (root / "preview" / f"{lang}.m4a")
                output = args.out / f"helios-{'full' if args.audio else 'opening'}-{lang}.mp4"
                print(rebuild(root,lang,audio,output,preview=not args.audio))
        else:
            doc = check(args.episode,args.preview)
            for lang in languages:
                build(args,doc,lang)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        sys.exit(f"studio: {type(exc).__name__}: {exc}")
