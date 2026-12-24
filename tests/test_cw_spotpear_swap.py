"""Run with the Spotpear display dependencies. Does not open the radio or a touch device."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

app = Path(__file__).resolve().parent
if (app.parent / "app" / "ic7300-kuman.py").is_file():
    app = app.parent / "app"
sys.path.insert(0, str(app))


@unittest.skipUnless((Path("/usr/share/fonts/truetype/dejavu") / "DejaVuSans-Bold.ttf").is_file(),
                     "requires the Spotpear fonts")
class SwipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ic7300_spotpear import SpotpearPanel
        from PIL import Image
        cls.native = runpy.run_path(str(app / "ic7300-kuman.py"))
        cls.panel = SpotpearPanel
        cls.waterfall = Image.new("RGB", (448,51), "navy")
        cls.photo = Image.new("RGB", (160,210), "orange")

    def setUp(self):
        self.p = self.panel(self.native)
        self.p.profile_photo = lambda profile: self.photo if profile.get("photo") else None
        self.contacts = {"kind": "QSO", "stations": [
            {"call": call, "country": "Italy", "eqsl": True, "qrz": call,
             "profile": {"photo": "test", "photoSource": "qrz", "name": "Test", "qth": "City"}}
            for call in ("I0AAA", "I1BBB")]}
        self.s = dict(mode="CW", hz=7037000, transmitting=False, cwAfc=True, cwSide="USB",
                      cwWpm=21, cwText="CQ TEST " * 22, cwContacts=self.contacts, cwSkimmer=False)
        self.show()

    def show(self):
        self.image = self.p.render("main",None,self.s,self.waterfall,[0.3]*400,
                                   0,True,False,None,None,None,None)
        self.assertEqual(self.image.size,(1024,600))
        self.assertIsNone(self.p.rf)
        self.assertFalse(self.p.tuner_open)

    def test_biography_label_and_late_photo_follow_the_open_callsign(self):
        from ic7300_spotpear import cw_photo_caption
        self.p.qrz_open = self.contacts
        other, first = (dict(p) for p in reversed(self.contacts["stations"]))
        first["profile"] = dict(photoSource="bio", photo="new")
        other.update(qrz="IK1ZZZ",call="IK1ZZZ",profile={"name":"Different"})
        self.s.update(cwSkimmer=True,cwSkimmerRows=[{"contacts":{"stations":[other,first]}}])
        self.show()
        a,b = self.p.qrz_open["stations"]
        self.assertEqual(a["profile"]["photo"],"new")
        self.assertEqual(cw_photo_caption(a["profile"]), "Bio QRZ")
        self.assertEqual(cw_photo_caption(a["profile"], compact=True), "Bio QRZ")
        self.assertEqual(b["qrz"],"I1BBB")
        self.assertEqual(b["profile"]["name"],"Test")
        self.assertEqual(cw_photo_caption(b["profile"]), "")

    def test_country_and_flag_on_photo_cards_and_qrz_details(self):
        import base64
        import io
        from PIL import Image, ImageDraw
        from ic7300_spotpear import cw_country
        op = self.contacts["stations"][0]
        op.update(country="Sicily", code="it", call="IT9KQU", qrz="IT9KQU")
        self.assertEqual([cw_country(op, lang) for lang in ("it","en","fr","de","es")],
                         ["Sicilia","Sicily","Sicile","Sizilien","Sicilia"])
        # A distinct test color detects missing icons and overlap with other fields.
        color = (53, 12, 208)
        data = io.BytesIO()
        Image.new("RGB",(12,8),color).save(data,"PNG")
        op["flag"] = base64.b64encode(data.getvalue()).decode("ascii")
        for skim in (False, True):
            self.s.update(cwSkimmer=skim, cwSkimmerRows=[dict(channel=1,hz=600,wpm=20,
                          contacts=self.contacts,transcript="TEST")])
            self.show()
            self.assertGreaterEqual(sum(n for n, rgb in self.image.convert("RGB").getcolors(1024*600)
                                        if rgb == color),18*12)
        self.p.qrz_open = self.contacts
        self.p.draw_qrz(self.image, ImageDraw.Draw(self.image))
        self.assertGreaterEqual(sum(n for n, rgb in self.image.convert("RGB").getcolors(1024*600)
                                    if rgb == color),21*14)

    def test_drag_either_way_and_cards(self):
        for mode in ("CW","CWR"):
            self.s["mode"] = mode
            self.show()
            self.assertTrue(self.p.cw_swipe((940,227),(715,240),self.s))
            self.assertTrue(self.p.swap_cw)
            self.show()
            self.assertEqual(len(self.p.qrz_regions),2)
            for x in (100,460):
                self.assertTrue(self.p.handle_overlay(x,388,self.s))
                self.assertIs(self.p.qrz_open,self.contacts)
                self.assertTrue(self.p.handle_overlay(922,107,self.s))
            self.assertEqual(self.p.point(829,432)[0],240)
            self.assertFalse(self.p.handle_overlay(64,332,self.s))
            self.assertEqual(self.p.point(64,332),(-1,-1))
            self.assertTrue(self.p.cw_swipe((94,443),(517,440),self.s))
            self.assertFalse(self.p.swap_cw)
            self.show()
            self.assertEqual(self.p.point(330,448)[0],240)
            self.assertEqual(self.p.point(829,432),(-1,-1))

    def test_arrows_and_skimmer(self):
        for count in range(5):
            self.s.update(cwSkimmer=True,cwSkimmerRows=[
                dict(channel=i+1,hz=400+350*i,wpm=20,contacts=self.contacts,
                     transcript="TEST 123 " * 45) for i in range(count)])
            self.show()
            self.assertTrue(self.p.handle_overlay(766,97,self.s))
            self.assertTrue(self.p.swap_cw)
            self.show()
            for area, contacts in self.p.qrz_regions:
                x,y,r,b=area
                self.assertTrue(20<=x<r<=640 and 305<=y<b<=580,area)
            for x, name in [(717,"CW_AUTO_BUTTON"),(815,"CW_PITCH_BUTTON"),(937,"CW_SIDE_BUTTON")]:
                l,t,r,b=self.native[name]
                a,c=self.p.point(x,164)
                self.assertTrue(l<=a<r and t<=c<b)
            self.assertTrue(self.p.handle_overlay(141,334,self.s))
            self.assertFalse(self.p.swap_cw)

    def test_no_swaps_in_other_views(self):
        for key in ("qrz_open","qrz_settings","rf","rbn","ft8_cluster","tuner_open","full_panel"):
            prev=getattr(self.p,key)
            setattr(self.p,key,True)
            self.assertFalse(self.p.cw_swipe((215,430),(506,434),self.s))
            setattr(self.p,key,prev)
        for override in (dict(mode="USB"),dict(transmitting=True),dict(controllerStandby=True),
                         dict(digitalMode="FT8"),dict(sstv=True)):
            self.assertFalse(self.p.cw_swipe((215,430),(506,434),dict(self.s,**override)))
        self.assertFalse(self.p.swap_cw)

    def test_slider_taps_and_unintentional_drags(self):
        self.assertFalse(self.p.cw_swipe((244,353),(475,366),self.s))
        self.assertFalse(self.p.cw_swipe((204,455),(205,457),self.s))
        self.assertTrue(self.p.cw_swipe((211,390),(217,510),self.s))
        self.assertTrue(self.p.cw_swipe((240,360),(564,426),self.s))
        self.assertFalse(self.p.swap_cw)
        self.assertTrue(self.p.cw_swipe((210,461),(530,445),self.s))
        self.show()
        self.assertFalse(self.p.cw_swipe((730,204),(912,207),self.s))
        self.assertTrue(self.p.swap_cw)

    def test_raw_release_keeps_first_sample(self):
        touch=self.native["Touch"].__new__(self.native["Touch"])
        touch.fd, touch.pressed, touch.origin = -1, False, None
        def emit(*events):
            data=b"".join(self.native["TOUCH_EVENT"].pack(1,0,*e) for e in events)
            with patch("os.read", return_value=data):
                return list(touch.taps())
        self.assertEqual(emit((1,330,1),(3,0,939),(3,1,411),(0,0,0)),[])
        end=emit((3,0,726),(3,1,405),(0,0,0),(1,330,0))[0]
        self.assertEqual(touch.origin,(939,411))
        self.assertTrue(self.p.cw_swipe(touch.origin,end[:2],self.s))
        self.assertTrue(self.p.swap_cw)


if __name__=="__main__":
    unittest.main()
