"""Native 1024x600 and 480x320 marine receiver, sharing the controller API."""
import io
import json
import textwrap
import time
import urllib.error
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont
import ic7300_globe
from ic7300_marine_land import COAST
from ic7300_marine import CHANNELS, OFFSET, STATIONS

BASE="#08121c"
CARD="#101f2d"
EDGE="#335269"
PALE="#aac3d7"
CYAN="#65d9ff"
GREEN="#93f3cd"
GOLD="#ffcf75"
WHITE="#eef6ff"


@lru_cache(maxsize=12)
def font(size,bold=False):
    path="/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf"
    return ImageFont.truetype(path,size)


def khz(h):
    return f"{h/1000:g} kHz" if h%1000==0 else f"{h/1000:.1f} kHz"


class MarineScreen:
    def __init__(self,fetch,post,large=True,language="it",entry_mode=None):
        self.fetch,self.post = fetch,post
        self.large = large
        self.it = language=="it"
        self.last = {}
        self.due = self.scroll = self.pic = 0
        self.photo = None
        self.actions = []
        self.error = ""
        self.rev = None
        self.marker = None
        self.role = ""
        self.map_key = None
        self.pins = []
        self.box = (596,147,1003,490) if large else (249,94,474,253)
        self.entry_mode = entry_mode
        self.choose(entry_mode or "NAVTEX")

    def tr(self,it,en):
        return it if self.it else en

    def choose(self,mode,hz=None):
        self.mode = mode
        self.hz = hz or dict(NAVTEX=490000,DSC=8414500,WXFAX=7880000)[mode]
        self.sites=[s for s in STATIONS if s["mode"]==mode]
        self.focus(next((i for i,s in enumerate(self.sites) if self.hz in s["channels"]),-1))
        self.scroll=0

    def focus(self,index):
        self.role = ""
        self.selected = index
        self.lat,self.lon = self.sites[index]["coords"] if index>=0 else (39,10)
        self.zoom = 1
        if index>=0 and self.hz not in self.sites[index]["channels"]:
            self.hz = self.sites[index]["channels"][0]

    def sync(self,s):
        a = s.get("active")
        # An explicit menu choice wins over a different session on first draw.
        follow = self.rev is not None or not self.entry_mode or (a and self.entry_mode==a["mode"])
        if self.rev!=s["revision"] and a and follow:
            self.choose(a["mode"],a["hz"])
        self.rev=s["revision"]
        self.last=s
        if self.error in ("Server non raggiungibile","Server unavailable"):
            self.error=""
        self.follow_message()

    def follow_message(self):
        if self.mode=="NAVTEX":
            nav=self.last.get("navtex",{})
            a=self.last.get("active")
            if (a and a["mode"]=="NAVTEX" and a["hz"]==self.hz and nav.get("role")=="probable"
                    and self.marker!=nav.get("code")):
                self.marker=nav["code"]
                idx=next((i for i,p in enumerate(self.sites) if p["name"]==nav["site"]),-1)
                if idx>=0:
                    self.focus(idx)
            return
        if self.mode!="DSC":
            self.marker=None
            return
        item=next((r for r in self.last.get("messages",[])
                   if r["mode"]=="DSC" and r["hz"]==self.hz),None)
        key=(self.hz,item["utc"] if item else None)
        if key==self.marker:
            return
        self.marker=key
        idx=next((i for i,site in enumerate(self.sites) if item and site["name"]==item.get("site")),-1)
        self.selected=idx
        self.role=item.get("role","") if item else ""
        if idx<0:
            self.lat,self.lon,self.zoom=40,10,1
        else:
            self.lat,self.lon=self.sites[idx]["coords"]
            self.zoom=1

    def refresh(self):
        if time.monotonic()<self.due:
            return
        self.due=time.monotonic()+.8
        try:
            self.sync(json.loads(self.fetch("/marine/state")[0]))
            if self.mode=="WXFAX" and self.pic!=self.last["picture"] and self.last["lines"]:
                buf=self.fetch("/marine/chart.png?small=1")[0]
                with Image.open(io.BytesIO(buf)) as picture:
                    self.photo=picture.convert("RGB")
                self.pic=self.last["picture"]
        except (OSError,ValueError,KeyError):
            self.error=self.tr("Server non raggiungibile","Server unavailable")
            self.last={}

    def tap(self,x,y,start=None):
        x1,y1,x2,y2=self.box
        if start is not None and x1<=start[0]<x2 and y1<=start[1]<y2:
            dx,dy=x-start[0],y-start[1]
            if abs(dx)+abs(dy)>9:
                k=133/((y2-y1)*self.zoom)
                self.lon=(self.lon-dx*k+180)%360-180
                self.lat=max(-89,min(89,self.lat+dy*k))
                return True
        self.error=""
        if x1<=x<x2 and y1<=y<y2 and not any(
                l<=x<r and t<=y<b for (l,t,r,b),_ in self.actions):
            nearest=min((((x-px)**2+(y-py)**2,i) for px,py,i in self.pins),default=(1000,0))
            if nearest[0]<=400:
                self.focus(nearest[1])
            return True
        for rect,action in self.actions:
            a,b,c,d=rect
            if a<=x<c and b<=y<d:
                if action=="close":
                    return False
                if action in CHANNELS:
                    self.choose(action)
                    self.marker=None
                    self.follow_message()
                elif action in ("prev","next"):
                    options=CHANNELS[self.mode]
                    self.choose(self.mode,options[(options.index(self.hz)+(1 if action=="next" else -1))%len(options)])
                elif action in ("left","right"):
                    self.focus((self.selected+(1 if action=="right" else -1))%len(self.sites))
                elif action in ("+","-"):
                    self.zoom=max(1,min(16,self.zoom*(1.45 if action=="+" else 1/1.45)))
                elif action=="center":
                    self.focus(self.selected)
                elif action in ("up","down"):
                    self.scroll=max(0,self.scroll+(1 if action=="down" else -1))
                elif action in ("start","stop","manual"):
                    try:
                        self.sync(self.post("/marine/control",dict(action=action,mode=self.mode,hz=self.hz)))
                        self.due=0
                    except urllib.error.HTTPError as error:
                        try:
                            self.error=json.load(error)["message"]
                        except (OSError,ValueError,KeyError):
                            self.error="Errore RX"
                    except (OSError,ValueError):
                        self.error="Errore RX"
                return True
        return True

    def globe(self,image):
        l,t,r,b=self.box
        key=self.mode,self.selected,self.lat,self.lon,self.zoom,self.hz
        if key!=self.map_key:
            self.canvas=Image.new("RGB",(r-l,b-t),CARD)
            out=ImageDraw.Draw(self.canvas)
            mid,midy=(r-l)//2,(b-t)//2
            radius=(midy-5)*self.zoom
            def pos(x,y):
                return round(mid+radius*x),round(midy+radius*y)
            area=(*pos(-1,-1),*pos(1,1))
            out.ellipse(area,"#0d3451","#398bbe",2)
            scene=ic7300_globe.globe(None,self.sites,self.lat,self.lon,outlines=COAST)
            for land in scene["land"]:
                if len(land)>2:
                    out.polygon([pos(*p) for p in land],"#226271")
            for what,color in (("grid","#32617a"),("coast","#71acbe")):
                for x,y,a,d in scene[what]:
                    out.line((*pos(x,y),*pos(a,d)),color,1)
            self.pins=[]
            for site in sorted(scene["spots"],key=lambda s:s["index"]==self.selected):
                x,y=pos(site["x"],site["y"])
                self.pins.append((l+x,t+y,site["index"]))
                on=site["index"]==self.selected
                if on:
                    out.ellipse((x-10,y-10,x+10,y+10),outline=GOLD,width=2)
                out.ellipse((x-5,y-5,x+5,y+5),GOLD if on else GREEN if self.hz in site["channels"] else PALE,BASE)
                if self.large and self.mode=="NAVTEX" and self.zoom>=3 and self.hz in site["channels"]:
                    code=site["ids"][site["channels"].index(self.hz)]
                    out.text((x+12,y-11),code,WHITE,font(13,True),stroke_width=2,stroke_fill=BASE)
            self.map_key=key
        image.paste(self.canvas,(l,t))

    def nav_signal(self,active):
        nav = self.last.get("navtex",{})
        state = nav.get("signal") if active else "idle"
        tr = self.tr
        if self.error:
            return self.error,GOLD
        if state=="locked":
            label = tr("Agganciato","Locked")+" · "+nav.get("code","ZCZC")
            if nav.get("role")=="probable":
                label += " · "+nav["site"].split(" · ")[0]+tr(" (prob.)"," (likely)")
            return label,GREEN
        if state=="idle":
            return (tr("Canale selezionato · premi Avvia RX","Channel selected · press Start RX")
                    if self.last.get("active") else tr("RX inattivo","RX idle")),PALE
        if state=="paused":
            return tr("In pausa · controlla VFO e RX","Paused · check VFO and RX"),GOLD
        if state=="waiting":
            return tr("Attesa audio","Waiting for audio"),GOLD
        if state=="search":
            return tr("Ricerca ZCZC","Searching for ZCZC"),GOLD
        return tr("Attesa controller","Waiting for controller"),PALE

    def nav_plan(self,out,tx):
        tr,large = self.tr,self.large
        plan = self.last.get("navtex",{}).get("channels",{}).get(str(self.hz))
        x,right,y = (41,546,255) if large else (11,239,106)
        if plan:
            item,window = plan["upcoming"],plan.get("window")
            h,rem = divmod(plan["seconds"],3600)
            m,sec = divmod(rem,60)
            kind = {"weather":tr("Meteo","Weather"),"warning":tr("Avvisi","Warnings"),
                    "both":tr("Avvisi e meteo","Warnings and weather")}[item["kind"]]
            caption = tr("Prossima","Next")+" · "+item["utc"]+" UTC"
            if large:
                caption += " · "+kind
            tx(x,y,caption,PALE,14 if large else 10)
            station = item["station"]
            if large:
                station += " · "+item["code"]
            tx(x,y+(24 if large else 16),station,WHITE,18 if large else 11,
               limit=332 if large else 150,bold=True)
            tx(right,y+(12 if large else 8),f"{h:02}:{m:02}:{sec:02}",CYAN,
               26 if large else 13,"rm",150 if large else 75,True)
            if window:
                current = tr("Fascia","Slot")+" "+window["utc"]+" UTC · "+window["station"]
                tx(x,y+(48 if large else 32),current,GOLD,14 if large else 10,
                   limit=504 if large else 228)
        else:
            label = tr("Orari non disponibili","No schedule") if self.last else tr("Attesa controller","Waiting for controller")
            tx(x,y+(9 if large else 6),label,PALE,16 if large else 11)
        line = (314 if large else 147) if plan and plan.get("window") else (299 if large else 132)
        out.line((x,line,right,line),EDGE)
        return line+(18 if large else 11)

    def draw(self):
        self.refresh()
        s=self.last
        a=s.get("active")
        active=a and a["mode"]==self.mode and a["hz"]==self.hz
        nav=self.mode=="NAVTEX"
        if nav:
            label,colour=self.nav_signal(active)
            if not active or s.get("navtex",{}).get("signal")=="paused":
                s=dict(s,audio=False)
        large=self.large
        width,height=(1024,600) if large else (480,320)
        im=Image.new("RGB",(width,height),BASE)
        out=ImageDraw.Draw(im)
        self.actions=[]
        tr=self.tr
        def tx(x,y,val,color=WHITE,size=None,align="lm",limit=None,bold=False):
            f=font(size or (16 if large else 11),bold)
            val=str(val)
            if limit and f.getlength(val)>limit:
                val=val[:max(1,int(len(val)*limit/f.getlength(val)))]
                while val and f.getlength(val+"…")>limit:
                    val=val[:-1]
                val+="…"
            out.text((x,y),val,color,f,anchor=align)
        def btn(box,label,action,on=False,disabled=False):
            x,y,r,b=box
            bg="#146abd" if on else "#142333" if disabled else "#193347"
            out.rounded_rectangle(box,7 if large else 4,bg,"#69bdff" if on else EDGE)
            tx((x+r)//2,(y+b)//2,label,PALE if disabled else WHITE,15 if large else 11,"mm",r-x-4,True)
            if not disabled:
                self.actions.append((box,action))
        y=31 if large else 16
        tx(18 if large else 6,y,"MARINE RX",CYAN,22 if large else 12,bold=True)
        for i,m in enumerate(CHANNELS):
            x=(177+i*113) if large else 88+i*67
            btn((x,8 if large else 2,x+(105 if large else 64),54 if large else 31),m,m,m==self.mode)
        info=(a["mode"]+" · "+khz(a["hz"])) if a else tr("Solo ascolto","RX only")
        tx(width-(80 if large else 43),y,info,GREEN,17 if large else 11,"rm",370 if large else 145,True)
        btn((width-(64 if large else 38),8 if large else 2,width-10 if large else width-3,54 if large else 31),"X","close")
        if large:
            out.line((16,63,1007,63),CYAN,2)
            btn((16,76,67,118),"‹","prev")
            tx(154,97,khz(self.hz),GREEN,21,"mm",164,True)
            btn((240,76,291,118),"›","next")
            tx(314,97,"USB  "+khz(self.hz-OFFSET[self.mode]),WHITE,18)
            btn((573,76,764,118),tr("In ascolto","Listening") if active else tr("Avvia RX","Start RX"),"start",True,bool(active or not s))
            btn((776,76,1008,118),tr("Stop · ripristina VFO","Stop · restore VFO"),"stop",False,not a)
            out.rounded_rectangle((14,133,574,553),13,CARD,EDGE)
            out.rounded_rectangle((586,133,1009,553),13,CARD,EDGE)
            tx(29,158,self.mode+"  /  "+{"NAVTEX":"SITOR-B","WXFAX":"120 LPM · IOC 576","DSC":"MF / HF"}[self.mode],CYAN,17,bold=True)
            tx(555,158,f"{s.get('level','—')} dBFS" if s.get("audio") else "— dBFS",GREEN,16,"rm")
            out.rounded_rectangle((29,180,557,188),4,EDGE)
            extent=int(max(0,min(1,(s.get("level",-99)+90)/90))*528)
            if extent and s.get("audio"):
                out.rounded_rectangle((29,180,29+extent,188),4,CYAN)
            if nav:
                out.ellipse((30,205,42,217),colour)
                tx(51,211,label,colour,15,limit=302,bold=True)
            else:
                tx(29,211,self.error or s.get("status","…"),GOLD if self.error else GREEN,16,limit=336)
            counters=(str(s.get("lines",0))+tr(" righe"," lines") if self.mode=="WXFAX" else
                      f"FEC {s.get('corrected',0)}  ·  ERR {s.get('errors',0)}")
            if not nav or active:
                tx(555,211,f"{int(s.get('seconds',0))} s  ·  {counters}",PALE,14,"rm",198 if nav else None)
            out.rounded_rectangle((27,235,560,491),9,BASE,EDGE)
        else:
            btn((5,36,37,66),"‹","prev")
            tx(85,51,khz(self.hz),GREEN,12,"mm",89,True)
            btn((133,36,165,66),"›","next")
            tx(171,51,"USB "+khz(self.hz-OFFSET[self.mode]),WHITE,11)
            btn((288,36,365,66),"RX ON" if active else tr("Avvia RX","Start RX"),"start",True,bool(active or not s))
            btn((371,36,475,66),"Stop · VFO","stop",False,not a)
            if nav:
                out.ellipse((7,76,15,84),colour)
                tx(22,80,label,colour,12,limit=354,bold=True)
            else:
                tx(6,80,self.error or s.get("status","…"),GOLD if self.error else GREEN,12,limit=335)
            tx(470,80,str(s["level"])+" dBFS" if s.get("audio") else "— dBFS",CYAN,11,"rm")
            out.rounded_rectangle((5,94,245,251),6,CARD,EDGE)
        self.globe(im)
        if large:
            tx(600,152,tr("Stazioni costiere","Coastal stations"),CYAN,15,bold=True)
            btn((598,440,644,484),"−","-")
            btn((945,440,991,484),"+","+")
            btn((599,500,647,541),"‹","left")
            btn((951,500,997,541),"›","right")
        else:
            btn((250,218,285,251),"−","-")
            btn((439,218,474,251),"+","+")
            btn((250,256,281,286),"‹","left")
            btn((443,256,475,286),"›","right")
        name=tr("Seleziona sito","Select site") if self.mode=="DSC" else tr("Nessuna in elenco","No site listed")
        if self.selected>=0:
            site=self.sites[self.selected]
            name=site["name"]
            if self.role:
                name=("Dest. " if self.role=="target" else "Da ")+name
            if site["ids"]:
                name=site["ids"][site["channels"].index(self.hz)]+" · "+name
        btn((657,500,941,541) if large else (285,256,439,286),name,"center")
        if self.mode=="WXFAX":
            if self.photo:
                view=self.photo.copy()
                view.thumbnail((521,244) if large else (236,149))
                im.paste(view,((294 if large else 125)-view.width//2,(363 if large else 172)-view.height//2))
            else:
                tx(294 if large else 125,355 if large else 170,tr("Attesa carta meteo","Waiting for chart"),PALE,align="mm")
            btn((29,500,283,541) if large else (5,256,145,286),tr("Inizia a metà carta","Join chart"),"manual",False,not (active and s.get("faxManual")))
            tx(315 if large else 154,520 if large else 271,str(s.get("lines",0))+tr(" righe"," lines"),PALE)
        else:
            top=self.nav_plan(out,tx) if nav else (257 if large else 106)
            pitch=23 if large else 14
            count=((479 if large else 240)-top)//pitch+1 if nav else 10
            rows=[r for r in s.get("messages",[]) if r["mode"]==self.mode]
            lines=[]
            if active and s.get("preview"):
                if nav:
                    live=[(part,GREEN) for v in s["preview"].splitlines()
                          for part in (textwrap.wrap(v,49 if large else 32) or [""])]
                    lines.extend(live[-count:])
                else:
                    lines.extend((v,GREEN) for v in s["preview"].splitlines()[-8:])
            for r in rows:
                lines.append((r["utc"][6:]+" UTC  "+r["title"]+(" …" if r.get("partial") else ""),GOLD if r.get("urgent") else CYAN))
                if r.get("site"):
                    label={"sender":"Da","target":"Dest.","regional":"B1 · area",
                           "ambiguous":tr("Codice condiviso","Shared code"),
                           "probable":tr("Probabile","Likely")}[r["role"]]
                    lines.append((label+"  "+r["site"],GREEN))
                lines.extend((v,WHITE) for v in r["text"].splitlines())
                lines.append(("",PALE))
            if not lines:
                lines=[(tr("In attesa del segnale","Waiting for signal") if active else tr("Seleziona il canale e avvia RX","Select a channel and start RX"),WHITE),
                       ("",PALE),(tr("Avvisi a orari prestabiliti","Scheduled transmissions") if self.mode=="NAVTEX" else tr("Solo chiamate con ECC valido","Only calls with valid ECC"),PALE)]
            wrapped=[(w,c) for v,c in lines for w in (textwrap.wrap(v,49 if large else 32) or [""])]
            pages=max(1,(len(wrapped)+count-1)//count)
            self.scroll=min(self.scroll,pages-1)
            for i,(v,c) in enumerate(wrapped[self.scroll*count:self.scroll*count+count]):
                tx(41 if large else 11,top+pitch*i,v,c,16 if large else 11,limit=506 if large else 228)
            btn((29,500,85,541) if large else (5,256,44,286),"‹","up",False,self.scroll==0)
            btn((500,500,557,541) if large else (204,256,244,286),"›","down",False,self.scroll==pages-1)
            tx(290 if large else 125,520 if large else 271,f"{len(rows)} MSG   ·   {self.scroll+1} / {pages}",PALE,align="mm")
        tx(17 if large else 5,577 if large else 304,tr("Solo RX · sperimentale · non per la sicurezza di bordo","Receive only · experimental · not for maritime safety"),GOLD,14 if large else 10)
        if large:
            tx(1006,577,tr("Trascina il globo · tocca un sito per selezionarlo","Drag globe · tap a site to select"),PALE,14,"rm")
        return im
