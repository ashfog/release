from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image
import soundfile as sf

from studio.covers import SIZES
from studio.delivery import asset, inspect, load, package
from studio.project import new, check, dump
from studio.review import review
from studio.timeline import RATE, arrange
from studio.video import film


ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "examples" / "helios522"


class EpisodeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)

    def test_scaffold_does_not_overwrite_or_render_blanks(self):
        folder = self.work / "first-film"
        new(folder, "主题")
        self.assertTrue((folder / "research.md").is_file())
        with self.assertRaises(FileExistsError):
            new(folder, "Other topic")
        with self.assertRaises(ValueError):
            check(folder)
        with self.assertRaises(ValueError):
            asset(folder, "../first-film/../other.jpg")
        with self.assertRaises(ValueError):
            asset(folder, str((folder / "project.json").resolve()))

    def test_case_continuity(self):
        doc = check(CASE)
        self.assertEqual(12, len(doc["chapters"]))
        self.assertEqual(87, sum(len(c["shots"]) for c in doc["chapters"]))
        cabin = doc["chapters"][0]["shots"][3]["visual"]
        self.assertEqual(["art/frame25.jpg", "art/frame26.jpg"], [cabin["file"], cabin["cutaway"]])
        self.assertNotEqual(cabin["switch"]["zh"], cabin["switch"]["en"])
        self.assertEqual("art/frame24.jpg", doc["chapters"][-1]["shots"][-1]["visual"]["file"])
        for lang in ("zh", "en"):
            timing = [load(CASE / "timing" / f"{lang}{n}.tim") for n in range(12)]
            pack = load(CASE / "publish" / lang / "metadata.json")
            self.assertAlmostEqual(sum(c["duration"] for c in timing),pack["duration_seconds"],delta=.01)
            self.assertEqual([c["title"] for c in timing], [c["title"] for c in pack["chapters"]])
            self.assertEqual([c["title"][lang] for c in doc["chapters"]], [c["title"] for c in timing])
            self.assertEqual("24",timing[-1]["shots"][-1][2])

    def test_reject_invalid_speeds(self):
        doc = load(ROOT / "examples/altitude/project.json")
        for invalid in (True, None, 5, "1", .85):
            doc["chapters"][0]["shots"][0]["speed"] = {"en":invalid}
            dump(self.work / "project.json",doc)
            with self.assertRaisesRegex(ValueError,"speed"):
                check(self.work)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs FFmpeg")
    def test_render_review_publish(self):
        work = self.work
        source = ROOT / "examples/altitude"
        doc = load(source / "project.json")
        shot = doc["chapters"][0]["shots"][0]
        shot["visual"].update(cutaway="art/window.jpg", switch={"zh":.35, "en":.55})
        shot.pop("speed")
        shot["text"] = {"zh":"从舷窗看出去。", "en":"Look outside."}
        other = doc["chapters"][0]["shots"][1]
        other.pop("speed")
        other["text"] = {"zh":"客舱里的空气。", "en":"Air in the cabin."}
        doc["chapters"] = [{"title":{"zh":"一", "en":"First #1"}, "shots":[shot]},
                           {"title":{"zh":"二", "en":"Flow"}, "shots":[other]}]
        for i in range(2):
            wave = .1*np.sin(np.arange(RATE)*2*np.pi*(220+i*50)/RATE)
            sf.write(work / f"{i:04d}.wav",wave,RATE)
        edit = arrange(doc,"en",work,work,None)
        shots,subs,count = edit
        self.assertEqual(2,len(shots))
        self.assertGreater(shots[-1]["end"]-shots[-1]["voice_out"],1.5)
        self.assertAlmostEqual(shots[0]["switch_at"],.85+.55)
        self.assertEqual(shots[1]["start"],shots[0]["end"])
        for stem in ("mix", "narration", "effects", "music"):
            self.assertEqual(sf.info(work / f"{stem}.wav").frames, count*1000)
        movie = film(source,"en",work,*edit)
        duration,chapters = inspect(movie)
        self.assertEqual(["First #1", "Flow"], [title for _,title in chapters])
        self.assertAlmostEqual(duration,count/24,delta=.01)
        subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(movie),"-f","null","-"],check=True)
        review(movie,work / "timeline.json",work / "review.html")
        self.assertEqual((work / "review.html").read_text(encoding="utf-8").count("<img "),4)
        folder = work / "publish"
        package(source,"en",movie,folder,work / "subtitles.srt")
        metadata = load(folder / "metadata.json")
        self.assertEqual(2,len(metadata["chapters"]))
        self.assertFalse(metadata["youtube_chapters_included"])
        self.assertTrue((folder / "subtitles.srt").exists())
        for name,size in SIZES.items():
            with Image.open(folder / "covers" / (name+".jpg")) as image:
                self.assertEqual(size,image.size)
