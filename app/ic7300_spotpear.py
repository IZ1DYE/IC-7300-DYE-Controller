"""Native 1024×600 interface for the Spotpear display."""
import base64
import ctypes
from functools import lru_cache
import gettext
import io
import json
import re
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont, ImageOps
from ic7300_i18n import tr, current_language, flag_image, LANGUAGES
from ic7300_dx_cluster import RBN_BANDS, RBN_SPEEDS, RBN_REGIONS, BANDS
import ic7300_js8
import ic7300_rbn
from ic7300_updates import VERSION
from ic7300_bands import SLOT_SECONDS, display_mhz
from ic7300_rtty import MARK_HZ, RTTY_MODES


SIZE = (1024, 600)
BACKGROUND = "#08111b"
SURFACE = "#101f2d"
INSET = "#0b1722"
LINE = "#30485a"
TEXT = "#eef5fc"
MUTED = "#9fb6c8"
MINT = "#9cf1d5"
BLUE = "#287edc"
RED = "#ff7580"
CYAN = "#5cd8ff"
AMBER = "#ffd077"
TRACE = "#ff9575"
FONTS = Path("/usr/share/fonts/truetype/dejavu")
LABEL = ImageFont.truetype(str(FONTS / "DejaVuSans.ttf"), 14)
SMALL = ImageFont.truetype(str(FONTS / "DejaVuSans.ttf"), 12)
STAMP = ImageFont.truetype(str(FONTS / "DejaVuSans.ttf"), 11)
TITLE = ImageFont.truetype(str(FONTS / "DejaVuSans-Bold.ttf"), 19)
MONO = ImageFont.truetype(str(FONTS / "DejaVuSansMono.ttf"), 15)
DIGITS = ImageFont.truetype(str(FONTS / "DejaVuSansMono-Bold.ttf"), 74)


def bounded(text, font, max_width):
    text = str(text)
    if font.getlength(text) <= max_width:
        return text
    while text and font.getlength(text + "…") > max_width:
        text = text[:-1]
    return text + "…"


def cw_photo_caption(profile, *, compact=False):
    source = profile.get("photoSource")
    if source == "bio":
        return "Bio QRZ"
    if source == "local":
        if compact:
            return "Locale" if current_language() == "it" else "Local"
        return "Foto locale" if current_language() == "it" else "Local photo"
    return ""


def cw_profile_fields(profile):
    return [(label, profile[key]) for label, key in (("Name:", "name"), ("QTH:", "qth"))
            if profile.get(key)]


def draw_cw_fields(out, fields, left, y, width, font, step):
    indent = round(font.getlength("Name:")) + 6
    for label, value in fields:
        out.text((left,y),label,fill=CYAN,font=font,anchor="lm")
        out.text((left+indent,y),bounded(value,font,width-indent),fill=TEXT,font=font,anchor="lm")
        y += step


def fitted_photo(photo, width, height):
    """Keep scaled copies on the cached station image, outside the audio loop."""
    cache = photo.info.setdefault("dye_profile_sizes", {})
    size = (width, height)
    if size not in cache:
        scaled = photo.copy()
        scaled.info.clear()
        scaled.thumbnail(size, Image.Resampling.LANCZOS)
        cache[size] = scaled
    return cache[size]


@lru_cache(maxsize=5)
def country_labels(language):
    return gettext.translation("iso_3166-1", languages=[language], fallback=True)


def cw_country(person, language):
    country = person.get("country") or "—"
    if country == "Sicily":
        return tr("Sicilia", language)
    return country_labels(language).gettext(country)


@lru_cache(maxsize=8)
def qrz_image(url):
    """Render a QR code locally on demand. A plain link remains available without the library."""
    class Code(ctypes.Structure):
        _fields_ = [("version", ctypes.c_int), ("width", ctypes.c_int),
                    ("data", ctypes.POINTER(ctypes.c_ubyte))]
    try:
        lib = ctypes.CDLL("libqrencode.so.4")
        lib.QRcode_encodeString8bit.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        lib.QRcode_encodeString8bit.restype = ctypes.POINTER(Code)
        lib.QRcode_free.argtypes = [ctypes.POINTER(Code)]
        lib.QRcode_free.restype = None
    except (OSError, AttributeError):
        return None
    ptr = lib.QRcode_encodeString8bit(url.encode("ascii"), 0, 1)
    if not ptr:
        return None
    try:
        size = ptr.contents.width
        if not 21 <= size <= 177:
            return None
        pixels = bytes(0 if bit & 1 else 255 for bit in ptr.contents.data[:size*size])
    finally:
        lib.QRcode_free(ptr)
    image = ImageOps.expand(Image.frombytes("L", (size, size), pixels), 4, fill=255)
    side = (232 // image.width) * image.width
    return image.resize((side, side), Image.Resampling.NEAREST)


class PanelDraw:
    """Reflow panel coordinates while preserving text size and stroke widths."""

    def __init__(self, draw, source, target):
        self.draw = draw
        self.source = source
        self.target = target

    def point(self, x, y):
        l, t, r, b = self.source
        tl, tt, tr, tb = self.target
        return tl+(x-l)*(tr-tl)/(r-l), tt+(y-t)*(tb-tt)/(b-t)

    def rect(self, area):
        return (*self.point(*area[:2]), *self.point(*area[2:]))

    def rounded_rectangle(self, area, *args, **kwargs):
        self.draw.rounded_rectangle(self.rect(area), *args, **kwargs)

    def text(self, xy, *args, **kwargs):
        self.draw.text(self.point(*xy), *args, **kwargs)


class RbnScreen:
    OPEN = (575, 14, 625, 45)
    SPLIT_CLOSE = (937, 261, 995, 289)
    SWAP = (872, 261, 930, 289)
    FULL = (810, 261, 866, 289)
    SPLIT_FIELDS = (
        ((663, 292, 738, 320), "band"),
        ((742, 292, 817, 320), "speed"),
        ((821, 292, 888, 320), "region"),
        ((892, 292, 951, 320), "sort"),
    )
    SPLIT_DIRECTION = (955, 292, 995, 320)
    SPLIT_MAP = (663,323,748,351)
    SPLIT_MINE = (752,323,906,351)
    SPLIT_FILTERS = (910,323,995,351)
    SPLIT_PREVIOUS = (663, 551, 723, 578)
    SPLIT_NEXT = (935, 551, 995, 578)

    # Draw and hit-test in the same logical coordinates, including after ⇄.
    SPLIT_TOP, SPLIT_PITCH, SPLIT_ROWS = 367, 26, 7
    SPLIT_MHZ = (784, 856)
    TOP, PITCH, ROWS = 218, 31, 10
    MHZ = (322, 452)

    def split_choices(self):
        for index, (_, value, label) in enumerate(self.choices()):
            x, y = 667 + index % 3 * 109, 346 + index // 3 * 39
            yield (x, y, x + 104, y + 34), value, label

    # Each row represents a TX. Only its frequency tunes the radio.
    LIST = (222, 79, 292, 116)
    MAP = (299, 79, 436, 116)
    MINE = (443, 79, 625, 116)
    BACK = (632, 79, 833, 116)
    CLOSE = (926, 79, 986, 116)
    FIELDS = (((37,126,133,162),"band"), ((139,126,240,162),"speed"),
              ((246,126,346,162),"region"), ((352,126,540,162),"rx"),
              ((546,126,668,162),"minimum"), ((674,126,755,162),"sort"))
    DIRECTION = (760,126,800,162)
    MEMBER_FILTERS = (((806,126,879,162),"only_mc","Solo MC"),((884,126,987,162),"only_eqsl","Solo eQSL"))
    PREVIOUS = (850,535,912,573)
    NEXT = (921,535,986,573)
    TURNS = (((37,532,87,576),-45), ((152,532,241,576),0), ((306,532,356,576),45))
    ZOOM_OUT = (94,532,145,576)
    ZOOM_IN = (248,532,299,576)
    ZOOM_LEVELS = (1, 1.5, 2, 3, 4, 6, 8)
    DISC_X, DISC_Y, DISC_SIZE = 49, 205, 296

    def init_reports(self):
        self.map_on = self.mine = self.expand = False
        self.focus = self.rx = self.minimum = ""
        self.turn = self.choice_page = self.total = 0
        self.info = {}
        self.saved_filters = None
        self.center_globe()

    def show_mine(self):
        fields = ("band","speed","region","rx","minimum","sort","descending","only_mc","only_eqsl")
        if not self.mine:
            self.saved_filters = {k:getattr(self,k) for k in fields}
            self.band = self.speed = self.rx = self.minimum = ""
            self.region, self.sort, self.descending = "Global", "utc", True
            self.only_mc = self.only_eqsl = False
        else:
            for k,v in self.saved_filters.items():
                setattr(self,k,v)
        self.center_globe()
        self.mine = not self.mine
        self.focus, self.chooser, self.turn = "", "", 0
        self.reset_list()

    def detail(self, spot):
        self.focus = spot["call"]
        self.center_globe()
        self.turn = 0
        self.reset_list()

    def set_map(self, enabled):
        self.map_on, self.turn = enabled, 0
        self.center_globe()
        self.next_fetch = 0

    def center_globe(self):
        self.camera = self.drag_origin = self.map_image = None
        self.zoom_index = 0

    @property
    def zoom(self):
        return self.ZOOM_LEVELS[self.zoom_index]

    def zoom_step(self, delta):
        index = max(0, min(len(self.ZOOM_LEVELS)-1, self.zoom_index+delta))
        if self.zoom_index != index:
            self.zoom_index = index
            self.drag_origin = self.map_image = None

    def rotate(self, view, dlat, dlon):
        lat,lon = view
        camera = (round(max(-90., min(90., lat+dlat)), 1), round((lon+dlon+180.)%360.-180., 1))
        if camera != self.camera:
            self.camera = camera
            self.map_image = None

    def drag(self, start, end, release):
        # Capture the gesture at its origin, including a release over a spot or X.
        if not self.map_on or self.chooser:
            self.drag_origin = None
            return False
        sx,sy = start
        r = self.DISC_SIZE / 2
        if self.drag_origin is None and not (self.DISC_X <= sx < self.DISC_X+self.DISC_SIZE and
                                             self.DISC_Y <= sy < self.DISC_Y+self.DISC_SIZE):
            return False
        if self.drag_origin is None and (sx-self.DISC_X-r)**2 + (sy-self.DISC_Y-r)**2 > r*r and self.zoom == 1:
            return False
        scene = self.info.get("scene")
        dx,dy = float(end[0]-sx), float(end[1]-sy)
        if scene and (self.drag_origin is not None or dx*dx+dy*dy >= 25):
            if self.drag_origin is None:
                self.drag_origin = self.camera or tuple(scene["center"])
            scale = 180. / (self.DISC_SIZE * self.zoom)
            self.rotate(self.drag_origin, dy*scale, -dx*scale)
        if release:
            self.drag_origin = None
        return True

    def draw_globe(self, out):
        scene = self.info.get("scene")
        if scene and self.map_image is None:
            # Keep the geometry on the display. Reproject only when it changes.
            paths = [(tuple(a),tuple(b),color) for a,b,color in scene["paths"]]
            labels = [(tuple(pos),tx,call) for pos,tx,call in scene["labels"]]
            view = self.camera or scene["center"]
            image = ic7300_rbn.globe_image(*view, paths, labels, zoom=self.zoom)
            self.map_image = image.resize((self.DISC_SIZE,)*2, Image.Resampling.BILINEAR)
        if self.map_image is not None:
            out._image.paste(self.map_image, (self.DISC_X,self.DISC_Y))

    def leave_full(self):
        self.chooser = ""
        self.focus = ""
        self.set_map(False)
        self.reset_list()

    def choose(self, key):
        self.chooser = "" if self.chooser==key else key
        self.choice_page = 0

    def items(self):
        if self.chooser == "rx":
            countries = self.info.get("options",[])
            return [("",tr("Tutti"))]+sorted(((k,self.country(k)) for k in countries),key=lambda p:p[1])
        if self.chooser == "minimum":
            return [("",tr("Tutti"))]+[(str(k),"≥ "+str(k)+" dB") for k in (0,5,10,15,20,25,30,40)]
        if self.chooser == "sort":
            return [("freq","MHz"),("utc","UTC"),("wpm","WPM"),("snr","SNR"),("rx","RX")]
        if self.chooser == "band":
            return [("",tr("Tutte"))]+[(k,k+" m") for k in RBN_BANDS]
        if self.chooser == "region":
            return [(k,k) for k in RBN_REGIONS]
        return [("",tr("Tutte"))]+[(k,k+" WPM") for k in RBN_SPEEDS]

    def choices(self):
        for i,(value,label) in enumerate(self.items()[self.choice_page*20:][:20]):
            x,y = 38+i%4*238,216+i//4*61
            yield (x,y,x+226,y+51),value,label

    def tap_split(self,x,y,state):
        if self.contains(self.SPLIT_CLOSE,x,y):
            if self.chooser:
                self.chooser=""
                return True
            return False
        for rect,field in self.SPLIT_FIELDS:
            if self.contains(rect,x,y):
                self.choose(field)
                return True
        if self.chooser:
            for rect,value,_ in self.split_choices():
                if self.contains(rect,x,y):
                    setattr(self,self.chooser,value)
                    self.chooser=""
                    self.reset_list()
                    break
            return True
        if self.contains(self.SPLIT_DIRECTION,x,y):
            self.descending=not self.descending
            self.reset_list()
        elif self.contains(self.SPLIT_MINE,x,y):
            self.show_mine()
            self.expand=True
        elif self.contains(self.SPLIT_MAP,x,y):
            self.set_map(True)
            self.expand=True
        elif self.contains(self.SPLIT_FILTERS,x,y):
            self.expand=True
        elif self.contains(self.SPLIT_PREVIOUS,x,y):
            self.change_page(-1)
        elif self.contains(self.SPLIT_NEXT,x,y):
            self.change_page(1)
        elif 663 <= x < 995 and y >= self.SPLIT_TOP:
            i, dy = divmod(y-self.SPLIT_TOP, self.SPLIT_PITCH)
            if i < min(len(self.spots), self.SPLIT_ROWS) and dy < self.SPLIT_PITCH-1:
                i = int(i)
                spot=self.spots[i]
                if self.SPLIT_MHZ[0] <= x < self.SPLIT_MHZ[1] and not self.mine:
                    self.tune(spot,state)
                else:
                    self.detail(spot)
                    self.expand=True
        return True

    def country(self,key):
        name=self.info.get("places",{}).get(key,{}).get("country") or key or "—"
        return country_labels(current_language()).gettext(name)

    @staticmethod
    @lru_cache(maxsize=256)
    def icon(encoded):
        return Image.open(io.BytesIO(base64.b64decode(encoded))).convert("RGB").resize((24,16),Image.Resampling.NEAREST)

    def flag(self,out,key,x,y):
        encoded=self.info.get("places",{}).get(key,{}).get("flag")
        if encoded:
            out._image.paste(self.icon(encoded),(x,y-8))

    @staticmethod
    def level(spot):
        db=spot.get("snr")
        color=MUTED if db is None else "#6af1ae" if db>=20 else "#55ceff" if db>=10 else "#ffba62"
        return ("—" if db is None else f"{db:g}"),color

    @staticmethod
    def delta_s(spot):
        value = spot.get("deltaS")
        if value is None:
            return "—"
        text = f"{value:+.1f}" if value else "0.0"
        return text if current_language() == "en" else text.replace(".", ",")

    def station(self,out,spot,rx,x,y,width):
        k=spot["rx" if rx else "tx"]
        call=spot["spotter" if rx else "call"]
        self.flag(out,k,x,y)
        out.text((x+32,y-7),bounded(call,MONO,width-35),fill=TEXT,font=MONO,anchor="lm")
        out.text((x+32,y+7),bounded(self.country(k),SMALL,width-35),fill=MUTED,font=SMALL,anchor="lm")

    def row_background(self, out, spot, i, *, split=False):
        if split:
            left, right, y, pitch = 663, 995, self.SPLIT_TOP+i*self.SPLIT_PITCH, self.SPLIT_PITCH
        else:
            left, right, y, pitch = 382 if self.map_on else 37, 987, self.TOP+i*self.PITCH, self.PITCH
        selected = self.selection == (spot["call"],spot["hz"])
        shade = "#122637" if i % 2 else INSET
        out.rounded_rectangle((left,y,right-1,y+pitch-2),4,
                              fill="#184b7b" if selected else shade,
                              outline="#65aaff" if selected else None)
        if not (self.mine or self.map_on or selected):
            x1,x2 = self.SPLIT_MHZ if split else self.MHZ
            out.rounded_rectangle((x1,y+1,x2-1,y+pitch-3),4,fill="#113338")
        return y + pitch//2

    @staticmethod
    def draw_badges(out, spot, x, y):
        for active, label, width, bg, edge in ((spot.get("eqsl"), "eQSL", 38, "#174d3c", "#65d798"), (spot.get("mc"), "MC", 24, "#523b20", "#e8ba6a")):
            if active:
                out.rounded_rectangle((x,y-8,x+width,y+8),4,fill=bg,outline=edge)
                out.text((x+width/2,y),label,font=SMALL,fill=edge,anchor="mm")
            x+=width+3

    def draw_split(self, presenter, out, state):
        presenter.card(out, (654, 255, 1004, 584))
        out.text((664,275),bounded(tr("RBN ufficiale"),TITLE,142),fill=CYAN,font=TITLE,anchor="lm")
        noop = (-1,-1,-1,-1)
        presenter.control(out,self.SPLIT_CLOSE,"X",noop)
        presenter.control(out,self.SWAP,"⇄",noop,accent=presenter.swap_audio)
        presenter.control(out,self.FULL,"Full",noop)
        titles = (self.band + " m" if self.band else "Banda", self.speed or "WPM", self.region,
                  {"freq":"MHz","utc":"UTC","wpm":"WPM","snr":"SNR","rx":"RX"}[self.sort])
        for (area, _), title in zip(self.SPLIT_FIELDS, titles):
            presenter.control(out,area,title,noop)
        presenter.control(out,self.SPLIT_DIRECTION,"↓" if self.descending else "↑",noop)
        if self.chooser:
            for rect,value,label in self.split_choices():
                presenter.control(out,rect,label,noop,accent=value == getattr(self,self.chooser))
            return
        self.size_for(self.SPLIT_ROWS)
        presenter.control(out,self.SPLIT_MAP,"Globo",noop)
        presenter.control(out,self.SPLIT_MINE,"Chi mi riceve?",noop,accent=self.mine)
        presenter.control(out,self.SPLIT_FILTERS,"Filtri",noop,accent=bool(self.rx or self.minimum or self.only_eqsl or self.only_mc))
        wide = isinstance(out, PanelDraw) and out.target[2]-out.target[0] >= 600
        font = LABEL if wide else STAMP
        # The wider side has room for the receiving callsign as well as TX.
        columns = [(667, 53 if wide else 36, "UTC", "lm"),
                   (701 if wide else 705, 137 if wide else 77, "TX", "lm"),
                   (sum(self.SPLIT_MHZ)//2, 115 if wide else 70, "MHz", "mm")]
        if wide:
            columns += [(859, 87, "RX", "lm"), (920, 35, "WPM", "mm"),
                        (938, 26, "dB", "mm"), (956, 35, "ΔS", "mm")]
        else:
            columns += [(872, 30, "WPM", "mm"), (899, 23, "dB", "mm"),
                        (928, 32, "ΔS", "mm")]
        columns.append((992, 43, "RX/P", "rm"))
        for x,_,label,anchor in columns:
            out.text((x,self.SPLIT_TOP-8),label,fill=MUTED,font=STAMP,anchor=anchor)
        for i,spot in enumerate(self.spots[:self.SPLIT_ROWS]):
            y=self.row_background(out,spot,i,split=True)
            db,color=self.level(spot)
            values=[(spot["utc"], MUTED), (spot["call"], TEXT),
                    (f"{spot['hz']/1e6:.6f}", MUTED if self.mine else MINT)]
            if wide:
                values.append((spot["spotter"], TEXT))
            values += [(spot["wpm"] or "—",TEXT), (db,color), (self.delta_s(spot),TEXT),
                       (f"{spot['receivers']}/{spot['countries']}",CYAN)]
            for (x,width,_,anchor),(value,c) in zip(columns,values):
                face = SMALL if wide and font.getlength(str(value)) > width else font
                out.text((x,y),bounded(value,face,width),fill=c,font=face,anchor=anchor)
        if self.page:
            presenter.control(out,self.SPLIT_PREVIOUS,"‹",noop)
        if (self.page+1)*self.SPLIT_ROWS<self.total:
            presenter.control(out,self.SPLIT_NEXT,"›",noop)
        start=self.page*self.SPLIT_ROWS
        shown=min(len(self.spots),self.SPLIT_ROWS)
        status=self.tune_feedback or self.status or (f"{start+1}–{start+shown} / {self.total}" if shown else "—")
        out.text((829,557),bounded(status,SMALL,350 if wide else 204),fill={"ok":MINT,"wait":AMBER,"error":RED}.get(self.tune_state,MUTED),font=SMALL,anchor="mm")

        status = str(state.get("cwAfcStatus","")).removeprefix("AFC ")
        if state.get("cwSkimmer"):
            status = " ".join(f"CW{r['channel']} {r['hz']}" for r in state.get("cwSkimmerRows", [])[:2])
        afc = ("AFC ON" + (" · "+status if status else "")) if state.get("cwAfc") else "AFC OFF"
        out.text((829,573),bounded(afc,SMALL,350 if wide else 204),fill=CYAN,font=SMALL,anchor="mm")

    def __init__(self, base):
        self.base = base
        self.limit=self.SPLIT_ROWS
        self.init_reports()
        self.source = 'official'
        self.band = self.speed = ""
        self.region = "Global"
        self.only_mc = self.only_eqsl = self.only_cwqrs = False
        self.sort = "utc"
        self.descending = True
        self.chooser = ""
        self.spots = []
        self.page = 0
        self.status = "Caricamento spot RBN…"
        self.selection = None
        self.tune_feedback = ""
        self.tune_state = ""
        self.tune_busy=False
        self.selection=None
        self.next_fetch = 0
        self.result = None
        self.worker = None

    @staticmethod
    def contains(rect, x, y):
        return rect[0] <= x < rect[2] and rect[1] <= y < rect[3]

    def size_for(self,n):
        if self.limit!=n:
            self.limit=n
            self.reset_list()

    def query(self):
        return urlencode(dict(source=self.source, reports=1, map=int(self.map_on), mine=int(self.mine),
                              focus=self.focus, rx=self.rx, min=self.minimum, turn=self.turn, geometry="touch",
                              page=self.page, size=self.limit, band=self.band, speed=self.speed,
                              region=self.region, sort=self.sort, mc=int(self.only_mc),
                              eqsl=int(self.only_eqsl), cwqrs=int(self.only_cwqrs),
                              dir="desc" if self.descending else "asc"))

    def fetch(self, query):
        try:
            with urllib.request.urlopen(self.base + "/rbn-spots?" + query, timeout=9) as response:
                data = json.load(response)
            if "places" not in data:
                raise ValueError("RBN")
            image = None
            if data.get("globe"):
                image = Image.open(io.BytesIO(base64.b64decode(data.pop("globe")))).convert("RGB")
                image = image.resize((296,296),Image.Resampling.LANCZOS)
            self.result = (query,data,image)
        except (OSError,ValueError):
            self.result = (query,None,None)

    def refresh(self):
        if self.result is not None:
            query,data,image=self.result
            self.result=None
            if query==self.query():
                if data is not None:
                    self.info=data
                    self.spots=data["spots"]
                    self.page,self.total=data["page"],data["total"]
                    self.map_image=image
                    self.status="" if "Live" in data["status"] else data["status"]
                    if not self.info.get("own"):
                        self.status=tr("Imposta il nominativo di stazione")
                    elif self.info.get("historyError"):
                        self.status=tr("Storico non disponibile")
                    elif not self.spots and not self.status:
                        self.status=tr("Nessun rapporto locale con questi filtri" if self.mine else "Nessuno spot con questi filtri")
                else:
                    self.status=tr("Spot RBN non disponibili")
                    self.spots=[]
                    self.map_image=None
                    self.info={}
                    self.total=0
        now=time.monotonic()
        if now>=self.next_fetch and (self.worker is None or not self.worker.is_alive()):
            self.next_fetch=now+15
            self.worker=threading.Thread(target=self.fetch,args=(self.query(),),daemon=True)
            self.worker.start()

    def tune(self, spot, state):
        if self.tune_busy:return
        self.tune_busy=True
        self.tune_state="wait"
        self.tune_feedback=f"Sintonia · {spot['call']}"
        threading.Thread(target=self.tune_worker,args=(spot,state.copy()),daemon=True).start()

    def tune_worker(self,spot,state):
        try:self._tune(spot,state)
        finally:self.tune_busy=False

    def _tune(self, spot, state):
        self.tune_state="error"
        if any(state.get(key) for key in ("transmitting", "ft8TxBusy", "mskTxBusy", "rfHz")):
            self.status = "Sintonia RBN disponibile in RX e fuori TRV"
            self.tune_feedback = "Sintonia non disponibile"
            return
        data = json.dumps(dict(source=spot.get("source","rbn"), hz=spot["hz"], call=spot["call"])).encode()
        request = urllib.request.Request(self.base + "/dx-tune", data,
                                         {"Content-Type": "application/json", "Origin": self.base})
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                result = json.load(response)
            self.status = result["message"]
            if result.get("spotHz", result.get("hz")) == spot["hz"] and result.get("mode") in ("CW", "CWR"):
                self.selection = (spot["call"], spot["hz"])
                self.tune_state="ok"
                self.tune_feedback = f"VFO OK · {spot['call']} · {result['hz']/1e6:.6f}"
            else:
                self.tune_feedback = "Sintonia non confermata"
        except urllib.error.HTTPError as error:
            try:
                self.status = json.load(error).get("message", "Sintonia RBN non disponibile")
            except ValueError:
                self.status = "Sintonia RBN non disponibile"
        except (OSError, ValueError):
            self.status = "Sintonia RBN non disponibile"
        if not self.status.startswith("VFO confermato"):
            self.tune_feedback = self.status

    def reset_list(self, *, first=True):
        if first:
            self.page=0
        self.spots=[]
        self.tune_feedback=""
        self.status="Caricamento spot RBN…"
        self.next_fetch=0
        self.map_image=None

    def change_page(self, delta):
        if self.chooser:
            self.choice_page=max(0,min(self.choice_page+delta,(len(self.items())-1)//20))
        elif 0 <= self.page+delta and (self.page+delta)*self.limit < self.total:
            self.page+=delta
            self.reset_list(first=False)

    def tap(self,x,y,state):
        if self.contains(self.CLOSE,x,y):
            if self.chooser:
                self.chooser=""
                return True
            return False
        for rect,field in self.FIELDS:
            if self.contains(rect,x,y):
                self.choose(field)
                return True
        if self.contains(self.PREVIOUS,x,y) or self.contains(self.NEXT,x,y):
            self.change_page(-1 if self.contains(self.PREVIOUS,x,y) else 1)
            return True
        if self.chooser:
            for rect,value,_ in self.choices():
                if self.contains(rect,x,y):
                    setattr(self,self.chooser,value)
                    self.chooser=""
                    self.reset_list()
                    break
            return True
        if self.contains(self.MINE,x,y):
            self.show_mine()
        elif self.contains(self.LIST,x,y) or self.contains(self.MAP,x,y):
            self.set_map(self.contains(self.MAP,x,y))
        elif self.contains(self.BACK,x,y) and self.focus:
            self.focus=""
            self.center_globe()
            self.turn=0
            self.reset_list()
        elif self.contains(self.DIRECTION,x,y):
            self.descending=not self.descending
            self.reset_list()
        elif self.map_on and x<360:
            if self.contains(self.ZOOM_OUT,x,y) or self.contains(self.ZOOM_IN,x,y):
                self.zoom_step(1 if self.contains(self.ZOOM_IN,x,y) else -1)
                return True
            for rect,delta in self.TURNS:
                if self.contains(rect,x,y):
                    scene = self.info.get("scene")
                    if scene:
                        if delta:
                            self.rotate(self.camera or scene["center"], 0, delta / self.zoom)
                        else:
                            self.center_globe()
                    else:
                        if not delta:
                            self.center_globe()
                        self.turn=(self.turn+delta)%360 if delta else 0
                        self.next_fetch=0
        elif (382 if self.map_on else 37)<=x<987 and y>=self.TOP:
            i,dy=divmod(y-self.TOP,self.PITCH)
            if i < min(len(self.spots),self.ROWS) and dy < self.PITCH-1:
                i=int(i)
                spot=self.spots[i]
                if not self.map_on and self.MHZ[0]<=x<self.MHZ[1] and not self.mine:
                    self.tune(spot,state)
                elif not self.focus and not self.mine:
                    self.detail(spot)
        else:
            for rect,field,_ in self.MEMBER_FILTERS:
                if self.contains(rect,x,y):
                    setattr(self,field,not getattr(self,field))
                    self.reset_list()
                    break
        return True

    def draw(self,presenter,out,state):
        self.size_for(self.ROWS)
        noop=(-1,-1,-1,-1)
        def button(area,text,on=False):
            presenter.control(out,area,text,noop,accent=on)

        presenter.card(out,(20,68,1004,584))
        out.text((37,98),bounded(tr("RBN ufficiale"),TITLE,178),fill=CYAN,font=TITLE,anchor="lm")
        button(self.LIST,"Spot",not self.map_on)
        button(self.MAP,"Mappamondo",self.map_on)
        button(self.MINE,"Chi mi riceve?",self.mine)
        if self.focus:
            button(self.BACK,"‹  "+tr("Tutti gli spot"))
        else:
            out.text((644,98),bounded(self.info.get("own","") if self.mine else
                     f"VFO  {((state.get('hz') or 0) / 1e6):.6f} MHz",MONO,265),font=MONO,fill=MINT,anchor="lm")
        button(self.CLOSE,"X")
        titles=(self.band+" m" if self.band else "Banda",self.speed or "WPM","TX "+self.region,
                "RX · "+self.country(self.rx) if self.rx else "Paese RX",
                ("≥ "+self.minimum+" dB") if self.minimum else "SNR · dB",
                {"freq":"MHz","utc":"UTC","wpm":"WPM","snr":"SNR","rx":"RX"}[self.sort])
        for (area,key),title in zip(self.FIELDS,titles):
            button(area,title,self.chooser==key or bool(getattr(self,key)) and key in ("rx","minimum"))
        button(self.DIRECTION,"↓" if self.descending else "↑")
        for area,field,label in self.MEMBER_FILTERS:
            button(area,label,getattr(self,field))
        if self.chooser:
            out.text((38,188),dict((k,tr(title)) for (_,k),title in zip(self.FIELDS,titles))[self.chooser],
                     font=MONO,fill=CYAN,anchor="lm")
            for area,value,label in self.choices():
                button(area,label,value==getattr(self,self.chooser))
            if self.choice_page:
                button(self.PREVIOUS,"‹")
            if (self.choice_page+1)*20<len(self.items()):
                button(self.NEXT,"›")
            out.text((47,553),"↑  "+tr("Filtri"),font=LABEL,fill=MUTED,anchor="lm")
            return

        info=self.info
        context=(self.focus or info.get("own",""))+" · "+tr("Storico locale")+" · 24 h" if self.mine else (
                self.focus or tr("Ultimo rapporto per TX"))+" · 20 min"
        out.text((38,183),bounded(context,LABEL,332),fill=MINT,font=LABEL,anchor="lm")
        totals=f"{info.get('calls',0)} TX     {info.get('receivers',0)} RX     {info.get('countries',0)} {tr('Paesi')}     {info.get('reports',0)} {tr('rapporti')}"
        out.text((985,183),bounded(totals,MONO,594),fill=CYAN,font=MONO,anchor="rm")
        if self.map_on:
            out.rounded_rectangle((36,203,357,526),12,fill=INSET,outline=LINE)
            self.draw_globe(out)
            for area, symbol, enabled in ((self.ZOOM_OUT,"−",self.zoom_index>0),
                                          (self.ZOOM_IN,"+",self.zoom_index<len(self.ZOOM_LEVELS)-1)):
                x1,y1,x2,y2 = area
                out.rounded_rectangle(area,8,fill="#15456a" if enabled else INSET,
                                      outline="#469cce" if enabled else LINE)
                out.text(((x1+x2)//2,(y1+y2)//2-1),symbol,font=TITLE,
                         fill=TEXT if enabled else MUTED,anchor="mm")
            for (area,_),label in zip(self.TURNS,("←","Centra","→")):
                button(area,label)
            headers=((387,"UTC"),(453,"TX · MHz"),(639,"RX"),(823,"SNR · ΔS"),(913,"WPM" if self.focus or self.mine else "RX / "+tr("Paesi")))
        else:
            headers=((46,"UTC"),(124,"TX"),(331,"MHz"),(460,"WPM"),(522,"RX"),(705,"SNR · ΔS"),
                     (795,"eQSL / MC"),(897,"Banda" if self.focus or self.mine else "RX / "+tr("Paesi")))
        for x,label in headers:
            out.text((x,self.TOP-11),bounded(tr(label),SMALL,86),fill=MUTED,font=SMALL,anchor="lm")
        for i,spot in enumerate(self.spots[:self.ROWS]):
            y=self.row_background(out,spot,i)
            left=388 if self.map_on else 46
            out.text((left,y-7 if self.mine else y),spot["utc"],fill=MUTED,font=LABEL,anchor="lm")
            if self.mine:
                out.text((left,y+7),spot["day"],fill=MUTED,font=STAMP,anchor="lm")
            mhz=f"{spot['hz']/1e6:.6f}"
            if self.map_on:
                self.flag(out,spot["tx"],453,y)
                out.text((485,y-7),bounded(spot["call"],MONO,143),font=MONO,fill=TEXT,anchor="lm")
                out.text((485,y+7),mhz,font=SMALL,fill=MUTED,anchor="lm")
            else:
                self.station(out,spot,False,124,y,191)
                out.text((331,y),mhz,fill=MUTED if self.mine else MINT,font=MONO,anchor="lm")
                out.text((460,y),spot["wpm"] or "—",fill=TEXT,font=MONO,anchor="lm")
                self.draw_badges(out,spot,795,y)
            self.station(out,spot,True,639 if self.map_on else 522,y,177)
            db,color=self.level(spot)
            x=823 if self.map_on else 705
            out.text((x,y-7 if spot.get("deltaS") is not None else y),db+(" dB" if spot["snr"] is not None else ""),fill=color,font=MONO,anchor="lm")
            if spot.get("deltaS") is not None:
                out.text((x,y+7),"≈ "+self.delta_s(spot)+" S",fill=TEXT,font=SMALL,anchor="lm")
                out.rounded_rectangle((x+71,y-11,x+75,y+11),2,fill=LINE)
                out.rounded_rectangle((x+71,y+11-min(22,max(3,spot["snr"]*.55)),x+75,y+11),2,fill=color)
            if self.focus or self.mine:
                badge=(spot["wpm"] or "—") if self.map_on else spot["band"]+" m"
            else:
                badge=f"{spot['receivers']}/{spot['countries']} ›"
            out.text((940,y),bounded(badge,MONO,85),font=MONO,fill=CYAN,anchor="mm")
        if not self.spots:
            out.text((684 if self.map_on else 512,342),bounded(self.status,LABEL,555),fill=AMBER,font=LABEL,anchor="mm")
        if self.page:
            button(self.PREVIOUS,"‹")
        if (self.page+1)*self.ROWS<self.total:
            button(self.NEXT,"›")
        if self.map_on:
            out.text((385,541),bounded(tr("ΔS stimato sul rumore · 6 dB per punto S"),SMALL,365),font=SMALL,fill=MUTED,anchor="lm")
            factor = f"{self.zoom:g}×"
            if current_language() != "en":
                factor = factor.replace(".", ",")
            out.text((65,513),factor,fill=CYAN,font=LABEL,anchor="mm")
            out.text((219,513),bounded(tr("Trascina per ruotare")+" · "+tr("DXCC indicativo"),STAMP,258),
                     font=STAMP,fill=MUTED,anchor="mm")
            for x,txt,col in [(385,"▲ TX","#fff1bd"),(446,"● <10","#ffba62"),(518,"● 10–19","#55ceff"),(606,"● ≥20 dB","#6af1ae")]:
                out.text((x,564),txt,font=SMALL,fill=col,anchor="lm")
        else:
            note=tr("Rapporti raccolti con RBN attivo" if self.mine else "Tocca la frequenza per la sintonia")
            out.text((40,565),tr("ΔS stimato sul rumore · 6 dB per punto S"),font=SMALL,fill=MUTED,anchor="lm")
            out.text((40,541),bounded(self.tune_feedback or self.status or note,LABEL,655),
                     fill=AMBER if self.status or self.tune_state=="error" else MUTED,font=LABEL,anchor="lm")
        text=f"{self.page*self.ROWS+1}–{self.page*self.ROWS+len(self.spots)} / {self.total}" if self.spots else "—"
        out.text((841,553),text,font=LABEL,fill=MUTED,anchor="rm")

class LiveDxCluster:
    OPEN=(480,14,569,45)
    CLOSE=(950,398,991,428)
    HISTORY=(883,398,944,428)
    OPTIONS=(925,430,991,448)
    FULL=(760,398,821,428)
    SWAP=(827,398,877,428)
    FULL_CLOSE=(935,80,987,118)
    FULL_HISTORY=(710,80,920,118)
    FULL_OPTIONS=(37,135,180,171)
    FULL_PREVIOUS=(37,533,170,573)
    FULL_NEXT=(853,533,987,573)
    FULL_ROWS=8
    PREVIOUS=(667,549,747,575)
    NEXT=(911,549,991,575)
    PERIODS=(5,10,15,30,60,180,360)
    ROWS=3

    def __init__(self, base):
        self.base=base
        self.band=""
        self.mode=""
        self.minutes=15
        self.page=0
        self.data={}
        self.result=None
        self.worker=None
        self.next_fetch=0
        self.selected=None
        self.notice=""
        self.tuning=False

    def reset(self):
        self.data={}
        self.page=0
        self.next_fetch=0
        self.selected=None
        self.notice=""

    @staticmethod
    def mode_for(state):
        if state.get("sstv"): return "SSTV"
        mode = state.get("digitalMode") or state.get("mode") or ""
        return {"CWR":"CW","CW-R":"CW","RTTYR":"RTTY","RTTY-R":"RTTY","JS8":"JS8Call","USB":"SSB","LSB":"SSB","PKTUSB":"SSB","PKTLSB":"SSB"}.get(mode,mode)

    def refresh(self,state):
        hz=state.get("rfHz") or state.get("hz") or 0
        band=next((name for name,lo,hi in BANDS if lo<=hz<=hi),"")
        mode=self.mode_for(state)
        if (band,mode)!=(self.band,self.mode):
            self.band,self.mode=band,mode
            self.reset()
        if self.result is not None:
            query,data=self.result
            self.result=None
            if query==(self.band,self.mode,self.minutes):
                self.data=data
                self.page=min(self.page,max(0,(len(data.get("spots",[]))-1)//self.ROWS))
        if self.band and time.monotonic()>=self.next_fetch and (self.worker is None or not self.worker.is_alive()):
            self.next_fetch=time.monotonic()+5
            self.worker=threading.Thread(target=self.fetch,args=((self.band,self.mode,self.minutes),),daemon=True)
            self.worker.start()

    def fetch(self,query):
        band,mode,minutes=query
        try:
            url=self.base+"/dx-cluster?"+urlencode(dict(band=band,mode=mode,minutes=minutes))
            with urllib.request.urlopen(url,timeout=8) as response:
                data=json.load(response)
            data["spots"]=[row for row in data.get("spots",[]) if row.get("mode")==mode]
        except (OSError,ValueError):
            data={"status":"DX Cluster non disponibile","spots":[]}
        self.result=query,data

    def tune(self,spot):
        try:
            payload={key:spot[key] for key in ("hz","call","spotter","utc")}
            req=urllib.request.Request(self.base+"/dx-tune",json.dumps(payload).encode(),{"Content-Type":"application/json","Origin":self.base})
            with urllib.request.urlopen(req,timeout=8) as response:
                result=json.load(response)
            self.selected=spot
            self.notice=result.get("message","VFO confermato")
        except (OSError,ValueError,KeyError):
            self.notice="Sintonia DX non disponibile"
        finally:
            self.tuning=False

    def tap(self,x,y,state):
        if RbnScreen.contains(self.CLOSE,x,y): return False
        if RbnScreen.contains(self.HISTORY,x,y):
            self.minutes=self.PERIODS[(self.PERIODS.index(self.minutes)+1)%len(self.PERIODS)]
            self.reset()
        elif RbnScreen.contains(self.PREVIOUS,x,y): self.page=max(0,self.page-1)
        elif RbnScreen.contains(self.NEXT,x,y): self.page=min(self.page+1,max(0,(len(self.data.get("spots",[]))-1)//self.ROWS))
        elif 667<=x<991 and 460<=y<544:
            index=self.page*self.ROWS+int((y-460)//28)
            self.select_row(index,state)
        return True

    def select_row(self,index,state):
        rows=self.data.get("spots",[])
        if index<len(rows) and not self.tuning:
            if any(state.get(key) for key in ("transmitting","ft8TxBusy","mskTxBusy","js8TxBusy","rfHz")):
                self.notice="Sintonia disponibile in RX e fuori TRV"
            else:
                self.tuning=True
                self.notice="Sintonia in corso"
                threading.Thread(target=self.tune,args=(rows[index],),daemon=True).start()

    def tap_full(self,x,y,state):
        if RbnScreen.contains(self.FULL_HISTORY,x,y):
            self.minutes=self.PERIODS[(self.PERIODS.index(self.minutes)+1)%len(self.PERIODS)]
            self.reset()
        elif RbnScreen.contains(self.FULL_PREVIOUS,x,y):
            self.page=max(0,self.page-1)
        elif RbnScreen.contains(self.FULL_NEXT,x,y):
            self.page=min(self.page+1,max(0,(len(self.data.get("spots",[]))-1)//self.FULL_ROWS))
        elif 37<=x<987 and 209<=y<497:
            self.select_row(self.page*self.FULL_ROWS+int((y-209)//36),state)

    def draw_full(self,presenter,out):
        presenter.card(out,(20,68,1004,584))
        noop=(-1,-1,-1,-1)
        out.text((37,100),f"DX Cluster · {self.mode or '—'} · {self.band or '—'}",font=TITLE,fill=CYAN,anchor="lm")
        presenter.control(out,self.FULL_HISTORY,f"{self.minutes} min" if self.minutes<60 else f"{self.minutes//60} h",noop)
        presenter.control(out,self.FULL_CLOSE,"X",noop)
        presenter.control(out,self.FULL_OPTIONS,"Opzioni",presenter.native["DX_BUTTON"])
        rows=self.data.get("spots",[])
        self.page=min(self.page,max(0,(len(rows)-1)//self.FULL_ROWS))
        status=self.notice or self.data.get("node") or "Caricamento spot…"
        out.text((200,153),bounded(status,LABEL,770),font=LABEL,fill=MUTED,anchor="lm")
        columns=(53,225,465,690)
        for x,label in zip(columns,("UTC","Nominativo","MHz","Spotter")):
            out.text((x,193),label,font=LABEL,fill=MUTED,anchor="lm")
        for i,row in enumerate(rows[self.page*self.FULL_ROWS:(self.page+1)*self.FULL_ROWS]):
            y=209+i*36
            selected=row==self.selected
            out.rounded_rectangle((37,y,987,y+33),5,fill="#184b7b" if selected else INSET,outline="#65aaff" if selected else LINE)
            for x,width,value,color in zip(columns,(165,230,215,285),(row.get("utc",""),row["call"],f"{row['hz']/1e6:.6f}",row.get("spotter","")),(TEXT,TEXT,MINT,TEXT)):
                out.text((x,y+16),bounded(value,LABEL,width),font=LABEL,fill=color,anchor="lm")
        if self.page:presenter.control(out,self.FULL_PREVIOUS,"‹",noop)
        if (self.page+1)*self.FULL_ROWS<len(rows):presenter.control(out,self.FULL_NEXT,"›",noop)
        start=self.page*self.FULL_ROWS
        out.text((512,553),f"{start+1 if rows else 0}–{min(start+self.FULL_ROWS,len(rows))} / {len(rows)}",font=LABEL,fill=MUTED,anchor="mm")

    def draw(self,presenter,out):
        presenter.card(out,(654,392,1004,584))
        out.text((667,413),bounded("DX "+(self.mode or "—")+" · "+(self.band or "—"),LABEL,90),fill=CYAN,font=LABEL,anchor="lm")
        noop=(-1,-1,-1,-1)
        presenter.control(out,self.HISTORY,f"{self.minutes} min" if self.minutes<60 else f"{self.minutes//60} h",noop)
        presenter.control(out,self.CLOSE,"X",noop)
        presenter.control(out,self.FULL,"Full",noop)
        if presenter.cw_layout:
            presenter.control(out,self.SWAP,"⇄",noop,accent=presenter.swap_audio)
        rows=self.data.get("spots",[])
        status=self.notice or ("Caricamento storico…" if self.data.get("historyPending") else "Storico non disponibile" if self.data.get("historyError") else ("Nessuno spot "+self.mode) if not rows else f"{self.data.get('node','')} · {len(rows)} spot")
        out.text((667,438),bounded(status,SMALL,252),font=SMALL,fill=MUTED,anchor="lm")
        presenter.control(out,self.OPTIONS,"Opzioni",presenter.native["DX_BUTTON"])
        for x,label in ((673,"UTC"),(727,"Call"),(827,"MHz"),(916,"Spotter")):
            out.text((x,451),label,font=SMALL,fill=MUTED,anchor="lm")
        for i,row in enumerate(rows[self.page*self.ROWS:(self.page+1)*self.ROWS]):
            y=460+i*28
            chosen=row==self.selected
            out.rounded_rectangle((667,y,991,y+26),5,fill="#184b7b" if chosen else INSET,outline="#65aaff" if chosen else LINE)
            for x,width,value in ((673,52,row.get("utc","")),(727,98,row["call"]),(827,87,f"{row['hz']/1e6:.6f}"),(916,72,row.get("spotter",""))):
                out.text((x,y+13),bounded(value,SMALL,width),font=SMALL,fill=MINT if x==827 else TEXT,anchor="lm")
        if self.page: presenter.control(out,self.PREVIOUS,"‹",noop)
        if (self.page+1)*self.ROWS<len(rows): presenter.control(out,self.NEXT,"›",noop)
        out.text((829,562),f"{min(self.page*self.ROWS+1,len(rows))}–{min((self.page+1)*self.ROWS,len(rows))} / {len(rows)}",font=SMALL,fill=MUTED,anchor="mm")


class RfScreen:
    OPEN = (36, 315, 226, 346)
    CLOSE = (0,0,0,0)
    PLOT = (36, 354, 625, 414)
    FALL = (36, 416, 625, 553)

    def __init__(self, base):
        self.base = base
        self.sample = None
        self.waterfall = None
        self.history_bounds = None
        self.sequence = None
        self.poll_at = 0
        self.polling = self.tuning = False
        self.status = "Tocca un picco per sintonizzare il VFO."

    def refresh(self):
        if not self.polling and time.monotonic() >= self.poll_at:
            self.polling = True
            threading.Thread(target=self.poll, daemon=True).start()

    def poll(self):
        try:
            with urllib.request.urlopen(self.base + "/rf-scope", timeout=2) as response:
                data = json.load(response)
            frame = data.get("frame")
            if not frame or not frame["levels"] or frame["high"] <= frame["low"]:
                self.sample = None
                return
            bounds = frame["low"], frame["high"]
            changed = not self.sample or self.sample[0] != bounds
            if changed or data["sequence"] != self.sequence:
                palette = [(v//3,v//2,min(255, v*2)) for v in
                           (max(0,min(160,int(v))) for v in frame["levels"])]
                row = Image.new("RGB", (len(palette), 1))
                row.putdata(palette)
                width = self.FALL[2] - self.FALL[0]
                height = self.FALL[3] - self.FALL[1]
                waterfall = Image.new("RGB", (width,height), INSET)
                if self.waterfall is not None and self.history_bounds:
                    old_low,old_high=self.history_bounds
                    low,high=bounds
                    if old_high>low and old_low<high and abs((old_high-old_low)-(high-low))<1:
                        shift=round((old_low-low)*width/(high-low))
                        waterfall.paste(self.waterfall.crop((0,0,width,height-3)),(shift,3))
                        self.history_bounds=(old_low+shift*(high-low)/width,old_high+shift*(high-low)/width)
                    else:self.history_bounds=bounds
                else:self.history_bounds=bounds
                waterfall.paste(row.resize((width,3),Image.Resampling.NEAREST), (0,0))
                self.waterfall = waterfall
                self.sequence = data["sequence"]
            self.sample = bounds, frame["levels"], time.monotonic()
        except (OSError, ValueError, KeyError):
            self.sample = None
        finally:
            self.poll_at = time.monotonic() + .85
            self.polling = False

    def tap(self, x, y, state):
        if RbnScreen.contains(self.CLOSE, x, y):
            return False
        if self.tuning or not any(RbnScreen.contains(area,x,y) for area in (self.PLOT,self.FALL)):
            return True
        sample = self.sample
        if not sample or time.monotonic() - sample[2] > 2.5:
            self.status = "Attendi un frame RF aggiornato."
            return True
        if state.get("transmitting") or state.get("rfHz"):
            self.status = "Sintonia disponibile in RX e fuori da TRV."
            return True
        low, high = sample[0]
        left, _, right, _ = self.PLOT
        hz = round(low + (high-low) * (x-left) / (right-left))
        self.tuning = True
        threading.Thread(target=self.tune, args=(hz,low,high), daemon=True).start()
        return True

    def tune(self, hz, low, high):
        request = urllib.request.Request(self.base + "/rf-tune",
            json.dumps(dict(hz=hz,low=low,high=high)).encode(),
            {"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                actual = json.load(response)["hz"]
            self.status = f"VFO confermato a {actual/1e6:.6f} MHz"
            print(f"Spotpear RF: richiesti {hz} Hz, confermati {actual} Hz", flush=True)
        except urllib.error.HTTPError as error:
            try:
                reply = json.load(error)
                self.status = reply.get("error") or reply.get("message") or "Sintonia RF non disponibile."
            except ValueError:
                self.status = "Sintonia RF non disponibile."
        except (OSError, ValueError, KeyError):
            self.status = "Sintonia RF non disponibile."
        finally:
            self.tuning = False

    def draw(self, presenter, image, out, state):
        # Keep the waterfall history, but request frames only while it is on screen.
        self.refresh()
        presenter.card(out,(20,305,640,580))
        presenter.control(out,self.OPEN,"Panorama RF ↔",(-1,-1,-1,-1),accent=True)
        out.text((625,330),"AFC ON" if state.get("cwAfc") else "AFC OFF",fill=MINT if state.get("cwAfc") else MUTED,font=SMALL,anchor="rm")
        out.rectangle(self.PLOT,fill=INSET)
        out.rectangle(self.FALL,fill=INSET)
        sample = self.sample
        if sample:
            (low,high), levels, _ = sample
            left,top,right,bottom = self.PLOT
            if self.waterfall is not None:
                image.paste(self.waterfall,self.FALL[:2])
            points = [(left+i*(right-left)/max(1,len(levels)-1),
                       bottom-max(0,min(160,v))*(bottom-top)/160) for i,v in enumerate(levels)]
            if len(points)>1:
                out.line(points,fill=TRACE,width=2)
            hz = state.get("hz")
            if hz is not None and low <= hz <= high:
                x = left+(right-left)*(hz-low)/(high-low)
                out.line((x,top,x,bottom),fill=AMBER)
            for x,hz,anchor in ((left,low,"lm"),((left+right)//2,(low+high)/2,"mm"),(right,high,"rm")):
                out.text((x,566),f"{hz/1e6:.4f}",fill=MUTED,font=SMALL,anchor=anchor)
        else:
            out.text((330,407),"Attesa dati CI-V",fill=MUTED,font=LABEL,anchor="mm")
        out.text((235,331),bounded(self.status,SMALL,329),fill=MINT,font=SMALL,anchor="lm")


class QrzSettings:
    """Modal QRZ form. Consume every tap without passing events to the radio."""
    CLOSE = (917, 65, 984, 108)
    CHECK = (31, 522, 255, 574)
    SAVE = (266, 522, 554, 574)
    REMOVE = (683, 522, 990, 574)

    def __init__(self, status):
        import ic7300_qrz_panel as panel
        self.labels = panel.LABELS.get(current_language(), panel.LABELS["en"])
        self.fields = dict(username="", password="", previous="")
        self.selected = "username"
        self.layout = "ABC"
        self.enabled = bool(status and status not in ("off", "config"))
        self.busy = self.confirming = False
        self.message = "config" if status == "config" else ""
        self.last = time.monotonic()

    def clear(self):
        for key in self.fields:
            self.fields[key] = ""
        self.selected, self.layout = "username", "ABC"
        self.confirming = False

    def inputs(self):
        if self.enabled:
            yield "username", "user", (32, 146, 305, 192)
            yield "password", "password", (317, 146, 621, 192)
            yield "previous", "current", (633, 146, 990, 192)
        else:
            yield "username", "user", (32, 146, 444, 192)
            yield "password", "password", (456, 146, 990, 192)

    def keys(self):
        import string
        grid = {"ABC": string.ascii_uppercase, "abc": string.ascii_lowercase,
                "123/!": string.punctuation}[self.layout]
        chars = grid + string.digits[:36-len(grid)]
        for idx, char in enumerate(chars):
            x, y = 32 + idx % 9 * 85, 248 + idx // 9 * 65
            yield char, (x, y, x+77, y+57)
        for idx, char in enumerate(("ABC", "abc", "123/!", "⌫")):
            y = 248 + idx*65
            yield char, (798, y, 990 if idx != 3 else 889, y+57)
        yield " ", (899, 443, 990, 500)

    def submit(self, action):
        import ic7300_qrz_panel as panel
        data = {"action": action}
        if action != "disable":
            if not self.fields["username"].strip() or not self.fields["password"]:
                self.message = "invalid"
                return
            data.update(username=self.fields["username"], password=self.fields["password"])
        if self.enabled and action != "check":
            if not self.fields["previous"]:
                self.message = "previous"
                self.selected, self.layout = "previous", "abc"
                return
            data["previous"] = self.fields["previous"]
        if action == "disable" and not self.confirming:
            self.confirming = True
            self.message = "confirm"
            return
        self.confirming = False
        self.busy, self.message = True, "pending"

        def run():
            try:
                code, result = panel.update(data)
                if code == 200 and action != "check":
                    self.enabled = action == "save"
                    self.clear()
                if code != 200:
                    self.fields["password"] = self.fields["previous"] = ""
                self.message = result
            except Exception:
                self.clear()
                self.message = "network"
            finally:
                data.clear()
                self.last = time.monotonic()
                self.busy = False
        threading.Thread(target=run, daemon=True, name="qrz-settings").start()

    def tap(self, x, y):
        self.last = time.monotonic()
        if self.busy:
            return True
        def hit(box):
            return RbnScreen.contains(box, x, y)
        if hit(self.CLOSE):
            self.clear()
            return False
        if self.enabled and hit(self.REMOVE):
            self.submit("disable")
            return True
        self.confirming, self.message = False, ""
        if hit(self.CHECK) or hit(self.SAVE):
            self.submit("check" if hit(self.CHECK) else "save")
            return True
        for key, _, box in self.inputs():
            if hit(box):
                self.selected = key
                self.layout = "ABC" if key == "username" else "abc"
                return True
        for char, box in self.keys():
            if not hit(box):
                continue
            field = self.selected
            if char == "⌫":
                self.fields[field] = self.fields[field][:-1]
            elif len(char) > 1:
                self.layout = char
            elif len(self.fields[field]) < (80 if field == "username" else 256):
                self.fields[field] += char
            break
        return True

    def draw(self, out):
        labels = self.labels
        it = current_language() == "it"
        def button(box, text, active=False, danger=False):
            x, y, r, b = box
            bg = "#713542" if danger else "#1a62a4" if active else "#192f44"
            edge = RED if danger else CYAN if active else "#406282"
            out.rounded_rectangle(box, 9, fill=bg, outline=edge)
            out.text(((x+r)//2,(y+b)//2), text, fill=TEXT, font=TITLE, anchor="mm")
        out.rounded_rectangle((20,56,1004,588),12,fill=SURFACE,outline=LINE)
        out.text((33,86),labels["title"],font=TITLE,fill=CYAN,anchor="lm")
        out.text((228,86),"QRZ XML Callbook   ·   "+labels["enabled" if self.enabled else "off"],
                 font=LABEL,fill=MINT if self.enabled else MUTED,anchor="lm")
        button(self.CLOSE,"X")
        for key, label, box in self.inputs():
            x, y, right, bottom = box
            active = self.selected == key
            out.text((x+1,y-17),labels[label],font=LABEL,fill=CYAN if active else TEXT,anchor="lm")
            out.rounded_rectangle(box,7,fill=INSET,outline=CYAN if active else LINE,width=2)
            text = self.fields[key]
            if key != "username":
                text = "•"*len(text)
            text = text[-((right-x-40)//10):] + ("│" if active else "")
            out.text((x+12,y+23),text,font=MONO,fill=TEXT,anchor="lm")
        code = self.message
        info = labels[code] if code else labels["currentHint" if self.enabled else "intro"]
        color = MINT if code.startswith(("saved","checked","removed")) else AMBER if code else MUTED
        out.text((33,219),bounded(info,LABEL,952),fill=color,font=LABEL,anchor="lm")
        for char, box in self.keys():
            button(box, ("Spazio" if it else "Space") if char == " " else char, self.layout==char)
        button(self.CHECK,labels["check"])
        button(self.SAVE,labels["save"],True)
        if self.enabled:
            caption = ("Conferma rimozione" if it else "Confirm removal") if self.confirming else labels["disable"]
            button(self.REMOVE,caption,danger=True)
        else:
            out.text((986,547),"Password locale  ·  Nessun acquisto automatico" if it else
                     "Stored on this Pi  ·  No automatic purchases",font=LABEL,fill=MUTED,anchor="rm")


class SpotpearPanel:
    QRZ_SETUP = (772, 14, 818, 45)
    QRZ_CLOSE = (894, 83, 958, 131)
    CW_SWAP = (742, 78, 790, 116)
    CW_SWAP_BACK = (116, 313, 168, 351)
    CW_LEFT = (20, 305, 640, 580)
    CW_RIGHT = (654, 68, 1004, 580)
    TUNE = (441, 83, 563, 118)
    TUNER = (413, 358, 607, 405)
    TUNE_CLOSE = (200, 358, 392, 405)
    TUNE_CONFIRM = (630, 358, 822, 405)

    def start_tuner(self, toggle=False, baseline=False, compare=False):
        request = urllib.request.Request(self.native["BASE"] + "/antenna-tune",
            (b'{"action":"baseline","confirmed":true}' if baseline else
             b'{"action":"disable"}' if toggle else b'{"action":"compare"}' if compare else b'{"confirmed":true}'),
            {"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(request,timeout=19) as response:
                self.tuner_notice = json.load(response)["message"]
        except urllib.error.HTTPError as error:
            try:
                reply = json.load(error)
                self.tuner_notice = reply.get("message") or reply.get("error")
            except ValueError:
                self.tuner_notice = "Esito accordatura non disponibile."
        except (OSError,ValueError,KeyError):
            self.tuner_notice = "Esito accordatura non disponibile."
        finally:
            self.tuner_busy = False

    def __init__(self, native):
        self.native = native
        self.qrz_open = None
        self.qrz_settings = None
        self.qrz_regions = []
        self.qrz_photos = {}
        self.qrz_fetching = False
        self.qrz_status = None
        self.regions = []
        self.js8_peers = []
        self.rbn = None
        self.ft8_cluster = None
        self.ft8_history = []
        self.ft8_history_key = None
        self.sstv_saved = None
        self.sstv_saved_hz = None
        self.sstv_saved_at = 0
        self.rf = None
        self.rf_history = None
        self.main_active = False
        self.swap_audio = False
        self.swap_cw = False
        self.cw_layout = False
        self.full_panel = False
        self.tuner_open = self.tuner_busy = False
        self.tuner_notice = None
        self.tuner_baseline_confirm = False

    def can_swap_cw(self, state):
        return (self.main_active and self.cw_layout and state.get("mode") in ("CW", "CWR")
                and not state.get("sstv") and not state.get("digitalMode")
                and state.get("transmitting") is False and not state.get("controllerStandby")
                and not (self.qrz_open or self.qrz_settings or self.tuner_open or self.full_panel
                         or self.rf or self.rbn or self.ft8_cluster))

    def rbn_drag(self, start, end, release):
        if (self.main_active and self.rbn and (self.full_panel or not self.cw_layout)
                and not (self.qrz_settings or self.qrz_open or self.tuner_open)):
            return self.rbn.drag(start, end, release)
        return False

    def cw_swipe(self, start, end, state):
        """Consume a drag before the release can tune a peak or open a card."""
        if not self.can_swap_cw(state):
            return False
        inside = RbnScreen.contains
        if not any(inside(box, *start) for box in (self.CW_LEFT, self.CW_RIGHT)):
            return False
        dx, dy = abs(end[0] - start[0]), abs(end[1] - start[1])
        if max(dx, dy) < 38:
            return False
        # A horizontal level adjustment must remain a slider gesture.
        for box, target in self.regions:
            if target == self.native["HDMI_PLOT_LEVEL_TARGET"] and inside(box, *start):
                return not inside(box, *end)
        if dx >= 80 and dx > 1.3 * dy and any(inside(b, *end) for b in (self.CW_LEFT, self.CW_RIGHT)):
            self.swap_cw = not self.swap_cw
        return True

    def cw_swap_button(self, out):
        box = self.CW_SWAP_BACK if self.swap_cw else self.CW_SWAP
        x, y = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        out.rounded_rectangle(box, 8, fill=BLUE if self.swap_cw else "#184b7b", outline="#65aaff")
        for sign in (1, -1):
            line = y - 5 * sign
            tip = x + 12 * sign
            out.line((x - 12 * sign, line, tip, line), fill=TEXT, width=3)
            out.line((tip - 6 * sign, line - 5, tip, line, tip - 6 * sign, line + 5), fill=TEXT, width=3)

    def handle_overlay(self, x, y, state):
        if self.qrz_settings:
            if not self.qrz_settings.tap(x,y):
                self.qrz_settings = None
            return True
        if self.qrz_open:
            if RbnScreen.contains(self.QRZ_CLOSE, x, y):
                self.qrz_open = None
            return True
        if (self.main_active and not self.tuner_open and not self.full_panel
                and RbnScreen.contains(self.QRZ_SETUP, x, y)):
            self.qrz_settings = QrzSettings(state.get("cwQrzXml"))
            return True
        if self.cw_layout and not self.tuner_open and not self.full_panel:
            for area, contacts in self.qrz_regions:
                if RbnScreen.contains(area, x, y):
                    self.qrz_open = contacts
                    return True
        if self.can_swap_cw(state):
            if RbnScreen.contains(self.CW_SWAP_BACK if self.swap_cw else self.CW_SWAP, x, y):
                self.swap_cw = not self.swap_cw
                return True
            if self.swap_cw and RbnScreen.contains(self.CW_LEFT, x, y):
                # The CW heading now occupies the old panorama RF hot spot.
                return False
        if self.tuner_open:
            if not self.tuner_busy and RbnScreen.contains(self.TUNE_CLOSE,x,y):
                if self.tuner_baseline_confirm:
                    self.tuner_baseline_confirm = False
                else:
                    self.tuner_open = False
            elif not self.tuner_busy and self.tuner_baseline_confirm and RbnScreen.contains(self.TUNER,x,y):
                self.tuner_baseline_confirm = False
                self.tuner_busy = True
                self.tuner_notice = None
                threading.Thread(target=self.start_tuner,kwargs={"compare":True},daemon=True).start()
            elif not self.tuner_busy and self.tuner_baseline_confirm and RbnScreen.contains(self.TUNE_CONFIRM,x,y):
                self.tuner_baseline_confirm = False
                self.tuner_busy = True
                self.tuner_notice = "Misura SWR in corso…"
                threading.Thread(target=self.start_tuner,kwargs={"baseline":True},daemon=True).start()
            elif (not self.tuner_busy and state.get("antennaOn") is False
                  and not state.get("antennaMeasuring") and RbnScreen.contains(self.TUNER,x,y)):
                self.tuner_baseline_confirm = True
            elif not self.tuner_busy and state.get("antennaOn") is True and RbnScreen.contains(self.TUNER,x,y):
                self.tuner_busy = True
                self.tuner_notice = "Lettura accordatore…"
                threading.Thread(target=self.start_tuner,args=(True,),daemon=True).start()
            elif not self.tuner_busy and RbnScreen.contains(self.TUNE_CONFIRM,x,y):
                self.tuner_busy = True
                self.tuner_notice = "Accordatura in corso…"
                threading.Thread(target=self.start_tuner,daemon=True).start()
            return True
        if self.main_active and self.full_panel and (self.rbn or self.ft8_cluster):
            close = RbnScreen.CLOSE if self.rbn else LiveDxCluster.FULL_CLOSE
            if RbnScreen.contains(close,x,y):
                self.full_panel = False
                if self.rbn:
                    self.rbn.leave_full()
                else:
                    self.ft8_cluster.page = 0
                return True
            if self.rbn:
                self.rbn.tap(x,y,state)
                return True
            if RbnScreen.contains(LiveDxCluster.FULL_OPTIONS,x,y):return False
            self.ft8_cluster.tap_full(x,y,state)
            return True
        if self.main_active and self.cw_layout and (self.rbn or self.ft8_cluster):
            source = (654,255,1004,584) if self.rbn else (654,392,1004,584)
            target = (20,305,640,580)
            panel = target if self.swap_audio else source
            if RbnScreen.contains(panel,x,y):
                if self.swap_audio:
                    x, y = PanelDraw(None,target,source).point(x,y)
                swap = RbnScreen.SWAP if self.rbn else LiveDxCluster.SWAP
                full = RbnScreen.FULL if self.rbn else LiveDxCluster.FULL
                if RbnScreen.contains(full,x,y):
                    self.full_panel = True
                    (self.rbn or self.ft8_cluster).page = 0
                    return True
                if RbnScreen.contains(swap,x,y):
                    self.swap_audio = not self.swap_audio
                    self.rf = None
                    return True
                if self.rbn:
                    if not self.rbn.tap_split(x,y,state):
                        self.rbn = None
                    elif self.rbn.expand:
                        self.rbn.expand = False
                        self.full_panel = True
                    return True
                if not RbnScreen.contains(LiveDxCluster.OPTIONS,x,y):
                    if not self.ft8_cluster.tap(x,y,state): self.ft8_cluster = None
                    return True
                return False
            if self.swap_audio and RbnScreen.contains((654,255,1004,584),x,y):
                return False
        if self.main_active:
            if RbnScreen.contains(LiveDxCluster.OPEN,x,y):
                self.ft8_cluster = None if self.ft8_cluster else LiveDxCluster(self.native["BASE"])
                self.rbn = None
                return True
            if self.ft8_cluster and x >= 654 and y >= 392:
                if RbnScreen.contains(LiveDxCluster.FULL,x,y):
                    self.full_panel = True
                    self.ft8_cluster.page = 0
                    return True
                if RbnScreen.contains(LiveDxCluster.OPTIONS,x,y): return False
                if not self.ft8_cluster.tap(x,y,state): self.ft8_cluster = None
                return True
        if self.main_active and RbnScreen.contains(self.TUNE,x,y):
            self.tuner_notice = None
            self.tuner_open = True
            return True
        if self.main_active and RbnScreen.contains(RfScreen.OPEN,x,y):
            if self.rf is not None:
                self.rf=None
            else:
                if self.rf_history is None:self.rf_history=RfScreen(self.native["BASE"])
                self.rf=self.rf_history
            return True
        if self.main_active and RbnScreen.contains(RbnScreen.OPEN,x,y):
            self.ft8_cluster = None
            self.rbn=None if self.rbn is not None else RbnScreen(self.native["BASE"])
            return True
        if self.main_active and self.rf is not None and 20<=x<=640 and 305<=y<=580:
            self.rf.tap(x,y,state)
            return True
        if self.rbn is not None:
            if not self.main_active:
                return False
            if state.get("mode") in ("CW", "CWR"):
                if RbnScreen.contains(self.TUNE,x,y):
                    self.tuner_notice = None
                    self.tuner_open = True
                    return True
                if RbnScreen.contains(RfScreen.OPEN,x,y):
                    self.rf = RfScreen(self.native["BASE"])
                    return True
                if RbnScreen.contains(RbnScreen.OPEN,x,y):
                    self.rbn = None
                    return True
                if x >= 654 and y >= 255:
                    if not self.rbn.tap_split(x,y,state):
                        self.rbn = None
                    elif self.rbn.expand:
                        self.rbn.expand = False
                        self.full_panel = True
                    return True
                return False
            if not self.rbn.tap(x, y, state):
                self.rbn = None
            return True
        if self.main_active and RbnScreen.contains(RbnScreen.OPEN, x, y):
            self.rbn = RbnScreen(self.native["BASE"])
            return True
        return False

    def js8_peer_at(self, x, y):
        return next((call for area, call in self.js8_peers if RbnScreen.contains(area,x,y)), None)

    def point(self, x, y):
        for area, target in reversed(self.regions):
            left, top, right, bottom = area
            if left <= x < right and top <= y < bottom:
                tx, ty, tr, tb = target
                return tx + (x-left)*(tr-tx)/(right-left), ty + (y-top)*(tb-ty)/(bottom-top)
        return -1, -1

    def control(self, out, area, title, action, *, accent=False, detail=None, tone=None):
        if isinstance(out, PanelDraw):
            area, out = out.rect(area), out.draw
        self.regions.append((area, action))
        fill, edge = {
            "ai-active": ("#166abb", "#64b7ff"),
            "mode": ("#234565", "#65b9ff"),
            "filter": ("#213d55", "#63b0d1"),
            "band": ("#2c3c63", "#8ea6ee"),
            "wifi": ("#163d46", "#5baab0"),
            "off": ("#a3273d", "#ff7b8c"),
            "tuner-good": ("#175739", "#65d798"),
            "tuner-high": ("#862e3d", "#ff8c9a"),
        }.get(tone, ("#184b7b", "#65aaff") if accent else ("#182e40", LINE))
        out.rounded_rectangle(area, 8, fill=fill, outline=edge)
        left, top, right, bottom = area
        x, y = (left+right)/2, (top+bottom)/2
        out.text((x, y-8 if detail else y), bounded(tr(title), LABEL, right-left-12),
                 fill=TEXT, font=LABEL, anchor="mm")
        if detail:
            out.text((x, y+13), detail, fill=MINT, font=SMALL, anchor="mm")

    @staticmethod
    def card(out, area):
        out.rounded_rectangle(area, 13, fill=SURFACE, outline=LINE)

    def header(self, image, out, state, title):
        out.rounded_rectangle((20, 10, 1004, 49), 9, fill="#194577", outline="#397db1")
        out.rectangle((20, 46, 1004, 49), fill=CYAN)
        out.text((32,29), "IC-7300 DYE-Controller V"+VERSION, fill=TEXT, font=LABEL, anchor="lm")
        language=current_language()
        image.paste(flag_image(language,22,15),(252,21))
        out.text((282,29),LANGUAGES.get(language,""),fill=TEXT,font=SMALL,anchor="lm")
        if not title:
            self.control(out,(350,14,474,45),"VFO/MEM/SWR",self.native["RADIO_TOOLS_OPEN"])
            self.control(out,(480,14,569,45),"DX Cluster",self.native["DX_BUTTON"],accent=bool(self.ft8_cluster))
            self.control(out,RbnScreen.OPEN,"RBN",(-1,-1,-1,-1),accent=self.rbn is not None)
            self.control(out,(630,14,708,45),"Mini-log",self.native["MINILOG_GLOBAL"])
            self.control(out,(713,14,767,45),"Wi-Fi",self.native["WIFI_BUTTON"])
            self.control(out,self.QRZ_SETUP,"QRZ",(-1,-1,-1,-1),accent=state.get("cwQrzXml") in ("limited","ready"))
            self.control(out,(823,14,852,45),"↑",self.native["UPDATES_OPEN"],accent=bool(state.get("updateAvailable")))
        else:
            out.text((350,29),bounded(tr(title),LABEL,370),fill="#c6eaff",font=LABEL,anchor="lm")
        stamp=state.get("utc") or ""
        if stamp:
            out.text((929,21),stamp[8:10]+"/"+stamp[5:7]+"/"+stamp[:4],fill=TEXT,font=STAMP,anchor="rm")
            out.text((929,37),stamp[11:19]+" UTC",fill=TEXT,font=STAMP,anchor="rm")
        self.control(out,(936,14,996,45),"OFF",self.native["DISPLAY_OFF"],tone="off")

    def signal_meter(self, out, state, x, y, width):
        value = state.get("strength")
        amount = 0 if value is None else min(1, max(0, (value+54)/114))
        badge = "—" if value is None else f"S9 +{value} dB" if value > 0 else f"S{max(0, round(9+value/6))}"
        level_color = RED if value is not None and value >= 40 else AMBER if value is not None and value > 0 else CYAN
        out.text((x, y), badge, font=MONO, fill=level_color, anchor="lm")
        start, span = x+105, width-105
        for fraction, label in ((0,"S"),(1/19,"1"),(3/19,"3"),(5/19,"5"),(7/19,"7"),
                                (9/19,"9"),(12.33/19,"+20"),(15.67/19,"+40"),(1,"+60 dB")):
            out.text((start+span*fraction,y+11),label,font=SMALL,fill=MUTED,
                     anchor="rm" if fraction == 1 else "mm")
        for tick in range(24):
            left = start + tick*span/24
            lit = CYAN if tick < 7 else MINT if tick < 12 else AMBER if tick < 20 else RED
            color = lit if tick < amount*24 else "#263b4b"
            out.rectangle((left, y-4, left+span/24-3, y+4), fill=color)

    def telemetry(self, out, state, area):
        self.card(out, area)
        x, y, right, _ = area
        out.text((x+18,y+28), tr("Stato radio"), fill=CYAN, font=TITLE, anchor="lm")
        ft8 = bool(state.get("ft8"))
        trv = state.get("rfHz") is not None
        mode = "FT8 · USB-D" if ft8 else (state.get("mode") or "—")
        info = [
            ("Modo", mode),
            ("Filtro", f"FIL{state.get('filter') or '—'}  ·  {state.get('filterHz') or '—'} Hz"),
            ("Potenza impostata", f"{state['rfPower']}%" if state.get("rfPower") is not None else "—"),
            ("CI-V", f"{state.get('baud') or '—'} baud"),
            ("Orologio controller", "NTP sincronizzato" if state.get("ntp") else "NTP in attesa"),
        ]
        if trv:
            info.append(("IF transverter", f"{state['hz']/1e6:.6f} MHz"))
        for index, (key, value) in enumerate(info):
            line = y+65+index*42
            out.text((x+18,line), tr(key), fill=MUTED, font=LABEL, anchor="lm")
            out.text((right-18,line), tr(value), fill=TEXT, font=LABEL, anchor="rm")
            out.line((x+18,line+18,right-18,line+18), fill=LINE)

    def vfo(self, out, state):
        n = self.native
        self.card(out, (20, 68, 640, 292))
        out.rounded_rectangle((29,77,631,285),radius=10,fill="#070e16",outline=LINE)
        mode = "SSTV" if state.get("sstv") else state.get("digitalMode") or state.get("mode") or "—"
        filter_num, width = state.get("filter"), state.get("filterHz")
        marine_mode = (state.get("marineRx") or {}).get("mode")
        label = marine_mode or ("RTTY-R" if mode == "RTTYR" else mode)
        self.control(out, (35, 83, 133, 118), label, n["MODE_BUTTON"], tone="ai-active" if marine_mode else "mode")
        self.control(out, (145, 83, 309, 118), f"FIL{filter_num or '—'} · {width or '—'} Hz", n["FILTER_BUTTON"], tone="filter")
        self.control(out, (321, 83, 429, 118), "Banda", n["BAND_BUTTON"], tone="band")
        swr = state.get("antennaSwr")
        same_dial = swr and swr["hz"] == state.get("hz") and not state.get("rfHz")
        on = state.get("antennaOn") is True
        tone = "tuner-high" if same_dial and swr["high"] else "tuner-good" if same_dial and on else None
        self.control(out, self.TUNE, "TUNER", (-1, -1, -1, -1), accent=on, tone=tone)
        baseline = state.get("antennaBaseline") or {}
        before = baseline.get("value") if baseline.get("hz") == state.get("hz") else None
        before = before or (swr.get("before") if same_dial else None)
        reading = f"SWR · Prima {before or '—'} · Dopo {swr['last'] if same_dial else '—'}" if swr or before else "SWR —"
        out.text((225,257),bounded(reading,SMALL,312),fill=MUTED,font=SMALL,anchor="lm")
        out.text((621, 136), "TX" if state.get("transmitting") else "RX", fill=RED if state.get("transmitting") else MINT,
                 font=TITLE, anchor="rm")
        freq = state.get("rfHz") or state.get("hz")
        out.text((620, 257), "RF · MHz" if state.get("rfHz") else "VFO · MHz", fill=MUTED, font=SMALL, anchor="rm")
        if freq:
            cells = list(n["digit_cells"](freq))
            advance = min(53, 545 / len(cells))
            for index, (left, right, glyph, place) in enumerate(cells):
                x = 35+index*advance
                out.text((x+advance/2, 188), glyph, fill=RED if state.get("transmitting") else "#e3faff",
                         font=DIGITS, anchor="mm")
                if place:
                    logical_left, logical_right = left, right
                    if place >= 1000000:
                        self.regions.append(((x,154,x+advance,222), (left,65,right,106)))
                    for y1, y2, logical, mark in ((132,154,n["VFO_UP"],"▲"), (222,245,n["VFO_DOWN"],"▼")):
                        self.control(out, (x+2,y1,x+advance-2,y2), mark,
                                     (logical_left,logical[0],logical_right,logical[1]), accent=place == 100)
        else:
            out.text((43,188), "—", fill=MINT, font=DIGITS, anchor="lm")
        self.signal_meter(out,state,37,271,582)

    def audio(self, image, out, state, waterfall, signal, visible):
        sstv = bool(state.get("sstv"))
        js8 = state.get("digitalMode") == "JS8"
        aprs = state.get("digitalMode") == "APRS"
        compact_audio = js8 or aprs
        self.card(out, (20, 305, 640, 464 if sstv else 580))
        self.control(out,RfScreen.OPEN,"Spettro audio CW ↔" if state.get("mode") in ("CW","CWR") else "Spettro audio RX ↔",(-1,-1,-1,-1),tone="mode")
        if state.get("digitalMode"):
            self.control(out, (429, 315, 624, 346), "Nascondi waterfall" if visible else "Mostra waterfall",
                         self.native["WATERFALL_TOGGLE"])
        gain = state.get("plotLevel", -20)
        minimum, maximum = self.native["PLOT_LEVEL_MIN"], self.native["PLOT_LEVEL_MAX"]
        track_left, track_right, track_y = 229, 523, 363
        self.regions.append(((track_left, 348, track_right+1, 378), self.native["HDMI_PLOT_LEVEL_TARGET"]))
        knob = track_left + round((track_right-track_left) * (gain-minimum) / (maximum-minimum))
        out.text((36, track_y), tr("Livello grafico"), fill=TEXT, font=LABEL, anchor="lm")
        out.line((track_left, track_y, track_right, track_y), fill=LINE, width=6)
        out.line((track_left, track_y, knob, track_y), fill=CYAN, width=6)
        out.ellipse((knob-7, track_y-7, knob+7, track_y+7), fill=CYAN)
        out.text((614, track_y), f"{gain:+d} dB", fill=TEXT, font=LABEL, anchor="rm")
        left, right, top, bottom = 36, 624, 382, 409 if sstv else 419 if compact_audio else 427 if visible else 555
        out.rectangle((left,top,right,bottom), fill=INSET)
        for index in range(5):
            x = left+(right-left)*index/4
            out.line((x,top,x,bottom), fill=LINE)
            out.text((x,458 if sstv else (481 if visible else 429) if compact_audio else 565), str(index*750)+(" Hz" if index == 4 else ""), fill=MUTED, font=SMALL,
                     anchor="lm" if index == 0 else "rm" if index == 4 else "mm")
        if signal is not None:
            points = [(left+(right-left)*i/(len(signal)-1), bottom-4-(bottom-top-9)*v)
                      for i,v in enumerate(signal)]
            out.line(points, fill=TRACE, width=2)
        if visible:
            intensity = waterfall.getchannel("B")
            colorized = ImageOps.colorize(intensity, "#09102f", "#fff1bd", "#203cf1",
                                           blackpoint=22, whitepoint=174, midpoint=95)
            if state.get("mode") in ("CW", "CWR"):
                red, _, _ = waterfall.split()
                # Ordinary palette pixels never have a red value of 255.
                colorized.paste(AMBER, (0, 0, *colorized.size), red.point(lambda value: 255 if value == 255 else 0))
            image.paste(colorized.resize((right-left,40 if sstv else 50 if compact_audio else 125), Image.Resampling.BILINEAR), (left,bottom+1))
        if aprs:
            y = 491 if visible else 442
            out.text((36,y),"APRS RX · 300 baud",font=TITLE,fill=MINT)
            rows = state.get("aprsRows", [])
            if not rows:
                out.text((36,y+27),bounded(state.get("aprsStatus") or "Attesa pacchetti",SMALL,580),
                         font=SMALL,fill=MUTED)
            for index, row in enumerate(reversed(rows[-(3 if visible else 6):])):
                label = f"{row['utc']}  {row['call']}  {row['message']}"
                out.text((36,y+26+index*16),bounded(label,SMALL,580),font=SMALL,fill=TEXT)
        if js8:
            y = 491 if visible else 442
            out.text((36,y),"JS8Call RX",font=TITLE,fill=MINT)
            self.js8_table(out,state,36,y+25,588,3 if visible else 6)
            l,t,r,b = self.native["JS8_CHAT_BUTTON"]
            offset = 0 if visible else self.native["WATERFALL_SPACE"]
            self.control(out,(530,y-5,619,y+23),"Chat",(l,t-offset,r,b-offset),accent=True)
            l,t,r,b = self.native["JS8_CQ_BUTTON"]
            self.control(out,(416,y-5,520,y+23),"Solo CQ",(l,t-offset,r,b-offset),
                         accent=bool(state.get("js8CqOnly")))
        if sstv:
            self.card(out,(20,474,640,580))
            out.text((36,490),"SSTV RX",font=TITLE,fill=MINT)
            self.eqsl_calls(out,state.get("eqslSstvCalls",[]),36,511,285)
            immediate = state.get("sstvImmediate", False) and not state.get("sstvFinished")
            self.control(out, (337, 480, 461, 508), "Rullino", self.native["SSTV_GALLERY"])
            self.control(out, (337, 512, 461, 540), "Wait Sync", self.native["SSTV_SYNC"], accent=not immediate)
            self.control(out, (337, 544, 461, 572), "Parti subito", self.native["SSTV_START"], accent=immediate)
            status = self.native["sstv_status"](state)
            phase, _, detail = status.partition(" · ")
            out.text((36,532),phase,font=LABEL,fill=MUTED)
            out.text((36,555),bounded(detail,SMALL,287),font=SMALL,fill=MUTED)
        if state.get("mode") in ("CW", "CWR"):
            pitch = state.get("cwPitchHz", 600)
            decoder_pitch = (state.get("cwAfcDecodeHz") if state.get("cwAfc") else None) or pitch
            scale_edge = 553 if visible else bottom+1
            if state.get("cwSkimmer"):
                for index, row in enumerate(state.get("cwSkimmerRows", [])[:4]):
                    marker = left+(right-left)*row['hz']/3000
                    channel = row.get('channel', index+1)
                    color = self.native['CW_SKIMMER_COLORS'][channel-1]
                    out.line((marker, top, marker, scale_edge), fill=color, width=2)
                    out.text((marker+3, top+4), f'CW{channel}', font=SMALL, fill=color)
            else:
                marker = left+(right-left)*decoder_pitch/3000
                out.line((marker, top-7, marker, top-1), fill=AMBER, width=2)
                out.line((marker, scale_edge, marker, scale_edge+6), fill=AMBER, width=2)
            hint = (state.get("cwAfcStatus") if state.get("cwAfc") else state.get("cwCenterNotice")) or f"Tocca il picco → {pitch} Hz"
            if state.get('cwSkimmer'):
                hint = state.get("cwSkimmerHint", "")
            out.text((233,331), bounded(hint,LABEL,190), fill=AMBER, font=LABEL, anchor="lm")
            self.regions.append(((left,top,right,553 if visible else bottom),self.native["CW_SPECTRUM"]))
            if state.get('cwSkimmer'):
                self.control(out,(426,315,546,346),'CW1',self.native['CW_AUTO_BUTTON'],accent=state.get('cwSkimmerPick')==1)
                self.control(out,(554,315,624,346),'Auto',self.native['CW_SIDE_BUTTON'],accent=not state.get('cwSkimmerPick') and not any(state.get('cwSkimmerTones',[])))
            else:
                self.control(out, (426,315,546,346), "AFC ON" if state.get("cwAfc") else "AFC OFF", self.native["CW_AUTO_BUTTON"],accent=bool(state.get("cwAfc")))
                self.control(out, (554,315,624,346), state.get("cwSide","LSB"), self.native["CW_SIDE_BUTTON"])
        elif state.get("ft8"):
            auto=state.get("ft8Automation") or {}
            for name,hz,color in (("RX",auto.get("rxTone") or auto.get("lastRxTone") or state.get("ft8RxTone"),"#4cf19a"),("TX",state.get("ft8TxTone") or (auto.get("settings") or {}).get("tone"),"#ff4d5e")):
                if hz and 0<hz<=3000:
                    marker=left+(right-left)*hz/3000
                    out.line((marker,top,marker,552 if visible else bottom),fill=color,width=2)
                    out.text((marker+3,top+5),name,fill=color,font=SMALL)
        elif state.get("mode") in RTTY_MODES:
            if state.get("rfHz") is None:
                hint = state.get("rttyCenterNotice") or tr("Tocca tra le due tracce RTTY")
                out.text((300,331), bounded(hint,LABEL,320), fill=AMBER, font=LABEL, anchor="lm")
                self.regions.append(((left,top,right,553 if visible else bottom),self.native["RTTY_PLOT"]))
            upper = MARK_HZ + state.get("rttyShift", 170)
            reversed_tones = (state["mode"] == "RTTYR") != (state.get("rttyShift") == 450)
            tones = (upper, MARK_HZ) if reversed_tones else (MARK_HZ, upper)
            afc_offset = state.get("rttyOffsetHz", 0) if state.get("rttyAfc") else 0
            for name, hz, color in zip(("M", "S"), tones, (AMBER, CYAN)):
                if hz+afc_offset > 3000:
                    continue
                marker = left+(right-left)*(hz+afc_offset)/3000
                out.line((marker,top,marker,552), fill=color, width=2)
                out.text((marker+4,top+5),name,fill=color,font=SMALL)

    def compact_cw_audio(self, image, out, state, waterfall, signal, *, tall=False):
        """Audio plot reflowed into the right-hand panel with independent CW controls."""
        self.card(out,self.CW_RIGHT if tall else (654,255,1004,584))
        out.text((667,97 if tall else 276),"Spettro audio CW",font=TITLE,fill=CYAN,anchor="lm")
        pitch=state.get("cwPitchHz",600)
        if tall:
            hint = state.get("cwSkimmerHint") if state.get("cwSkimmer") else (
                state.get("cwAfcStatus") if state.get("cwAfc") else state.get("cwCenterNotice"))
            out.text((667,128),bounded(hint or f"Tono CW · {pitch} Hz",LABEL,322),
                     font=LABEL,fill=AMBER,anchor="lm")
        row = 150 if tall else 300
        if state.get("cwSkimmer"):
            self.control(out,(667,row,770,row+32),"CW1",self.native["CW_AUTO_BUTTON"],accent=state.get("cwSkimmerPick")==1)
            self.control(out,(776,row,879,row+32),"CW2",self.native["CW_PITCH_BUTTON"],accent=state.get("cwSkimmerPick")==2)
            self.control(out,(885,row,991,row+32),"Auto",self.native["CW_SIDE_BUTTON"],accent=not state.get("cwSkimmerPick") and not any(state.get("cwSkimmerTones",[])))
        else:
            self.control(out,(667,row,816,row+32),"AFC ON" if state.get("cwAfc") else "AFC OFF",self.native["CW_AUTO_BUTTON"],accent=bool(state.get("cwAfc")))
            self.control(out,(824,row,991,row+32),state.get("cwSide","LSB"),self.native["CW_SIDE_BUTTON"])
        gain=state.get("plotLevel",-20)
        minimum,maximum=self.native["PLOT_LEVEL_MIN"],self.native["PLOT_LEVEL_MAX"]
        track_left,track_right,track_y=700,935,206 if tall else 351
        knob=track_left+round((track_right-track_left)*(gain-minimum)/(maximum-minimum))
        out.line((track_left,track_y,track_right,track_y),fill=LINE,width=6)
        out.line((track_left,track_y,knob,track_y),fill=CYAN,width=6)
        out.ellipse((knob-6,track_y-6,knob+6,track_y+6),fill=CYAN)
        out.text((991,track_y),f"{gain:+d} dB",font=SMALL,fill=TEXT,anchor="rm")
        self.regions.append(((track_left,track_y-13,track_right+1,track_y+14),self.native["HDMI_PLOT_LEVEL_TARGET"]))
        left,top,right,bottom=(667,232,991,341) if tall else (667,377,991,439)
        fall_bottom=553
        out.rectangle((left,top,right,bottom),fill=INSET)
        for i in range(5):
            x=left+(right-left)*i/4
            out.line((x,top,x,bottom),fill=LINE)
            out.text((x,568),str(i*750)+(" Hz" if i==4 else ""),font=SMALL,fill=MUTED,anchor="lm" if i==0 else "rm" if i==4 else "mm")
        if signal is not None and len(signal)>1:
            out.line([(left+(right-left)*i/(len(signal)-1),bottom-4-(bottom-top-9)*v) for i,v in enumerate(signal)],fill=TRACE,width=2)
        colorized=ImageOps.colorize(waterfall.getchannel("B"),"#09102f","#fff1bd","#203cf1",blackpoint=22,whitepoint=174,midpoint=95)
        red=waterfall.getchannel("R")
        colorized.paste(AMBER,(0,0,*colorized.size),red.point(lambda v:255 if v==255 else 0))
        image.paste(colorized.resize((right-left,fall_bottom-bottom),Image.Resampling.BILINEAR),(left,bottom+1))
        if state.get("cwSkimmer"):
            for i,row in enumerate(state.get("cwSkimmerRows",[])[:4]):
                channel=row.get("channel",i+1)
                marker=left+(right-left)*row["hz"]/3000
                color=self.native["CW_SKIMMER_COLORS"][channel-1]
                out.line((marker,top,marker,fall_bottom),fill=color,width=2)
                out.text((min(right-31,marker+3),top+4),f"CW{channel}",font=SMALL,fill=color)
        else:
            tone=(state.get("cwAfcDecodeHz") if state.get("cwAfc") else None) or pitch
            marker=left+(right-left)*tone/3000
            out.line((marker,top-5,marker,top-1),fill=AMBER,width=2)
            out.line((marker,fall_bottom,marker,fall_bottom+5),fill=AMBER,width=2)
        self.regions.append(((left,top,right,fall_bottom),self.native["CW_SPECTRUM"]))

    def js8_table(self,out,state,left,top,width,count):
        offsets = (0, 62, 155, 190, 235)
        for x,label in zip(offsets,("UTC","Nominativo","dB","Hz","Messaggio")):
            out.text((left+x,top),label,font=SMALL,fill=MUTED)
        rows = ic7300_js8.visible_rows(state)
        if not rows:
            out.text((left,top+19),bounded(state.get("js8Status") or "In attesa di un segnale JS8",
                                           SMALL,width),fill=TEXT,font=SMALL)
            return
        widths = (61,92,34,44,width-235)
        for i,row in enumerate(reversed(rows[-count:])):
            y = top + 19 + i*16
            if row["call"] != "—":
                self.js8_peers.append(((left,y-2,left+width,y+14),row["call"]))
            for x,limit,key in zip(offsets,widths,("utc","call","db","tone","message")):
                value = row[key]
                if key == "message" and state.get("js8Speed") == "MULTI":
                    value = f"{row['speed']} · {value}"
                out.text((left+x,top+19+i*16),bounded(value,SMALL,limit),fill=TEXT,font=SMALL)

    @staticmethod
    def eqsl_badge(out,x,y):
        out.rounded_rectangle((x,y,x+48,y+18),radius=4,fill="#174d3c",outline="#65d798")
        out.text((x+24,y+9),"eQSL",font=SMALL,fill=MINT,anchor="mm")

    def eqsl_calls(self,out,calls,x,y,max_width):
        if not calls:return False
        label=bounded(" · ".join(calls),SMALL,max_width-54)
        out.text((x,y+9),label,font=SMALL,fill=MINT,anchor="lm")
        self.eqsl_badge(out,x+max_width-48,y)
        return True

    def profile_photo(self, profile):
        path = profile.get("photo", "")
        if not re.fullmatch(r"/cw-qrz-photo/[a-f0-9]{24}", path):
            return None
        if path not in self.qrz_photos and not self.qrz_fetching:
            def load():
                photo = None
                try:
                    with urllib.request.urlopen(self.native["BASE"] + path, timeout=3) as response:
                        with Image.open(io.BytesIO(response.read(512*1024)), formats=("JPEG",)) as original:
                            if original.width <= 800 and original.height <= 600:
                                original.thumbnail((468, 338), Image.Resampling.LANCZOS)
                                photo = original.convert("RGB")
                except (OSError, ValueError, SyntaxError):
                    pass
                finally:
                    if len(self.qrz_photos) >= 12:
                        self.qrz_photos.pop(next(iter(self.qrz_photos)))
                    self.qrz_photos[path] = photo
                    self.qrz_fetching = False
            self.qrz_fetching = True
            threading.Thread(target=load, daemon=True).start()
        return self.qrz_photos.get(path)

    def cw_cards(self, image, out, info, top, bottom, x=676, right=982, *, person_only=None):
        """One tap opens the relevant CQ or both stations of this stream's QSO."""
        if not info or not info.get("stations"):
            return top
        people = [person_only] if person_only else info["stations"][:2]
        nlines = len(people)
        if nlines == 2 and right-x >= 570:
            mid = (right+x)//2
            return max(self.cw_cards(image,out,info,top,bottom,x,mid-4,person_only=people[0]),
                       self.cw_cards(image,out,info,top,bottom,mid+4,right,person_only=people[1]))
        # Leave space for at least one full decoded line below each station block.
        if bottom - top < 26 * nlines + 22:
            # Compact RBN/DX layouts keep the transcript and a QRZ hit target.
            label = " ".join(p["call"] for p in people)
            out.text((right-51,top-12),bounded(label,SMALL,min(94,right-x-198)),fill=MINT,font=SMALL,anchor="rm")
            area = (right-47,top-22,right+1,top-3)
            out.rounded_rectangle(area,4,fill="#184b7b",outline="#599bc5")
            out.text((right-23,top-12),"QRZ",fill=TEXT,font=SMALL,anchor="mm")
            self.qrz_regions.append(((right-151,top-23,right+5,min(bottom,top+9)),info))
            return top
        y = top
        language = current_language()
        heights = []
        for person in people:
            profile = person.get("profile") or {}
            lines = len(cw_profile_fields(profile))
            heights.append(76 if profile.get("photo") else 60 if lines == 2 else 44 if lines else 26)
        if sum(heights) + 22 > bottom - top:
            heights = [min(60,h) for h in heights]
        if sum(heights) + 22 > bottom - top:
            heights = [26] * nlines
        for person, height in zip(people, heights):
            profile = person.get("profile") or {}
            expanded = height > 26
            out.rounded_rectangle((x,y,right,y+height-3),5,fill="#142e43")
            country = cw_country(person, language)
            flag = person.get("flag")
            photo = self.profile_photo(profile) if expanded else None
            left = x + 6
            if photo:
                caption = cw_photo_caption(profile,compact=True)
                area = height - (19 if caption else 3)
                small = fitted_photo(photo, 90, area-6)
                image.paste(small, (left+(90-small.width)//2, y+(area-small.height)//2))
                if caption:
                    out.text((left+45,y+area+6),caption,fill=MUTED,font=SMALL,anchor="mm")
                left += 98
            available = right - left - (103 if person["eqsl"] else 53)
            # Keep the entire call visible even alongside a portrait and both badges.
            # A full photo row has room for a dedicated flag and region line.
            separate = height == 76
            start = left
            if flag:
                image.paste(self.native["globe_flag"](flag, (18,12)), (left,y+(22 if separate else 6)))
                if not separate:
                    start += 22
                    available -= 22
            suffix = "" if separate else " · " + country
            label = f"{info['kind']}  {person['call']}{suffix}"
            if SMALL.getlength(label) > available:
                label = person["call"] + suffix
            if SMALL.getlength(label) > available:
                label = person["call"]
            out.text((start,y+12),bounded(label,SMALL,available),
                     fill=MINT,font=SMALL,anchor="lm")
            if separate:
                region_x = left + (22 if flag else 0)
                out.text((region_x,y+28),bounded(country,SMALL,right-6-region_x),
                         fill=MUTED,font=SMALL,anchor="lm")
            if person['eqsl']:
                self.eqsl_badge(out,right-100,y+3)
            out.text((right-25,y+12),"QRZ",fill=CYAN,font=SMALL,anchor="mm")
            if expanded:
                draw_cw_fields(out,cw_profile_fields(profile),left,y+(44 if separate else 30),right-6-left,SMALL,16)
            y += height
        self.qrz_regions.append(((x-4,top-3,right+5,y),info))
        return y + 1

    def cw_stream(self, image, out, box, contacts, message, channel=None, caption=None):
        x, y, right, bottom = box
        out.rounded_rectangle(box, 6, fill=INSET)
        if caption:
            color = self.native['CW_SKIMMER_COLORS'][channel-1] if channel else MINT
            out.text((x+8,y+4),caption,fill=color,font=SMALL)
        top = self.cw_cards(image,out,contacts,y+(23 if caption else 5),bottom,x+6,right-6)
        lines = max(0, (bottom-top-1)//19)
        if lines:
            chars = int((right-x-16) / MONO.getlength("M"))
            for i, line in enumerate(wrap(message,chars)[-lines:]):
                out.text((x+8,top+i*19),line,fill=TEXT,font=MONO)
        elif not contacts:
            out.text((right-8,y+4),bounded(message[-16:],SMALL,138),fill=TEXT,font=SMALL,anchor="ra")

    def cw_ai_button(self, out, state, box):
        on = bool(state.get("cwAi"))
        label = "AI CW …" if state.get("cwAiStatus") == "preparing" else ("AI CW ON" if on else "AI CW OFF")
        self.control(out,box,label,
                     self.native["CW_AI_BUTTON"],accent=on,
                     tone="off" if state.get("cwAiStatus") == "error" else ("ai-active" if on else None))

    def cw_body(self, image, out, state, box, *, wide=False):
        x, y, right, bottom = box
        if not state.get("cwSkimmer"):
            speed = state.get("cwWpm")
            message = (state.get("cwText") or "").strip() or tr("In attesa di un segnale CW")
            caption = f"{speed} WPM" if speed else ""
            if wide and state.get("cwAiActive"):
                caption = ("DeepCW Narrow · " + caption) if speed else "DeepCW Narrow"
            self.cw_stream(image,out,box,state.get("cwContacts"),message,caption=caption)
            return
        rows = (state.get("cwSkimmerRows", []) + state.get("cwSkimmerHeld", []))[:4]
        if not rows:
            out.text((x+10,y+13),"CW Skimmer · RX…",fill=MUTED,font=LABEL)
            return
        cols = 2 if wide and len(rows) > 1 else 1
        width = (right - x + 6) // cols
        height = (bottom - y + 6) // ((len(rows)+cols-1)//cols)
        for i, row in enumerate(rows):
            channel = row.get("channel", i+1)
            left, top = x+(i%cols)*width, y+(i//cols)*height
            info = tr("Storico locale") if row.get("held") else f"{row['hz']} Hz · {row['wpm'] or '—'} WPM"
            caption = f"CW{channel}  {info}" + (" · AI" if row.get("cwAiActive") else "")
            message = (row.get("transcript") or row.get("text") or "").strip() or "…"
            self.cw_stream(image,out,(left,top,left+width-6,top+height-6),
                           row.get("contacts"),message,channel,caption)

    def wide_cw_rx(self, image, out, state):
        self.card(out,self.CW_LEFT)
        out.text((34,332),"CW RX",fill=MINT,font=TITLE,anchor="lm")
        self.cw_swap_button(out)
        skim = bool(state.get("cwSkimmer"))
        self.cw_ai_button(out,state,(182,313,295,351))
        self.control(out,(305,313,380,351),"CLR",self.native["CW_CLEAR_BUTTON"],tone="band")
        self.control(out,(392,313,493,351),"Skimmer",self.native["CW_SKIMMER_BUTTON"],accent=skim)
        if skim:
            limit = 2 if any(state.get("cwSkimmerTones", [])) else 4
            out.text((560,332),f"{len(state.get('cwSkimmerRows', []))}/{limit} · RX",font=LABEL,fill=CYAN,anchor="mm")
        else:
            self.control(out,(501,313,627,351),f"Tono {state.get('cwPitchHz',600)} Hz",self.native["CW_PITCH_BUTTON"])
        self.cw_body(image,out,state,(28,357,632,573),wide=True)

    def draw_qrz(self, image, out):
        info = self.qrz_open
        self.card(out,(52,68,972,563))
        out.text((84,106),f"QRZ   /   {info['kind']}",font=TITLE,fill=MINT,anchor="lm")
        out.rounded_rectangle(self.QRZ_CLOSE,8,fill="#184b7b",outline="#599bc5")
        out.text((926,107),"X",font=TITLE,fill=TEXT,anchor="mm")
        people = info["stations"][:2]
        language = current_language()
        for x,person in zip([512] if len(people)==1 else [290,734],people):
            profile = person.get("profile") or {}
            photo = self.profile_photo(profile)
            wide = photo is not None and len(people) == 1
            pair = photo is not None and not wide
            panel_width = 436 if wide else 210
            out.rounded_rectangle((x-panel_width,148,x+panel_width,533),12,fill=INSET,outline=LINE)
            if photo:
                w,h,px,py = (468,338,326,337) if wide else (192,180,x-99,355)
                photo = fitted_photo(photo,w,h)
                image.paste(photo,(px-photo.width//2,py-photo.height//2))
                caption = cw_photo_caption(profile)
                if caption:
                    out.text((px,py+h//2+12),caption,fill=MUTED,font=SMALL,anchor="mm")
            center, width = (750, 354) if wide else (x, 394)
            out.text((center,163),person["call"],font=TITLE,fill=TEXT,anchor="mm")
            label = cw_country(person, language)
            if person['eqsl']:
                label += "  ·  eQSL AG"
            flag = person.get("flag")
            pad = 26 if flag else 0
            label = bounded(label,LABEL,width-pad)
            if flag:
                xflag = center - round((LABEL.getlength(label)+pad)/2)
                image.paste(self.native["globe_flag"](flag, (21,14)), (xflag,177))
            out.text((center+pad//2,184),label,font=LABEL,fill=MINT,anchor="mm")
            fields = cw_profile_fields(profile)
            if fields:
                longest = max(LABEL.getlength(v) for _,v in fields)
                field_width = min(width, round(LABEL.getlength("Name:")+longest)+8)
                draw_cw_fields(out,fields,center-field_width//2,205,field_width,LABEL,19)
            url = "https://www.qrz.com/db/" + person["qrz"]
            qr = qrz_image(url)
            if qr is not None:
                if pair:
                    qr = ImageOps.contain(qr, (185,185), Image.Resampling.NEAREST)
                qx = x+101 if pair else center
                image.paste(qr,(qx-qr.width//2,357-qr.height//2))
            out.text((center,498 if qr or pair else 350),url,font=MONO,fill=CYAN,anchor="mm")

    def decoder(self, image, out, state, elapsed, cq_only, visible):
        n = self.native
        digital = state.get("digitalMode")
        split_dx = self.ft8_cluster is not None and self.main_active
        panel_bottom = 386 if split_dx else 580
        if state.get("sstv"):
            self.card(out,(654,68,1004,panel_bottom))
            out.text((672,97),"SSTV RX",fill=MINT,font=TITLE,anchor="lm")
            status = n["sstv_status"](state)
            out.text((672,122),bounded(status,SMALL,314),fill=MUTED,font=SMALL,anchor="lm")
            top,bottom = 138,panel_bottom-12
            out.rounded_rectangle((670,top,988,bottom),8,fill=INSET)
            photo=state.get("sstvImage")
            if photo is None:
                hz=state.get("hz")
                if hz!=self.sstv_saved_hz or time.monotonic()>=self.sstv_saved_at:
                    self.sstv_saved_hz=hz
                    self.sstv_saved_at=time.monotonic()+10
                    self.sstv_saved=None
                    try:
                        path=max((Path(__file__).parent/"sstv-images").glob(f"*-{hz}-*.png"),default=None)
                        if path:
                            with Image.open(path) as previous:
                                self.sstv_saved=previous.convert("RGB")
                    except (OSError,ValueError):
                        pass
                photo=self.sstv_saved
                if photo is not None:
                    out.text((829,bottom-10),"Ultima immagine ricevuta",fill=AMBER,font=SMALL,anchor="mm")
                    bottom-=23
            if photo is not None:
                picture=photo.copy()
                picture.thumbnail((310,bottom-top-8),Image.Resampling.LANCZOS)
                image.paste(picture,(int(829-picture.width/2),int((top+bottom-picture.height)/2)))
            else:
                out.text((829,(top+bottom)//2),"In attesa di immagine SSTV",font=LABEL,fill=MUTED,anchor="mm")
            return
        if digital == "RPR":
            self.card(out,(654,68,1004,panel_bottom))
            out.text((672,97),"RPR RX",fill=MINT,font=TITLE,anchor="lm")
            out.text((672,125),"Ascolto USB",fill=MUTED,font=LABEL)
            out.text((672,150),"Modem RPR necessario per decodificare",fill=TEXT,font=SMALL)
            return
        if digital == "APRS":
            self.card(out,(654,68,1004,580))
            out.text((672,97),"Pacchetti APRS",fill=MINT,font=TITLE,anchor="lm")
            out.text((672,121),bounded(state.get("aprsStatus") or "Attesa pacchetti",SMALL,312),
                     font=SMALL,fill=MUTED)
            for index, row in enumerate(reversed(state.get("aprsRows", [])[-5 if split_dx else -9:])):
                y = 146+index*46
                out.text((672,y),bounded(f"{row['utc']}  {row['call']}  {row['route']}",SMALL,312),
                         font=SMALL,fill=MINT)
                if str(row.get("call","")).split("-")[0].upper() in state.get("eqslAprsCalls",[]):self.eqsl_badge(out,938,y)
                detail = row["position"] if row["position"] != "—" else row["message"]
                out.text((672,y+16),bounded(detail,SMALL,312),font=SMALL,fill=TEXT)
            return
        if digital == "JS8":
            self.card(out,(654,68,1004,580))
            out.text((672,97),"Messaggi JS8Call",fill=MINT,font=TITLE,anchor="lm")
            speed = state.get("js8Speed", "Normal")
            offset = 0 if visible else n["WATERFALL_SPACE"]
            l,t,r,b = n["JS8_SPEED_BUTTON"]
            self.control(out,(886,82,992,114),speed,(l,t-offset,r,b-offset),accent=True)
            out.text((672,121),bounded(state.get("js8Status") or "Attesa segnale",SMALL,310),font=SMALL,fill=MUTED)
            for i,row in enumerate(reversed(ic7300_js8.visible_rows(state)[-5 if split_dx else -10:])):
                top = 143+i*41
                if row["call"] != "—":
                    self.js8_peers.append(((665,top-3,994,top+36),row["call"]))
                caption = f"{row['utc']}  {row['call']}  {row['db']:+d} dB  {row['tone']} Hz"
                certified=str(row.get("call","")).upper() in state.get("eqslJs8Calls",[])
                out.text((672,top),bounded(caption,SMALL,260 if certified else 314),font=SMALL,fill=MINT)
                if certified:self.eqsl_badge(out,938,top)
                message = row["message"]
                if speed == "MULTI":
                    message = f"{row['speed']} · {message}"
                out.text((672,top+16),bounded(message,SMALL,314),font=SMALL,fill=TEXT)
            return
        if state.get("mode") in RTTY_MODES:
            self.card(out,(654,68,1004,580))
            out.text((672,97),"RTTY RX",fill=MINT,font=TITLE,anchor="lm")
            baud = state.get("rttyBaud")
            status = f"{baud:g} baud · {state['rttyShift']} Hz" if baud else tr("Auto baud · ricerca")
            out.text((672,127),status,fill=CYAN,font=LABEL,anchor="lm")
            if state.get("rttyPresetHz"):
                self.control(out,(832,82,988,113),display_mhz(state["rttyPresetHz"])+" MHz",n["RTTY_PRESET_BUTTON"],tone="band")
            afc = state.get("rttyAfc", False)
            caption = f"AFC {state.get('rttyOffsetHz', 0):+d} Hz" if afc else "AFC"
            self.control(out,(826,117,905,145),state.get("rttyProfile","AUTO"),n["RTTY_PROFILE_BUTTON"])
            self.control(out,(910,117,988,145),caption,n["RTTY_AFC_BUTTON"],accent=afc)
            out.rounded_rectangle((670,152,988,376 if split_dx else 562),8,fill=INSET)
            message = state.get("rttyText", "").strip() or tr("In attesa di un segnale RTTY")
            certified=self.eqsl_calls(out,state.get("eqslTextCalls",[]),680,158,296)
            for i,line in enumerate(wrap(message,33)[-((10 if certified else 11) if split_dx else (18 if certified else 19)):]):
                out.text((680,(183 if certified else 164)+i*19),line,fill=TEXT,font=MONO)
            return
        if state.get("mode") in ("CW", "CWR"):
            split = (self.rbn is not None or (self.ft8_cluster is not None and self.swap_audio)) and self.main_active
            self.card(out,(654,68,1004,245 if split else panel_bottom))
            swap = self.can_swap_cw(state)
            if split:
                self.cw_ai_button(out,state,(660,79,747,115))
            else:
                out.text((666 if swap else 672,97),"CW RX",fill=MINT,font=TITLE,anchor="lm")
                self.cw_ai_button(out,state,(665,120,771,152))
                status = state.get("cwAiStatus","off")
                detail = {"running":"DeepCW Narrow · RX","listening":"DeepCW Narrow …",
                          "starting":"DeepCW Narrow …","paused":"DeepCW Narrow · ‖",
                          "preparing":"ONNX … · CW standard",
                          "error":"AI CW ERR · CW standard"}.get(status,"CW standard")
                out.text((783,136),detail,fill=CYAN if state.get("cwAi") else MUTED,
                         font=LABEL,anchor="lm")
            if swap:
                self.cw_swap_button(out)
            skim = bool(state.get("cwSkimmer"))
            self.control(out,(795,79,871,115) if swap else (751,79,837,115),
                         "Skimmer",n["CW_SKIMMER_BUTTON"],accent=skim)
            pitch = state.get("cwPitchHz", 600)
            tone = f"{pitch} Hz" if swap or split else f"Tono {pitch} Hz"
            self.control(out,(876,79,941,115) if swap else (842,79,939,115),
                         "CW2" if skim else tone,n["CW_PITCH_BUTTON"],
                         accent=bool(skim and state.get("cwSkimmerPick")==2))
            self.control(out,(946,79,995,115),"CLR",n["CW_CLEAR_BUTTON"],tone="band")
            bottom = 236 if split else 376 if split_dx else 562
            self.cw_body(image,out,state,(670,123 if split else 158,988,bottom))
            return
        if not digital:
            self.telemetry(out, state, (654,68,1004,377))
            return
        split = split_dx
        self.card(out,(654,68,1004,386 if split else 580))
        out.text((672,92), f"{digital} RX", fill=MINT, font=TITLE, anchor="lm")
        rows = n["ft8_rows"](state,cq_only)
        slot = state.get("slot") or "—"
        display_rows = [(slot,row) for row in rows]
        if digital == "FT8":
            key = state.get("rfHz") or state.get("hz")
            if key != self.ft8_history_key:
                self.ft8_history = []
                self.ft8_history_key = key
            if slot != "—":
                self.ft8_history = [(slot,list(state.get("messages",[])))] + [(stamp,old) for stamp,old in self.ft8_history if stamp != slot][:7]
            for stamp,old in self.ft8_history:
                if stamp != slot:
                    display_rows.extend((stamp,row) for row in n["ft8_rows"](dict(state,messages=old),cq_only))
        wspr = digital == "WSPR"
        detail = f"{min(120,int(elapsed))}/120 s" if wspr else f"{len(rows)} {tr('messaggi')}"
        out.text((672,122), f"{slot} UTC   ·   {detail}", fill=MUTED, font=LABEL, anchor="lm")
        out.rounded_rectangle((672,139,986,147), 4, fill=INSET)
        if elapsed > 0:
            period = SLOT_SECONDS[digital]
            out.rounded_rectangle((672,139,672+314*min(elapsed,period)/period,147), 4, fill=BLUE)
        if digital == "FT8":
            out.text((672,153), bounded(n["ft8_clock_text"](state), SMALL, 314),
                     fill=MINT if state.get("ntp") else MUTED, font=SMALL)
        preview = n["ft8_preview_messages"](state, cq_only)
        if split: preview = []
        if preview:
            out.text((672,174),bounded("FT8 rapido · "+preview[0],SMALL,314),fill=MINT,font=SMALL)
            if len(preview) > 1:
                out.text((672,191),bounded(preview[1],SMALL,314),fill=MINT,font=SMALL)
        for index, (row_slot,row) in enumerate(display_rows[:(4 if digital=="FT8" else 4) if split else 7 if preview else 8]):
            historical = digital == "FT8" and row_slot != slot
            db, dt, audio_hz, message, country, _, flag, distance = row
            y = (216 if preview else 174 if digital == "FT8" else 160)+index*44
            out.line((672,y,986,y), fill=LINE)
            color = MUTED if historical else MINT if n["is_cq"](row) else TEXT
            call = n["ft8_worked_call"](message, state.get("ft8WorkedToday")) if state.get("ft8") else ""
            ag=bool(message.split()[0].upper() in (state.get("ft8AG") or [])) if wspr else bool(digital in ("FT8","FT4","MSK144") and n["ft8_worked_call"](message,state.get("ft8AG")))
            if wspr and ag:message=message.replace(" dBm · "," dBm / ")
            n["draw_worked_message"](out, (672,y+5), bounded(message,MONO,260 if ag else 312), call, MONO, color)
            if ag:
                out.rounded_rectangle((938,y+3,986,y+21),radius=4,fill="#174d3c",outline="#65d798")
                out.text((962,y+12),"eQSL",font=SMALL,fill=MINT,anchor="mm")
            place = bounded(country or "—", SMALL, 86)
            km = f"{distance} km" if distance is not None else "—"
            unit = "MHz" if wspr else "Hz"
            detail = f"{db} dB · {audio_hz} {unit}" + (f" · {dt} s" if dt != "—" else "")
            if digital == "FT8":
                detail = f"{row_slot} · {db} dB · {audio_hz} Hz"
            out.text((672,y+25), bounded(detail,SMALL,145), fill=MUTED, font=SMALL)
            if flag:
                image.paste(n["globe_flag"](flag,(18,12)),(820,y+25))
            out.text((987,y+25), bounded(f"{place} · {km}",SMALL,145), fill=MUTED,font=SMALL,anchor="ra")
        offset = 0 if visible else n["WATERFALL_SPACE"]
        def relocated(rect):
            left, top, right, bottom = rect
            return left, top-offset, right, bottom-offset
        if digital == "FT8":
            self.control(out,(823,79,905,106),"Auto FT8",relocated(n["FT8_AUTO_OPEN"]))
            self.control(out, (910,79,987,106), "Mini-log", relocated(n["MINILOG_OPEN"]))
        self.regions.append(((669,174,990,348 if split else 514), relocated((18,265,448,309))))
        if state.get("ft8"):
            top,bottom = (351,379) if split else (532,566)
            self.control(out,(671,top,748,bottom),"Solo CQ",relocated(n["FT8_PREVIEW_CQ"]),accent=cq_only)
            self.control(out,(752,top,829,bottom),"Lista ›",relocated((290,264,340,307)))
            self.control(out,(833,top,908,bottom),"Globo",relocated(n["FT8_PREVIEW_GLOBE"]))
            self.control(out,(912,top,987,bottom),"Locator",relocated(n["LOCATOR_PREVIEW"]))
            return
        if wspr:
            self.control(out,(671,351 if split else 532,762,379 if split else 566),state.get("wsprProfile","Fast"),relocated(n["WSPR_PROFILE_BUTTON"]))
        else:
            self.control(out,(671,351 if split else 532,762,379 if split else 566),"Solo CQ",relocated(n["FT8_PREVIEW_CQ"]),accent=cq_only)
        self.control(out,(773,351 if split else 532,873,379 if split else 566),"Lista ›",relocated((290,264,340,307)))
        self.control(out,(884,351 if split else 532,987,379 if split else 566),"Locator",relocated(n["LOCATOR_PREVIEW"]))

    def expanded(self, image, out, state, cq_only, slot_state, page, notice):
        n = self.native
        self.card(out,(20,68,1004,580))
        data = slot_state or state
        wspr = data.get("digitalMode") == "WSPR"
        rows = n["ft8_rows"](data,cq_only)
        page = page or 0
        count = n["FT8_PAGE_ROWS"]
        first = page*count
        out.text((38,91), notice or f"{data.get('slot') or '—'} UTC · {len(rows)} {tr('messaggi')}",
                 fill=TEXT,font=LABEL,anchor="lm")
        for x,r,label,key in ((632,751,"Nominativo","CALLSIGN_BUTTON"),(763,864,"Locator","LOCATOR_BUTTON"),
                              (876,987,"Chiudi","MENU_CLOSE")):
            if wspr and key == "CALLSIGN_BUTTON":
                continue
            self.control(out,(x,76,r,108),label,n[key])
        cols = (41,170,235,323,405,727,926)
        for x,label in zip(cols,("UTC","dB","DT","MHz" if wspr else "Hz","Beacon · Locator · Potenza" if wspr else "Messaggio","Paese","km")):
            out.text((x,131),tr(label),fill=MUTED,font=LABEL)
        for i,row in enumerate(rows[first:first+count]):
            y=169+i*69
            db, dt, audio_hz, message, country, _, flag, distance=row
            out.rounded_rectangle((33,y-8,991,y+43),8,fill=INSET if i%2==0 else SURFACE,outline=LINE)
            color=MINT if n["is_cq"](row) else TEXT
            for x,value in zip(cols,(data.get("slot") or "—",db,dt,audio_hz,message.strip(),country or "—",distance if distance is not None else "—")):
                if x == 727 and flag:
                    with Image.open(io.BytesIO(base64.b64decode(flag))) as icon:
                        image.paste(icon.convert("RGB").resize((20,12)),(x,y+11))
                    x += 25
                limit = 293 if x == 405 else 156 if x >= 727 and x < 926 else 99
                call = n["ft8_worked_call"](message, data.get("ft8WorkedToday")) if x == 405 and data.get("ft8") else ""
                if call:
                    out.text((405,y+37), "Già collegato oggi", fill=n["FT8_WORKED_RED"], font=SMALL, anchor="lm")
                n["draw_worked_message"](out,(x,y+17),bounded(value,MONO,limit),call,MONO,color,anchor="lm")
        self.regions.append(((33,161,990,506),(12,n["FT8_LIST_FIRST_ROW"],468,n["FT8_LIST_FIRST_ROW"]+5*44)))
        if not wspr:
            self.control(out,(293,525,421,565),"Solo CQ",n["FT8_CQ_ONLY"],accent=cq_only)
        if data.get("ft8"):
            self.control(out,(590,525,744,565),"Globo FT8",n["FT8_GLOBE"])
        total=max(1,(len(rows)+count-1)//count)
        out.text((509,546),f"{page+1} / {total}",fill=TEXT,font=MONO,anchor="mm")
        if page>0:
            self.control(out,(38,525,198,565),"▲ Indietro",n["FT8_PREVIOUS"])
        if page+1<total:
            self.control(out,(826,525,985,565),"▼ Avanti",n["FT8_NEXT"])

    def reply_page(self, out, state, data):
        n = self.native
        reply = data["reply"]
        selected = data["reply_message"]
        confirm = data["reply_confirm"]
        self.control(out,(490,82,620,120),"Indietro",n["MENU_CLOSE"])
        self.control(out,(344,82,478,120),"Avanza auto",n["FT8_TX_AUTO"],accent=data["reply_auto"])
        out.text((39,102),f"{tr('Rispondi a')} {reply['call']}",fill=TEXT,font=TITLE,anchor="lm")
        out.text((39,143),f"CQ {reply['slot']} UTC  ·  {reply['tone']} Hz  ·  {reply['db']:+03d} dB",
                 fill=MUTED,font=LABEL)
        parity = "15 / 45" if reply["parity"] == "odd" else "00 / 30"
        out.text((39,167),f"Slot TX UTC {parity}",fill=MUTED,font=LABEL)
        self.control(out,(435,132,620,170),"Tono / Slot / Log",n["FT8_TX_SETUP"])
        for index,message in enumerate(reply["messages"]):
            y=197+index*45
            start=n["FT8_TX_MESSAGE_TOP"]+index*n["FT8_TX_MESSAGE_STEP"]
            self.control(out,(39,y,620,y+37),message,(16,start,465,start+n["FT8_TX_MESSAGE_STEP"]),
                         accent=index==selected)
        text = ("Conferma di prova · TX RF disattivato" if confirm == "check-send" else
                "Confermi la trasmissione di un solo slot?" if confirm else
                data["reply_status"] or state.get("ft8Tx") or
                ("TX RF disattivato" if not state.get("ft8TxEnabled") else ""))
        out.text((39,478),bounded(text,LABEL,580),fill=MINT,font=LABEL)
        self.control(out,(39,517,202,556),"Salva WAV",n["FT8_TX_SIMULATE"])
        if not state.get("ft8TxBusy"):
            label=("Conferma prova" if confirm == "check-send" else "Conferma TX" if confirm else
                   "Trasmetti" if state.get("ft8TxEnabled") else "Prova Trasmetti")
            self.control(out,(218,517,414,556),label,n["FT8_TX_SEND"],accent=bool(confirm))
        if confirm or state.get("ft8TxBusy"):
            self.control(out,(430,517,620,556),"Annulla TX",n["FT8_TX_STOP"])

    def keyboard(self, out, caption, keys, actions, status):
        out.rounded_rectangle((38,91,622,145),8,fill=INSET,outline=LINE)
        out.text((53,118),bounded(caption,MONO,550),fill=TEXT,font=MONO,anchor="lm")
        def place_key(rect):
            a,b,c,d=rect
            return (38+a*1.22,150+(b-76)*1.46,38+c*1.22,150+(d-76)*1.46)
        for target,label in keys:
            self.control(out,place_key(target),label,target)
        for label,target in actions.items():
            self.control(out,place_key(target),label,target,accent=label in ("Salva","Connetti","OK"))
        if status:
            out.text((38,530),bounded(status,LABEL,583),fill=MINT,font=LABEL)

    def wifi_page(self, out, wifi):
        n = self.native
        if wifi.selected is not None:
            caption = (f"SSID  {wifi.selected['ssid']}" if wifi.edit_name else
                       f"{wifi.selected['ssid']}   Password  " + "•"*min(24,len(wifi.password)))
            self.keyboard(out,caption,wifi.grid(),wifi.wifi_controls(),wifi.status)
            self.control(out,(669,419,799,461),"Chiudi",n["MENU_CLOSE"])
            if wifi.hotspot:
                self.control(out,(816,419,988,461),"Password" if wifi.edit_name else "Nome",wifi.hotspot_button)
            return
        self.control(out,(498,83,619,120),"Chiudi",n["MENU_CLOSE"])
        self.control(out,(364,83,483,120),"Hotspot",wifi.hotspot_button)
        ssid, ip, url = wifi.client
        out.text((38,109),bounded(ssid or "Wi-Fi scollegato",LABEL,306),fill=MINT,font=LABEL,anchor="lm")
        if ip or url:
            out.text((38,133),bounded(url or ip,MONO,570),fill=MUTED,font=MONO)
        for index,(target,row) in enumerate(wifi.network_rows()):
            y=170+index*63
            self.control(out,(38,y,620,y+49),row["ssid"]+(" · attiva" if row["active"] else ""),target,accent=row["active"])
        if wifi.status:
            out.text((38,485),bounded(wifi.status,LABEL,581),fill=MUTED,font=LABEL)
        if wifi.page:
            self.control(out,(38,525,198,566),"Indietro",wifi.previous)
        self.control(out,(221,525,433,566),"Aggiorna reti",wifi.scan)
        if (wifi.page+1)*wifi.networks_per_page<len(wifi.rows):
            self.control(out,(455,525,620,566),"Avanti",wifi.next)

    def render(self, page, compact, state, waterfall, signal, elapsed, visible, cq_only,
               snapshot, ft8_page, notice, status, **context):
        self.regions = []
        self.js8_peers = []
        image=Image.new("RGB",SIZE,BACKGROUND)
        out=ImageDraw.Draw(image)
        labels={"radio-tools":"VFO / Memorie / SWR","ft8":"Decodifiche FT8","reply":"Risposta FT8","wifi":"Wi-Fi",
                "callsign":"Nominativo","locator":"Locator","calibration":"Calibrazione touch"}
        digital = self.native["band_mode"](state)
        if digital and digital != "FT8":
            self.ft8_history = []
            self.ft8_history_key = None
        if digital:
            labels["Banda"] = f"Selezione banda {'RTTY' if digital in RTTY_MODES else digital}"
        if digital in ("WSPR", "MSK144"):
            labels["ft8"] = f"{digital} RX"
        if self.qrz_settings:
            if page != "main" or time.monotonic() - self.qrz_settings.last > 180:
                self.qrz_settings.clear()
                self.qrz_settings = None
            else:
                self.header(image,out,state,"QRZ")
                self.qrz_settings.draw(out)
                return image
        self.header(image,out,state,"" if page in ("main","sstv-gallery") else labels.get(page,page))
        self.main_active = page == "main"
        self.cw_layout = self.main_active and state.get("mode") in ("CW","CWR")
        self.qrz_regions = []
        qrz_status = state.get("cwQrzXml")
        if qrz_status in ("off", "config") and qrz_status != self.qrz_status:
            self.qrz_photos.clear()
            self.qrz_open = None
        self.qrz_status = qrz_status
        revision = state.get("cwClearRevision", 0)
        if revision != getattr(self, "cw_clear_revision", 0):
            self.cw_clear_revision = revision
            self.qrz_open = None
        if not self.cw_layout or self.tuner_open or state.get("transmitting"):
            self.qrz_open = None
        if self.qrz_open:
            # A tap may precede the XML/photo response. Update only the same stations,
            # keeping this QSO open even if the decoder has since moved to another one.
            groups = ([row.get("contacts") for row in state.get("cwSkimmerRows", []) + state.get("cwSkimmerHeld", [])]
                      if state.get("cwSkimmer") else [state.get("cwContacts")])
            profiles = {p["qrz"]:p["profile"] for group in groups if group
                        for p in group["stations"] if p.get("profile")}
            if profiles:
                self.qrz_open = {**self.qrz_open, "stations":[
                    {**p,"profile":profiles[p["qrz"]]} if p["qrz"] in profiles else p
                    for p in self.qrz_open["stations"]]}
            self.draw_qrz(image,out)
            return image
        if self.tuner_open:
            self.card(out,(168,175,856,438))
            out.text((512,221),"Accordatore antenna",fill=CYAN,font=TITLE,anchor="mm")
            if self.tuner_baseline_confirm:
                out.text((512,273),"Portante RTTY di circa 3 s alla potenza RF impostata.",fill=TEXT,font=LABEL,anchor="mm")
                out.text((512,298),"Verifica antenna collegata e frequenza libera.",fill=MUTED,font=LABEL,anchor="mm")
                self.control(out,self.TUNE_CLOSE,"Annulla",(-1,-1,-1,-1))
                self.control(out,self.TUNER,"Confronta con radio",(-1,-1,-1,-1),accent=True)
                self.control(out,self.TUNE_CONFIRM,"Conferma misura",(-1,-1,-1,-1),accent=True)
                return image
            if self.tuner_notice is None:
                out.text((512,273),"La radio emetterà una portante.",fill=TEXT,font=LABEL,anchor="mm")
                out.text((512,298),"Verifica antenna collegata e frequenza libera.",fill=MUTED,font=LABEL,anchor="mm")
            if not self.tuner_busy:
                out.rounded_rectangle(self.TUNE_CONFIRM,radius=8,fill="#744a15",outline=AMBER)
                out.text((726,381),"Inserisci e accorda" if state.get("antennaOn") is False else "Avvia accordatura",fill=TEXT,font=LABEL,anchor="mm")
                if state.get("antennaOn") is True:
                    self.control(out,self.TUNER,"Disinserisci",(-1,-1,-1,-1),accent=True)
                elif state.get("antennaOn") is False:
                    self.control(out,self.TUNER,"Misura in corso…" if state.get("antennaMeasuring") else "Misura Prima",
                                 (-1,-1,-1,-1),accent=True)
            if state.get("antennaMeasuring") and state.get("antennaBaseline"):
                sample = state["antennaBaseline"]
                out.text((512,299),f"SWR CI-V {sample['value']} · {sample.get('raw','')}",
                         fill=MINT,font=LABEL,anchor="mm")
            if self.tuner_notice or state.get("antennaResult"):
                out.text((512,328),bounded((self.tuner_notice if self.tuner_busy else state.get("antennaResult")) or self.tuner_notice,LABEL,640),fill=TEXT,font=LABEL,anchor="mm")
            if not self.tuner_busy:
                self.control(out,self.TUNE_CLOSE,"Chiudi" if self.tuner_notice else "Annulla",(-1,-1,-1,-1))
            return image
        if self.full_panel and page=="main":
            if self.rbn:
                self.rbn.refresh()
                self.rbn.draw(self,out,state)
                return image
            if self.ft8_cluster:
                self.ft8_cluster.refresh(state)
                self.ft8_cluster.draw_full(self,out)
                return image
            self.full_panel = False
        if self.ft8_cluster and page=="main":
            self.rbn = None
            self.vfo(out,state)
            if self.cw_layout and self.swap_audio:
                self.compact_cw_audio(image,out,state,waterfall,signal)
                self.decoder(image,out,state,elapsed,cq_only,True)
                self.ft8_cluster.refresh(state)
                self.ft8_cluster.draw(self,PanelDraw(out,(654,392,1004,584),(20,305,640,580)))
                return image
            if self.rf is not None: self.rf.draw(self,image,out,state)
            else: self.audio(image,out,state,waterfall,signal,True)
            self.decoder(image,out,state,elapsed,cq_only,True)
            self.ft8_cluster.refresh(state)
            self.ft8_cluster.draw(self,out)
            return image
        if self.rf is not None and page=="main":
            self.vfo(out,state)
            self.rf.draw(self,image,out,state)
            self.decoder(image,out,state,elapsed,cq_only,visible)
            if self.rbn is not None:
                self.rbn.refresh()
                if state.get("mode") in ("CW","CWR"):self.rbn.draw_split(self,out,state)
            return image
        if self.rbn is not None and page=="main":
            self.rbn.refresh()
            if state.get("mode") in ("CW", "CWR"):
                self.vfo(out,state)
                if self.swap_audio:
                    self.compact_cw_audio(image,out,state,waterfall,signal)
                    self.decoder(image,out,state,elapsed,cq_only,visible)
                    self.rbn.draw_split(self,PanelDraw(out,(654,255,1004,584),(20,305,640,580)),state)
                    return image
                self.audio(image,out,state,waterfall,signal,True)
                self.decoder(image,out,state,elapsed,cq_only,visible)
                self.rbn.draw_split(self,out,state)
                return image
            self.rbn.draw(self,out,state)
            return image
        if page=="main":
            self.vfo(out,state)
            if self.swap_cw and self.can_swap_cw(state):
                self.compact_cw_audio(image,out,state,waterfall,signal,tall=True)
                self.wide_cw_rx(image,out,state)
                return image
            self.audio(image,out,state,waterfall,signal,visible or not state.get("digitalMode"))
            self.decoder(image,out,state,elapsed,cq_only,visible)
        elif page=="ft8":
            self.expanded(image,out,state,cq_only,snapshot,ft8_page,notice)
        elif page in ("sstv-gallery", "globe", "dx-cluster", "reply-setup", "mini-log", "aggiornamenti", "js8-chat", "ft8-auto", "radio-tools"):
            view = (128, 72, 896, 584)
            resampling = Image.Resampling.BILINEAR if page == "globe" else Image.Resampling.LANCZOS
            image.paste(compact.resize((768, 512), resampling), view[:2])
            self.regions.append((view,(0,0,480,320)))
        elif page in ("Modo","Filtro","Banda","TRV","Wait Sync","Parti subito","Tono CW","Profilo WSPR","Velocità JS8Call"):
            self.card(out,(20,68,640,580))
            self.telemetry(out,state,(654,68,1004,377))
            self.control(out,(498,83,619,120),"Chiudi",self.native["MENU_CLOSE"])
            if page == "Modo":
                y = 104
                marine_mode = (state.get("marineRx") or {}).get("mode")
                for title,cells in self.native["mode_rows"]():
                    out.text((39,y),tr(title),fill=CYAN,font=LABEL)
                    columns = len(cells) if len(cells)<=5 else 4
                    step = 590//columns
                    for i,(target,(label,path,payload)) in enumerate(cells):
                        x,top = 39+(i%columns)*step,y+23+(i//columns)*61
                        tone = "mode" if title=="Decoder digitali" else None
                        if path is None and payload["mode"]==marine_mode:
                            tone = "ai-active"
                        self.control(out,(x,top,x+step-9,top+53),label,target,tone=tone)
                    y += 92+((len(cells)-1)//columns)*61
            else:
                for index,(target,(label,path,payload)) in enumerate(self.native["menu_grid"](page,digital)):
                    x,y=39+index%4*146,150+index//4*82
                    detail=f"{display_mhz(payload['hz'])} MHz" if page=="Banda" and digital and path=="/tune" else None
                    self.control(out,(x,y,x+132,y+67),label,target,detail=detail)
            if status:
                out.text((39,526),bounded(status,LABEL,570),fill=RED,font=LABEL)
        elif page in ("reply", "callsign", "locator", "F-INP", "GENE", "wifi"):
            self.card(out,(20,68,640,580))
            self.telemetry(out,state,(654,68,1004,377))
            n = self.native
            if page == "reply":
                self.reply_page(out,state,context)
            elif page in ("callsign","locator"):
                self.keyboard(out,context["editor"] or "—",n["locator_keys"](page == "callsign"),
                              n["LOCATOR_ACTIONS"],context["editor_status"])
            elif page in ("GENE","F-INP"):
                self.keyboard(out,f"{context['frequency'] or '—'} MHz",n["frequency_keys"](),{},status)
                self.control(out,(669,419,799,461),"Indietro",n["MENU_CLOSE"])
            else:
                self.wifi_page(out,context["wifi"])
        else:
            self.card(out,(20,68,640,580))
            self.telemetry(out,state,(654,68,1004,377))
            view=(41,126,619,512)
            image.paste(compact.resize((view[2]-view[0],view[3]-view[1]),Image.Resampling.BILINEAR),view[:2])
            self.regions.append((view,(0,0,480,320)))
        return image
