"""Exercise the RBN report path without a radio or network connection."""
from pathlib import Path
import base64
import io
import runpy
import sys
import tempfile
import time
import unittest
from urllib.parse import parse_qs

from PIL import Image

app = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(app))
from ic7300_dx_cluster import OfficialRbn, parse_spot, report_snr
from ic7300_rbn import Reports, PersonalHistory, HISTORY


class ReceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.geo = runpy.run_path(str(app/"FT8-geografia.py"))["Geography"](app/"FT8-geografia.zip", "")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name)/"test.json"
        self.now = time.time()
        self.feed = OfficialRbn(self.geo.entity)
        self.book = Reports(self.feed, self.geo, {}, PersonalHistory(self.file))
        self.own = "I1TEST"

    def spot(self, rx, tx, snr, age, frequency="7020.0"):
        r = parse_spot(f"DX de {rx}: {frequency} {tx} CW {snr} 22 WPM CQ 0900Z")
        r.update(timestamp=self.now-age, band=r["band"].split()[0], snr=report_snr(r["comment"]),
                 wpm="22", wpm_min=22, wpm_max=22, source="rbn-official")
        self.feed.stream_rows.append(r)
        self.book.history.append(r, self.own)

    def query(self, q=""):
        return self.book.query(parse_qs(q), self.own, "JN45AC", now=self.now)

    def test_multiple_receivers_repeats_and_frequency_change(self):
        self.spot("DL1AAA-2", "I1TEST", "17 dB", 60)
        self.spot("DL2BBB", "I1TEST", "4 dB", 40)
        self.spot("DL1AAA-2", "I1TEST", "10 dB", 30)
        self.spot("SM1CCC", "I1TEST", "22 dB", 5, "7020.1")
        q = self.query()
        self.assertEqual((q["reports"],q["total"],q["receivers"],q["countries"]), (4,1,3,2))
        first = q["spots"][0]
        self.assertEqual((first["tx"],first["rx"],first["snr"],first["hz"]),("it","se",22,7020100))
        self.assertEqual((first["receivers"],first["countries"]), (3,2))
        self.assertEqual(self.query("focus=I1TEST&rx=de&min=10")["reports"],2)
        self.assertEqual(self.query("focus=I1TEST&rx=de&size=2&page=1")["spots"][0]["snr"],17)
        self.assertEqual(self.query("region=ITA&rx=se")["reports"],1)
        self.assertEqual(self.query("region=USA")["reports"],0)
        self.assertEqual(self.query("band=20")["reports"],0)
        self.assertEqual(self.query("speed=15-19")["reports"],0)
        self.assertTrue(self.feed.find_spot(7020100, "I1TEST"))

    def test_personal_reports_survive_restart_and_expire(self):
        self.spot("DL1AAA", "I1TEST/P", "12 dB", 3600)
        self.spot("DL2AAA", "I1TESTA", "8 dB", 90)
        self.spot("F1AAA", "I1TEST", "7 dB", 6)
        self.book.history = PersonalHistory(self.file)
        self.assertEqual(self.query("mine=1")["reports"],2)
        self.assertEqual(self.query("mine=1&rx=de")["reports"],1)
        self.assertEqual(self.query("focus=I1TEST/P")["reports"],0)
        self.assertNotIn("I1TESTA", self.file.read_text())
        self.assertEqual(self.book.history.read(self.own, self.now+HISTORY+1),[])
        self.assertFalse(self.feed.find_spot(7020000,"I1TEST/P"))
        self.own="I1TESTA"
        self.assertFalse(self.query("mine=1")["spots"])

    def test_snr_unknown_negative_and_sort(self):
        self.spot("HB9AAA", "F1TEST", "6 dB", 60)
        self.spot("DL1AAA", "G1TEST", "N/A", 30)
        self.spot("PA1AAA", "G2TEST", "-3dB", 5)
        self.assertEqual([r["snr"] for r in self.query("sort=snr")["spots"]],[6,-3,None])
        self.assertEqual([r["snr"] for r in self.query("sort=snr&dir=asc")["spots"]],[-3,6,None])
        self.assertEqual(self.query("min=0")["reports"],1)
        for q in ["min=ten","rx=../ab","band=invalid","sort=bad","focus=a!","size=xyz"]:
            with self.assertRaises(ValueError):
                self.query(q)

    def test_signal_is_relative_to_each_receiver_noise_floor(self):
        for i, value in enumerate(("10 dB", "14 dB", "0 dB", "-3 dB", "N/A")):
            self.spot("DL1AAA", self.own, value, 50-i)
        items = self.query("mine=1&dir=asc")["spots"]
        self.assertEqual([r["deltaS"] for r in items], [1.7, 2.3, 0, -0.5, None])
        self.assertEqual([r["snr"] for r in items], [10, 14, 0, -3, None])

    def test_personal_map_uses_latest_report_first_after_import(self):
        self.spot("S51AAA", self.own, "10 dB", 15)
        self.spot("HB9AAA", self.own, "14 dB", 95)
        self.book.history = PersonalHistory(self.file)
        q=self.query("mine=1&map=1")
        self.assertEqual([r["spotter"] for r in q["spots"]],["S51AAA","HB9AAA"])
        self.assertEqual(q["routes"],2)
        self.assertEqual(Image.open(io.BytesIO(base64.b64decode(q["globe"]))).size,(580,580))

    def test_globe_scenes_are_portable_and_keep_receiver_labels(self):
        import json
        self.spot("S51AAA",self.own,"10 dB",20)
        self.spot("HB9AAA",self.own,"14 dB",10)
        web=json.loads(json.dumps(self.query("mine=1&map=1&geometry=web")))
        touch=json.loads(json.dumps(self.query("mine=1&map=1&geometry=touch")))
        self.assertNotIn("globe",web)
        self.assertNotIn("globe",touch)
        self.assertTrue(web["scene"]["coast"])
        self.assertNotIn("coast",touch["scene"])
        for key in ("center","paths","labels"):
            self.assertEqual(touch["scene"][key],web["scene"][key])
        self.assertEqual({row[-1] for row in touch["scene"]["labels"]},{self.own,"S51AAA","HB9AAA"})
        self.assertEqual(len(self.query("mine=1&map=1&geometry=touch&rx=ch")["scene"]["paths"]),1)
        self.assertNotIn("scene",self.query("map=0&geometry=web"))

    def test_world_and_filters(self):
        self.spot("VE6AAA-3","I1TEST","18 dB",10)
        self.spot("DL8BBB","I1TEST","26 dB",1)
        q=self.query("map=1")
        self.assertEqual(q["routes"],2)
        self.assertNotEqual(q["globe"],self.query("map=1&turn=120")["globe"])
        self.assertEqual(self.query("map=1&rx=ca")["routes"],1)
        self.assertTrue(self.geo.dx_place("VE6AAA")[3][1]<0)
        self.assertTrue(self.geo.dx_place("I1TEST")[3][1]>0)
        self.assertEqual(Image.open(io.BytesIO(base64.b64decode(q["globe"]))).size,(580,580))
