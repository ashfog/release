from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
import numpy as np
import soundfile as sf

from studio.delivery import load
from studio.music import RATE, render
from studio.project import check, dump, new
from studio.recordings import catalogue, layers
from studio.review import moments
from studio.video import ART_FPS, plate


class SeriesTest(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name) / "film"
        new(self.folder,"本期")

    def test_plan_and_motion(self):
        self.assertTrue((self.folder/"direction.md").is_file())
        path = self.folder / "project.json"
        doc = load(path)
        doc["name"]["en"] = "Film"
        chapter = doc["chapters"][0]
        chapter["title"] = doc["name"]
        chapter["shots"] = chapter["shots"][:1]
        shot = chapter["shots"][0]
        shot["text"] = doc["name"]
        shot["visual"] = {"kind":"sequence","frames":2,"folder":"art","ext":"png"}
        dump(path,doc)
        with self.assertRaisesRegex(ValueError,"direction"):
            check(self.folder,direction=True)
        shot["direction"] = dict.fromkeys(shot["direction"],"checked")
        dump(path,doc)
        with self.assertRaisesRegex(ValueError,"00000"):
            check(self.folder)
        for i,color in enumerate(["red","blue"]):
            Image.new("RGB",(32,18),color).save(self.folder/"art"/f"{i:05d}.png")
        check(self.folder,direction=True)
        self.assertEqual(24,ART_FPS)
        def pixel(t):
            return plate(self.folder,dict(shot,start=1.),"zh",1+t).getpixel((0,0))
        self.assertEqual(pixel(0),(255,0,0))
        self.assertEqual(pixel(1/24),(0,0,255))
        self.assertEqual(pixel(5),(0,0,255))

    def test_each_caption_and_angle(self):
        row = dict(voice_in=0.,voice_out=5.,switch_at=3.,visual={"kind":"image"},
                   captions=[[0.,1.,"a"],[1.,3.,"b"],[3.,5.,"c"]])
        self.assertEqual(moments(row),[.5,1.5,4.])

    def test_theme(self):
        data = np.zeros(RATE*2,"f4")
        cues = [dict(start=0,end=2,mood="mystery")]
        theme = dict(notes=[62,69,65,64], beats=[0,.8,3,5])
        self.assertFalse(np.array_equal(render(data,cues)[0],render(data,cues,theme=theme)[0]))
        with self.assertRaises(ValueError):
            render(data,cues,theme=dict(notes=theme["notes"],beats=[1,1,3,4]))

    def test_source_metadata_and_bus(self):
        info = dict(file="sounds/sample.wav",source="test",kind="synthesis",creator="test")
        path = self.folder/"sounds.json"
        dump(path,{"test":info})
        with self.assertRaisesRegex(ValueError,"rights"):
            catalogue(self.folder)
        sf.write(self.folder/info["file"],np.ones(4800)*.3,48000)
        dump(path,{"test":dict(info,rights="test only")})
        rows = [dict(start=0.,end=1.,sounds=[dict(id="test",bus="action",at=.5,pan=-1)])]
        buses = dict(layers(rows,catalogue(self.folder),RATE,RATE))
        self.assertFalse(buses["ambience"].any() or buses["transition"].any())
        self.assertFalse(buses["action"][:RATE//2].any())
        self.assertTrue(buses["action"][:,0].any())
        self.assertFalse(buses["action"][:,1].any())
