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

    def test_rbn_touch_rotation_keeps_the_release_off_the_radio_controls(self):
        from ic7300_spotpear import RbnScreen
        from types import SimpleNamespace
        p,s = self.p,self.s
        self.assertTrue(p.handle_overlay(595,28,s))
        r = p.rbn
        before = s.copy()
        p.full_panel = True
        r.set_map(True)
        touch = SimpleNamespace(origin=(197,353), x=197, y=353)
        gesture = self.native["rbn_gesture"]
        transform = self.native["np"].array([[1.,0.],[0.,1.],[0.,0.]])
        scene = dict(center=[45.,9.], paths=[[[45.,9.],[48.,11.],2]], labels=[])
        report = dict(scene=scene,spots=[],page=0,total=0,status="Live",own="I1TEST")
        with patch.object(RbnScreen,"fetch"), patch.object(RbnScreen,"tune") as tune:
            r.size_for(r.ROWS)
            r.result = (r.query(), report, None)
            self.show()
            first = r.map_image.tobytes()
            self.assertTrue(gesture(p,touch,transform,release=True))
            self.assertIsNone(r.camera)
            touch.x, touch.y = 271, 390
            self.assertTrue(gesture(p,touch,transform))
            self.assertEqual(r.camera, (67.5,-36.0))
            self.show()
            self.assertNotEqual(first, r.map_image.tobytes())
            # Repeated samples are relative to the original press, not cumulative.
            self.assertTrue(gesture(p,touch,transform))
            self.assertEqual(r.camera, (67.5,-36.0))
            r.result = (r.query(),report,None)
            self.show()
            self.assertEqual(r.camera, (67.5,-36.0))
            touch.x, touch.y = 958, 94
            self.assertTrue(gesture(p,touch,transform,release=True))
            self.assertTrue(p.full_panel)
            self.assertIsNone(r.drag_origin)
            self.assertEqual(r.camera[0],-90.)
            self.assertTrue(-180 <= r.camera[1] < 180)
            self.assertTrue(p.handle_overlay(182,554,s))
            self.assertIsNone(r.camera)
            self.show()
            self.assertEqual(first, r.map_image.tobytes())
            # A quick swipe can arrive entirely within one main loop iteration.
            touch.x, touch.y = 123,353
            self.assertTrue(gesture(p,touch,transform,release=True))
            self.assertEqual(r.camera,(45.,54.))
            touch.origin=(456,256)
            self.assertFalse(gesture(p,touch,transform,release=True))
            r.chooser="rx"
            touch.origin=(197,353)
            self.assertFalse(gesture(p,touch,transform,release=True))
            r.chooser=""
            r.set_map(False)
            self.assertFalse(gesture(p,touch,transform,release=True))
            tune.assert_not_called()
            self.assertEqual(s,before)

    def test_rbn_touch_zoom_buttons_and_reset_never_tune(self):
        from ic7300_spotpear import RbnScreen
        p,s = self.p,self.s
        self.assertTrue(p.handle_overlay(595,28,s))
        r = p.rbn
        before = s.copy()
        p.full_panel = True
        r.set_map(True)
        scene = dict(center=[45.,9.], paths=[[[45.,9.],[48.,11.],2],[[45.,9.],[45.,60.],1]],
                     labels=[[[45.,9.],True,"DEMO"], [[45.,60.],False,"FAR"]])
        report = dict(scene=scene,spots=[],page=0,total=0,status="Live",own="I1TEST")
        with patch.object(RbnScreen,"fetch"), patch.object(RbnScreen,"tune") as tune:
            r.size_for(r.ROWS)
            r.result = (r.query(), report, None)
            self.show()
            first = r.map_image.tobytes()
            self.assertTrue(p.handle_overlay(117,553,s))
            self.assertEqual(r.zoom,1)
            for level in (1.5,2,3,4,6,8,8):
                self.assertTrue(p.handle_overlay(274,553,s))
                self.assertEqual(r.zoom,level)
                self.show()
                self.assertEqual(r.map_image.size,(296,296))
                self.assertNotEqual(first,r.map_image.tobytes())
            self.assertTrue(p.handle_overlay(117,553,s))
            self.assertEqual(r.zoom,6)
            # An enlarged view fills the corners of the square.
            self.assertTrue(r.drag((50,206),(124,206),True))
            self.assertEqual(r.camera,(45.,1.5))
            self.show()
            zoomed = r.map_image.tobytes()
            r.result = (r.query(), report, None)
            self.show()
            self.assertEqual(r.zoom,6)
            self.assertEqual(zoomed,r.map_image.tobytes())
            self.assertTrue(p.handle_overlay(184,553,s))
            self.show()
            self.assertEqual(r.zoom,1)
            self.assertIsNone(r.camera)
            self.assertEqual(first,r.map_image.tobytes())
            self.assertTrue(p.handle_overlay(274,553,s))
            r.set_map(False)
            self.assertEqual(r.zoom,1)
            tune.assert_not_called()
            self.assertEqual(s,before)

    def test_rbn_report_navigation_never_tunes_and_restores_filters(self):
        from ic7300_spotpear import RbnScreen
        p,s = self.p,self.s
        def tap(x,y):
            self.assertTrue(p.handle_overlay(x,y,s))

        tap(595,28)
        r=p.rbn
        r.band, r.region, r.minimum = "20", "EUR", "10"
        with patch.object(RbnScreen,"fetch"), patch.object(RbnScreen,"tune") as tune:
            self.show()
            tap(830,278)
            self.assertTrue(p.full_panel)
            tap(711,144)
            tap(145,296)
            self.assertEqual(r.sort, "rx")
            self.show()
            tap(351,96)
            tap(528,97)
            self.assertTrue(r.mine and r.map_on)
            self.assertEqual((r.band,r.region,r.minimum),("","Global",""))
            r.spots=[dict(call="I1TEST",hz=7020000,utc="11:00",day="24/12",wpm="17",
                          tx="it",rx="de",spotter="DL1ABC",snr=10,deltaS=1.7,band="40",
                          receivers=1,countries=1,mc=False,eqsl=True)]
            self.show()
            tap(256,96)
            tap(351,244)
            self.assertFalse(r.focus)
            tap(528,97)
            self.assertEqual((r.band,r.region,r.minimum,r.sort),("20","EUR","10","rx"))
            tap(956,97)
            self.assertFalse(p.full_panel)
            self.show()
            tap(965,278)
            self.assertIsNone(p.rbn)
            tune.assert_not_called()
        self.assertEqual((s["hz"],s["transmitting"]), (7037000, False))

    def test_rbn_compact_rows_tuning_details_and_pages(self):
        from ic7300_spotpear import RbnScreen, PanelDraw
        from urllib.parse import parse_qs
        p,s = self.p,self.s
        before=s.copy()
        self.assertTrue(p.handle_overlay(598,29,s))
        r=p.rbn
        def display_page(count):
            self.show()
            query=parse_qs(r.query())
            self.assertEqual(int(query["size"][0]),count)
            self.assertEqual(int(query["page"][0]),r.page)
            r.total=2*count+1
            r.spots=[dict(call=f"I{i}TEST",hz=7020000+i*100,utc="11:00",day="24/12",wpm="17",
                          tx="it",rx="de",spotter="DL1ABC",snr=10,deltaS=1.7,band="40",
                          receivers=12,countries=8,mc=True,eqsl=True) for i in range(count)]
            self.show()
        def tap(x,y):
            if p.swap_audio and not p.full_panel:
                x,y=PanelDraw(None,(654,255,1004,584),(20,305,640,580)).point(x,y)
            self.assertTrue(p.handle_overlay(round(x),round(y),s))
        with patch.object(RbnScreen,"fetch"), patch.object(r,"tune") as tune, patch.object(r,"detail") as detail:
            for wide in (False,True):
                if wide:
                    tap(900,276)
                self.assertEqual(p.swap_audio,wide)
                display_page(7)
                for i in range(7):
                    tap(820,380+26*i)
                    tune.assert_called_once_with(r.spots[i],s)
                    tune.reset_mock()
                tap(820,359)  # heading
                tap(820,560)  # status
                tap(966,565)
                self.assertEqual(r.page,1)
                self.assertFalse(r.spots)
                tap(820,380)  # no stale tuning while fetching
                display_page(7)
                tap(695,565)
                self.assertEqual(r.page,0)
                tune.assert_not_called()
                detail.assert_not_called()
            display_page(7)
            last=r.spots[-1]
            tap(732,536)
            detail.assert_called_once_with(last)
            self.assertTrue(p.full_panel)
            detail.reset_mock()
            display_page(10)
            for i in range(10):
                tap(375,233+31*i)
                tune.assert_called_once_with(r.spots[i],s)
                tune.reset_mock()
            tap(375,207)
            tap(375,528)
            tap(955,554)
            self.assertEqual(r.page,1)
            display_page(10)
            tap(553,512)
            detail.assert_called_once_with(r.spots[-1])
            tap(365,95)  # globe
            self.show()
            tap(525,512)
            tap(529,95)  # personal reports
            tap(251,95)
            display_page(10)
            tap(375,512)
            tune.assert_not_called()
        self.assertEqual(s,before)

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

    def test_ai_cw_both_layouts_and_commands(self):
        toggle = self.native["toggle_cw_ai"]
        for skim in (False, True):
            for swapped in (False, True):
                for enabled in (False, True):
                    self.s.update(cwAi=enabled, cwSkimmer=skim, cwSkimmerRows=[
                        dict(channel=1, hz=550, wpm=20, contacts=self.contacts,
                             transcript="TEST", cwAiActive=enabled)])
                    self.p.swap_cw = swapped
                    self.show()
                    buttons = [a for a,t in self.p.regions if t == self.native["CW_AI_BUTTON"]]
                    self.assertEqual(len(buttons), 1)
                    l,t,r,b = buttons[0]
                    for point in ((l+2,t+2), (r-2,b-2), ((l+r)//2,(t+b)//2)):
                        self.assertFalse(self.p.handle_overlay(*point,self.s))
                        mapped = self.p.point(*point)
                        self.assertTrue(self.native["inside"](self.native["CW_AI_BUTTON"],*mapped))
                        for other in ("CW_CLEAR_BUTTON","CW_AUTO_BUTTON","CW_SKIMMER_BUTTON",
                                      "CW_PITCH_BUTTON","CW_SIDE_BUTTON","CW_SPECTRUM"):
                            self.assertFalse(self.native["inside"](self.native[other],*mapped))
                    with patch.dict(toggle.__globals__,post=unittest.mock.Mock()) as g:
                        toggle(self.s)
                        g["post"].assert_called_once_with("/cw-ai", {"enabled": not enabled})
        with patch.dict(toggle.__globals__,post=unittest.mock.Mock()) as g:
            toggle(dict(mode="CW",transmitting=True))
            toggle(dict(mode="USB",transmitting=False))
            g["post"].assert_not_called()

    def test_clear_button_and_qrz_overlay(self):
        for skim in (False, True):
            self.s.update(cwSkimmer=skim, cwSkimmerRows=[dict(channel=1, hz=550, wpm=20,
                          contacts=self.contacts, transcript="TEST")])
            for swapped in (False, True):
                self.p.swap_cw = swapped
                self.show()
                buttons = [area for area, target in self.p.regions if target == self.native["CW_CLEAR_BUTTON"]]
                self.assertEqual(len(buttons), 1)
                l,t,r,b = buttons[0]
                for x,y in ((l+1,t+1), (r-1,b-1), ((l+r)//2,(t+b)//2)):
                    self.assertFalse(self.p.handle_overlay(x,y,self.s))
                    mapped = self.p.point(x,y)
                    self.assertTrue(self.native["inside"](self.native["CW_CLEAR_BUTTON"],*mapped))
                    for target in ("CW_SPECTRUM", "CW_SKIMMER_BUTTON", "CW_PITCH_BUTTON", "CW_AUTO_BUTTON"):
                        self.assertFalse(self.native["inside"](self.native[target],*mapped))
            self.p.qrz_open = self.contacts
            self.s["cwClearRevision"] = self.s.get("cwClearRevision", 0) + 1
            self.show()
            self.assertIsNone(self.p.qrz_open)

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
