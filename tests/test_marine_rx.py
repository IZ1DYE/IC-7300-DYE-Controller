"""Pure in-memory audio vectors. Never open a serial port or an audio device."""
import io
import sys
import unittest
import threading
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app"))
from ic7300_marine_dsp import Fax, FSK


def fsk(slots, n, inverted=False, offset=0, noise=.04):
    bits = ((np.asarray(slots)[:,None]>>np.arange(n))&1).ravel()
    f = np.repeat(1700+offset+np.where(bits ^ inverted,-85,85),120)
    samples = np.sin(np.cumsum(f)*np.pi/6000)
    x = np.r_[np.zeros(53),samples,np.zeros(5000)]
    return ((x+np.random.default_rng(42).normal(0,noise,len(x)))*12000).astype("<i2").tobytes()


def nav(inverted=False, damage=False):
    # ZCZC RE12 <CR><LF>TEST<CR><LF>NNNN, independent CCIR 476 fixture
    plain = [90,99,29,99,29,92,85,86,54,46,39,90,120,108,116,86,75,116,
             120,108,89,89,89,89]+[15]*6
    words = [102,15]*16
    for i,c in enumerate(plain):
        words.extend((c,plain[i-2] if i>=2 else 15))
    if damage:
        words[32+14*2] ^= 1
    return fsk(words,7,inverted,offset=15,noise=.14)


def dsc(bad=False):
    def pack(v):
        return v+128*int(format(format(v,'07b').count('0'),'03b')[::-1],2)
    # Individual test, two fictional MMSIs. No distress vector is put on the air.
    plain = [120,120,0,0,1,23,40,108,0,0,5,67,80,118,126,126,126,126,126,126,126,117]
    plain += [int(np.bitwise_xor.reduce(plain[1:])) ^ int(bad),117,117]
    raw = [125,111,125,110,125,109,125,108,125,107,125,106]
    for i,c in enumerate(plain):
        raw.extend((c,plain[i-2] if i>=2 else 105-i))
    return fsk(list(map(pack,raw)),10,True,offset=-11)


def fax(rows=20, false_phase=False):
    t = np.arange(6000)
    phase = np.where((t>730)&(t<1030),1,-1)
    bars = np.where((t//800)%2,1,-1)
    apt = lambda rate: np.where(np.sin(2*np.pi*t*rate/12000)>0,1,-1)
    tail = [phase]*5+[-bars]*8 if false_phase else []
    values = np.hstack([apt(300)]*4+[phase]*10+[bars]*rows+tail+[apt(450)]*5)
    return (14000*np.sin(np.cumsum(1900+425*values)*np.pi/6000)).astype("<i2").tobytes()


def read(rx, buf):
    out = []
    for i in range(0,len(buf),480):
        out.extend(rx.feed(buf[i:i+480]))
    return out


class TestDemod(unittest.TestCase):
    def test_nav(self):
        for inv in (False,True):
            rx = FSK("NAVTEX")
            out = read(rx,nav(inv,True))
            self.assertEqual([o["text"] for o in out],["ZCZC RE12\nTEST\nNNNN"])
            self.assertGreaterEqual(rx.corrected,1)

    def test_dsc(self):
        out = read(FSK("DSC"),dsc())
        self.assertEqual([o["sender"] for o in out],["000005678"])
        self.assertIn("Test",out[0]["text"])
        self.assertFalse(read(FSK("DSC"),dsc(True)))

    def test_wxfax(self):
        rx = Fax(425)
        read(rx,fax())
        self.assertTrue(rx.done)
        self.assertGreaterEqual(rx.lines,18)
        self.assertAlmostEqual(rx.offset,740,delta=25)
        self.assertTrue(rx.png().startswith(b"\x89PNG"))
        self.assertGreater(np.asarray(rx.image)[3].std(),100)

    def test_wxfax_false_phase_and_end_lock(self):
        rx = Fax(425)
        buf = fax(346,True)
        split = (4+10+346)*12000
        read(rx,buf[:split])
        self.assertEqual(rx.lines,345)
        first = rx.image.crop((0,0,rx.WIDTH,345)).tobytes()
        rx.manual()  # a second tap cannot discard the current image
        read(rx,buf[split:])
        self.assertTrue(rx.done)
        self.assertEqual(rx.lines,359)
        self.assertEqual(first,rx.image.crop((0,0,rx.WIDTH,345)).tobytes())
        before = rx.png()
        rx.manual()
        read(rx,buf[split:])  # phase-like ending with no new start
        self.assertEqual(rx.png(),before)
        self.assertFalse(rx.can_join)
        # A real APT and phase can still start a different, shorter chart.
        original = rx.page
        read(rx,fax())
        self.assertIsNot(original,rx.page)
        self.assertEqual(original.png(),before)
        self.assertTrue(rx.done)
        self.assertEqual(rx.lines,20)

    def test_silence_noise(self):
        for rx in [FSK("NAVTEX"),FSK("DSC"),Fax()]:
            self.assertFalse(read(rx,bytes(24000)+np.random.default_rng(98).integers(
                -1500,1500,120000,dtype="<i2").tobytes()))
            self.assertFalse(getattr(rx,"lines",0))
            self.assertIsNone(getattr(rx,"cursor",None))


class FakeStation:
    def __init__(self):
        self.trv = self.digital_mode = None
        self.serial = threading.Lock()
        self.transmitter = SimpleNamespace(lock=threading.Lock())
        self.msk_tx = SimpleNamespace(running=False)
        self.state = dict(hz=7016946,mode="CW",filter=2,transmitting=False)
        self.vfo = self.state["hz"]
        self.mode = bytes.fromhex("030002")
        self.writes = []
        self.ptt = b"\x00"

    def update(self,**params):
        self.state.update(params)

    def set_digital_mode(self,mode):
        self.digital_mode = mode

    def civ_mode(self,mode):
        return ("USB",2400) if mode[0]==1 else ("CW",500)

    def civ_filter_width(self,link,code):
        return 2400 if code==1 else 500

    def civ_link(self):
        return nullcontext(self)

    def civ_request(self,link,command,value=None):
        if command==bytes.fromhex("1c00") and value is None:
            return self.ptt
        if value is not None:
            self.writes.append(command)
            if command==bytes.fromhex("05"):
                self.vfo = int(value[::-1].hex())
                return
        if command==bytes.fromhex("2600"):
            if value is not None:
                self.mode = value
            return self.mode
        raise AssertionError("Unexpected CI-V command")

    def civ_frequency(self,link):
        return self.vfo

    def publish_frequency(self,hz):
        self.state.update(hz=hz)


class TestReceiver(unittest.TestCase):
    def setUp(self):
        from ic7300_marine import Marine
        self.s = FakeStation()
        self.m = Marine(self.s)
        self.thread = patch("ic7300_marine.threading.Thread.start")
        self.thread.start()
        self.addCleanup(self.thread.stop)

    def test_session_and_station_roles(self):
        from tempfile import TemporaryDirectory
        from ic7300_marine import Marine
        self.s.update(cwAi=True)
        for target in ("002371000", "002275100", "001234567"):
            self.m.rows.append(dict(mode="DSC",hz=8414500,utc="test",title="Test",
                                    text="test",target=target,sender="000123456"))
        with TemporaryDirectory() as d:
            path = Path(d)/"session.json"
            with patch.object(Marine,"_handoff",return_value=path):
                self.m.save_session()
                fresh = Marine(FakeStation())
                fresh.resume()
                self.assertFalse(path.exists())
                self.assertIsNone(fresh.active)
                self.assertFalse(fresh.radio.writes)
                self.assertTrue(fresh.radio.state["cwAi"])
                rows=fresh.snapshot()["messages"]
                self.assertEqual([r.get("role") for r in rows],["target","target",None])
                self.assertIn("Olympia",rows[0]["site"])
                self.assertIn("Gris-Nez",rows[1]["site"])
                self.assertNotIn("site",rows[2])

    def test_nav_schedule_and_shared_codes(self):
        from ic7300_marine import nav_schedule,identify
        at = 17*3600+20*60
        plan = nav_schedule(490000,at-1)
        self.assertEqual(plan["seconds"],1)
        self.assertEqual(plan["upcoming"]["station"],"La Maddalena / Niton")
        self.assertEqual(plan["upcoming"]["utc"],"17:20")
        self.assertEqual(plan["upcoming"]["kind"],"both")
        self.assertEqual(nav_schedule(490000,at)["window"],plan["upcoming"])
        self.assertIsNone(nav_schedule(490000,at+600)["window"])
        self.assertEqual(nav_schedule(490000,at)["seconds"],2400)
        self.assertEqual(nav_schedule(518000,at)["upcoming"]["utc"],"18:50")
        self.assertEqual(nav_schedule(490000,86399)["seconds"],2401)
        self.assertEqual(nav_schedule(518000,86399)["upcoming"]["station"],"Niton · UK")
        self.assertIsNone(nav_schedule(4209500,0))
        for prefix,body,place,role in (
                ("IV65","SANDETTIE HURN GUERNSEY","Niton · UK","probable"),
                ("IE94","ISSUED BY THE MET OFFICE","Niton · UK","probable"),
                ("IE02","LA MADDALENA RADIO","La Maddalena · IT","probable"),
                ("IA01","BULLETIN","La Maddalena / Niton","ambiguous")):
            row=identify(dict(mode="NAVTEX",hz=490000,code=prefix,text=body))
            self.assertEqual((row["site"],row["role"]),(place,role))

    def test_nav_live_lock_and_loss(self):
        import time
        m=self.m
        def signal():
            return m.snapshot()["navtex"]["signal"]
        self.assertEqual(signal(),"idle")
        m.start("NAVTEX",518000)
        self.assertEqual(signal(),"waiting")
        m.last=time.monotonic()
        m.level=-12
        m._decode(bytes(24000))
        self.assertEqual(signal(),"search")
        buf=nav(damage=True)
        seen=False
        for pos in range(0,len(buf),2400):
            m._decode(buf[pos:pos+2400])
            if m.snapshot()["navtex"].get("code")=="RE12":
                self.assertEqual(signal(),"locked")
                seen=True
                break
        self.assertTrue(seen)
        self.s.state["hz"]+=1
        self.assertEqual(signal(),"paused")
        self.s.state["hz"]-=1
        m.last-=2
        self.assertEqual(signal(),"waiting")
        m.last=time.monotonic()
        noise=np.random.default_rng(42).normal(0,3200,12000*5).astype("<i2").tobytes()
        for pos in range(0,len(noise),2400):
            m._decode(noise[pos:pos+2400])
        self.assertEqual(signal(),"search")
        self.assertNotIn("code",m.snapshot()["navtex"])
        m.stop()
        self.assertEqual(signal(),"idle")

    def test_return_and_switch(self):
        for mode,hz,dial in (("NAVTEX",490000,488300),("DSC",8414500,8412800),("WXFAX",7880000,7878100)):
            self.m.control(dict(action="start",mode=mode,hz=hz))
            self.assertEqual(self.s.vfo,dial)
            self.assertEqual(self.s.mode,bytes.fromhex("010001"))
            self.assertTrue(self.s.transmitter.lock.locked())
        self.m.control(dict(action="stop"))
        self.assertEqual((self.s.vfo,self.s.mode),(7016946,bytes.fromhex("030002")))
        self.assertFalse(self.s.transmitter.lock.locked())

    def test_reject(self):
        for mode,freq in (("NAVTEX",7100000),("TX",518000),("DSC",True)):
            with self.assertRaises(ValueError):
                self.m.control(dict(action="start",mode=mode,hz=freq))
        for ptt in (b"\x01",b""):
            self.s.ptt=ptt
            with self.assertRaises(ValueError):
                self.m.control(dict(action="start",mode="NAVTEX",hz=518000))
        self.assertFalse(self.s.writes)
        self.assertFalse(self.s.transmitter.lock.locked())

    def test_manual(self):
        self.m.start("NAVTEX",518000)
        self.s.vfo=517500
        self.m.stop()
        self.assertEqual(self.s.vfo,517500)

    def test_wxfax_picture_survives_stop_and_waiting(self):
        m = self.m
        m.start("WXFAX",7880000)
        self.assertTrue(m.snapshot()["faxManual"])
        m._decode(fax(64,True))
        done = m.snapshot()
        self.assertFalse(done["faxManual"])
        self.assertEqual(done["status"],"Fine carta")
        self.assertEqual(done["lines"],77)
        full,thumb = m.picture(False),m.picture(True)
        self.assertEqual(Image.open(io.BytesIO(full)).size,(1809,77))
        self.assertEqual(Image.open(io.BytesIO(thumb)).width,740)
        m.control({"action":"manual"})
        m.stop()
        self.assertEqual(m.snapshot()["lines"],77)
        self.assertEqual(m.picture(False),full)
        m.start("WXFAX",7880000)
        nextfax = fax()
        m._decode(nextfax[:15*12000])  # APT, phase, first partial line
        self.assertEqual(m.snapshot()["picture"],done["picture"])
        self.assertEqual(m.picture(True),thumb)
        m._decode(nextfax[15*12000:])
        self.assertEqual(m.snapshot()["lines"],20)
        self.assertNotEqual(m.picture(False),full)
        m.stop()

    def test_touch_mode_shortcuts(self):
        from ic7300_marine_touch import MarineScreen
        import json
        # A dashboard tap must never replace a different running reception.
        self.m.start("NAVTEX",518000)
        writes = list(self.s.writes)
        for selected,expected in (("NAVTEX",518000),("DSC",8414500),("WXFAX",7880000)):
            view = MarineScreen(lambda _: (json.dumps(self.m.snapshot()),{}),
                                None,entry_mode=selected)
            view.refresh()
            self.assertEqual((view.mode,view.hz),(selected,expected))
            self.assertEqual(self.m.active["hz"],518000)
            self.assertEqual(self.s.writes,writes)
        self.m.stop()

    @unittest.skipUnless(Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists(),
                         "requires Raspberry Pi fonts")
    def test_mode_menu_hit_areas(self):
        import runpy
        from PIL import Image
        from ic7300_spotpear import SpotpearPanel
        app = Path(__file__).resolve().parents[1]/"app"
        if not (app/"ic7300-kuman.py").is_file():
            app = Path(__file__).resolve().parent
        n = runpy.run_path(str(app/"ic7300-kuman.py"))
        p = SpotpearPanel(n)
        grid = list(n["menu_grid"]("Modo",None))
        local = [name for _,(name,path,data) in grid if path is None]
        self.assertEqual(local,["NAVTEX","DSC","WXFAX"])
        self.assertEqual(sum(cmd[1]=="/mode" for _,cmd in grid),17)
        self.assertNotIn("MARINE_OPEN",n)
        small = n["menu_screen"]("Modo",None,"")
        p.render("Modo",small,self.s.state,Image.new("RGB",(448,51)),[0.]*400,
                 0,True,False,None,None,None,"")
        for rect,(name,path,params) in grid:
            x1,y1,x2,y2 = rect
            self.assertTrue(0<=x1<x2<=480 and 48<y1<y2<=295, name)
            areas = [area for area,target in p.regions if target==rect]
            self.assertEqual(len(areas),1,name)
            l,t,r,b = areas[0]
            self.assertTrue(0<=l<r<=1024 and 0<=t<b<=600,name)
            x,y = (l+r)/2,(t+b)/2
            self.assertFalse(p.handle_overlay(x,y,self.s.state))
            self.assertTrue(n["inside"](rect,*p.point(x,y)),name)

    @unittest.skipUnless(Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists(),
                         "requires Raspberry Pi fonts")
    def test_wxfax_touch_retains_chart(self):
        from ic7300_marine_touch import MarineScreen
        import json
        def fetch(path):
            if path.startswith("/marine/chart.png"):
                return self.m.picture(True),{}
            return json.dumps(self.m.snapshot()).encode(),{}
        for large in (True,False):
            view = MarineScreen(fetch,None,large,entry_mode="WXFAX")
            def actions():
                view.due = 0
                view.draw()
                self.assertFalse(view.error)
                return [action for _,action in view.actions]
            self.m.start("WXFAX",7880000)
            self.assertIn("manual",actions())
            self.m._decode(fax(64,True))
            self.assertNotIn("manual",actions())
            self.assertEqual(view.last["lines"],77)
            chart = view.photo.tobytes()
            self.m.stop()
            self.assertNotIn("manual",actions())
            self.assertEqual(view.photo.tobytes(),chart)

    def test_touch(self):
        from ic7300_marine_touch import MarineScreen
        import json
        if not Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists():
            self.skipTest("Test with native Raspberry fonts")
        for large in (True,False):
            def poll(path):
                return json.dumps(self.m.snapshot()).encode(),{}
            view=MarineScreen(poll,lambda path,data:self.m.control(data),large)
            def tap(name):
                view.draw()
                (x,y,r,b)=next(rect for rect,act in view.actions if act==name)
                return view.tap((x+r)/2,(y+b)/2)
            for mode in ("DSC","WXFAX","NAVTEX"):
                self.assertTrue(tap(mode))
                tap("start")
                self.assertEqual(self.m.active["mode"],mode)
                old=view.zoom
                tap("+")
                self.assertGreater(view.zoom,old)
                old=view.lon
                x,y,r,b=view.box
                view.tap(x+54,y+33,(x+4,y+3))
                self.assertNotEqual(view.lon,old)
                tap("right")
                tap("stop")
                self.assertEqual(self.s.vfo,7016946)
            self.assertFalse(tap("close"))


if __name__ == "__main__":
    unittest.main()
