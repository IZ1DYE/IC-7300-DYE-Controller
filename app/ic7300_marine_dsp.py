"""Receive-only 12 kHz demodulators. No serial, network or audio output here."""
import io
import re
from collections import deque
from functools import reduce
from operator import xor

import numpy as np
from PIL import Image

# ITU-R M.476 (least significant bit first). All symbols have weight four.
ALPHABET = (0x47,0x72,0x1d,0x53,0x56,0x1b,0x35,0x69,0x4d,0x17,0x1e,0x65,0x39,
            0x59,0x71,0x2d,0x2e,0x55,0x4b,0x74,0x4e,0x3c,0x27,0x3a,0x2b,0x63)
LETTERS = dict(zip(ALPHABET, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
FIGURES = dict(zip(ALPHABET, "-?: 3!&#8 ().,9014'57=2/6+"))
for table in (LETTERS, FIGURES):
    table.update({0x5c:" ", 0x78:"", 0x6c:"\n", 0xf:"", 0x33:"", 0x66:"", 0x6a:""})
NAV_TYPES = {"A":"Navigazione", "B":"Meteo · allerta", "C":"Ghiaccio", "D":"SAR",
             "E":"Bollettino meteo", "F":"Piloti", "G":"AIS", "L":"Navigazione",
             "Z":"Nessun avviso"}
FORMATS = {102:"Area", 112:"Soccorso", 114:"Gruppo", 116:"Tutte le navi",
           120:"Individuale", 123:"Telefonia"}
CATEGORY = {100:"Routine", 103:"Commerciale", 106:"Servizio", 108:"Sicurezza",
            110:"Urgenza", 112:"Soccorso"}
NATURE = {100:"Incendio",101:"Allagamento",102:"Collisione",103:"Incaglio",
          104:"Sbandamento",105:"Affondamento",106:"Alla deriva",107:"Non specificato",
          108:"Abbandono nave",109:"Pirateria",110:"Uomo in mare",112:"EPIRB"}


def mmsi(values):
    if len(values) != 5 or any(not 0 <= v < 100 for v in values):
        return ""
    return "".join("%02d" % v for v in values)[:9]


def position(values):
    if len(values) != 5 or any(not 0 <= v < 100 for v in values):
        return ""
    s = "".join("%02d" % v for v in values)
    q, la, lm, lo, om = map(int,(s[0],s[1:3],s[3:5],s[5:8],s[8:]))
    if q > 3 or max(lm, om) > 59 or la+lm/60 > 90 or lo+om/60 > 180:
        return ""
    return f"{la:02}°{lm:02}′{'NNSS'[q]} {lo:03}°{om:02}′{'EWEW'[q]}"


def parse_dsc(words):
    """M.493. Both format symbols counted once in ECC. Never show unchecked alerts."""
    if len(words) < 11 or words[0] not in FORMATS or words[0] != words[1]:
        return
    if words[-2] not in (117,122,127) or None in words or reduce(xor, words[1:]):
        return
    fmt = words[0]
    target, location, utc = "", "", ""
    kind = FORMATS[fmt]
    if fmt == 112:
        if len(words) < 18:
            return
        src = mmsi(words[2:7])
        kind += " · " + NATURE.get(words[7], str(words[7]))
        location = position(words[8:13])
        if words[13] < 24 and words[14] < 60:
            utc = "%02d:%02d UTC" % tuple(words[13:15])
    else:
        i = 2 if fmt == 116 else 7
        if len(words) < i+10 or words[i] not in CATEGORY:
            return
        if fmt in (114,120,123):
            target = mmsi(words[2:7])
            if not target:
                return
        src = mmsi(words[i+1:i+6])
        command = words[i+6]
        kind += " · " + ("Test" if command == 118 else CATEGORY[words[i]])
        if command == 121 and len(words) >= i+16 and words[i+8] == 55:
            location = position(words[i+9:i+14])
    if not src:
        return
    fields = [kind, "MMSI " + src + (" → " + target if target else ""), location, utc,
              "ECC OK · " + " ".join(map(str, words))]
    return dict(title="DSC · "+src, text="\n".join(filter(None, fields)), urgent=fmt==112 or
                (fmt!=112 and words[2 if fmt==116 else 7] in (110,112)), sender=src, target=target)


def dsc_word(n):
    zeros = 7 - bin(n).count("1")
    return n | ((zeros & 1)<<9) | ((zeros & 2)<<7) | ((zeros & 4)<<5)


DSC_TABLE = {dsc_word(i):i for i in range(128)}
NAV_TABLE = {i:i for i in range(128) if bin(i).count("1")==4}


class FSK:
    """Two 170 Hz shift matched filters, eight samples per symbol at 100 Bd.
    Find message headers in the interleaved DX/RX stream, including inverted FSK.
    Re-estimate symbol phase from local correlation throughout long bulletins.
    """
    def __init__(self, mode):
        self.mode = mode
        self.n = 7 if mode == "NAVTEX" else 10
        self.table = NAV_TABLE if self.n == 7 else DSC_TABLE
        self.tail = np.zeros(105)
        self.tones = np.exp(-2j*np.pi*np.array([[1615],[1785]])*np.arange(120)/12000)
        self.samples = np.zeros(0)
        self.step = self.n*8
        self.cursor = None
        self.preview = ""
        self.frames = []
        self.corrected = self.errors = 0
        self.stage = "Ricerca ZCZC" if self.n == 7 else "Ricerca DSC"
        self.failures = 0
        self.phase = 1
        self.letters = True
        self.words = []
        self.pending = bytearray()
        self.nav_pairs = deque(maxlen=24)

    @property
    def nav_locked(self):
        # Repeated DX/RX symbols confirm ongoing sync even when RSSI is high
        # on noise. A short fade clears the lamp before abandoning the frame.
        return (self.n==7 and self.cursor is not None and self.preview.startswith("ZCZC")
                and sum(list(self.nav_pairs)[-12:])>=2)

    def feed(self, pcm):
        self.pending.extend(pcm)
        if len(self.pending) < 2400:
            return []
        length = len(self.pending)//240*240
        audio = np.frombuffer(bytes(self.pending[:length]), "<i2")
        del self.pending[:length]
        block = np.concatenate((self.tail,audio))
        self.tail = block[-105:].copy()
        # Integrate each tone for one bit. Dot without BLAS thread startup.
        windows = np.lib.stride_tricks.sliding_window_view(block,120)[::15]
        power = np.abs(np.einsum("ij,kj->ik",windows,self.tones))**2
        a,b = power.T
        self.samples = np.concatenate((self.samples,(a-b)/(a+b+1e-9)))
        self.frames = []
        if self.cursor is None:
            self.acquire()
        while self.cursor is not None and self.cursor+6*self.step+3 <= len(self.samples):
            self.consume()
        retain = self.cursor-8 if self.cursor is not None else len(self.samples)-12*self.step
        if retain > 0:
            self.samples = self.samples[retain:]
            if self.cursor is not None:
                self.cursor -= retain
        return self.frames

    def acquire(self):
        # Four initial symbols, each repeated five slots later. For DSC the
        # first two are the duplicated format specifier and only these are fixed.
        n = self.n
        spans = (0,2,4,6,5,7,9,11) if n==7 else (0,2,5,7)
        count = len(self.samples)-(max(spans)+1)*self.step+1
        if count <= 0:
            return
        rows = np.arange(n)*8
        if n == 7:
            wanted = (0x63,0x1d)*4
            # Cheap first-stage gate for either polarity.
            patterns = [wanted]
        else:
            patterns = [(dsc_word(i),)*4 for i in FORMATS]
        best = None
        for pattern in patterns:
            signs = (((np.array(pattern)[:,None]>>np.arange(n))&1)*2-1).astype(float)
            # Only evaluate the delayed copies at likely header positions.
            first = sum(self.samples[j:j+count]*s for j,s in zip(rows,signs[0]))
            ix = np.flatnonzero(abs(first) > .52*n)
            if not len(ix):
                continue
            windows = self.samples[ix[:,None,None]+np.array(spans)[None,:,None]*self.step+rows]
            quality = (windows*signs).mean(axis=(1,2))
            j = np.argmax(abs(quality))
            score = abs(quality[j])
            if score >= (.65 if n==7 else .74) and (not best or score > best[0]):
                best = (score, int(ix[j]), 1 if quality[j]>0 else -1)
        if best:
            _, self.cursor, self.phase = best
            self.words = []
            self.nav_pairs.clear()
            self.preview = ""
            self.letters = True
            self.failures = 0
            self.stage = "Sincronizzato"

    def consume(self):
        p = self.cursor
        offsets = np.arange(max(-2,-p),3)
        idx = p+offsets[:,None]+8*np.arange(self.n)
        left = self.samples[idx]*self.phase
        right = self.samples[idx+5*self.step]*self.phase
        # Slowly track sampling drift without jumping to adjacent symbols.
        j = np.argmax(np.mean(abs(left)+abs(right),axis=1)-.022*abs(offsets))
        self.cursor += 2*self.step+int(np.sign(offsets[j]))
        def lookup(soft):
            return self.table.get(sum(1<<i for i,x in enumerate(soft) if x>0))
        dx,rx = lookup(left[j]),lookup(right[j])
        value = dx
        if dx != rx or dx is None:
            value = rx if dx is None else dx if rx is None else None
            if value is None:
                value = lookup(left[j]+right[j])
            if value is not None:
                self.corrected += 1
        if value is None:
            self.errors += 1
            self.failures += 1
        else:
            self.failures = 0
        self.words.append(value)
        if self.n == 7:
            self.nav_pairs.append(dx is not None and dx==rx)
            if value in (0x36,0x5a):
                self.letters = value == 0x5a
            else:
                self.preview += (LETTERS if self.letters else FIGURES).get(value,"·")
            lost = len(self.nav_pairs)==self.nav_pairs.maxlen and not any(self.nav_pairs)
            if self.preview.rstrip().endswith("NNNN") or self.failures>=6 or lost or len(self.words)>3800:
                self.finish()
        else:
            if len(self.words)>=11 and self.words[-2] in (117,122,127):
                frame = parse_dsc(self.words)
                if frame:
                    self.frames.append(frame)
                    self.finish()
                    return
            if self.failures>=4 or len(self.words)>72:
                self.finish()

    def finish(self):
        if self.n==7 and self.cursor is not None:
            match = re.match(r"ZCZC\s*([A-Z]{2}\d{2})", self.preview)
            if match:
                key = match[1]
                self.frames.append(dict(title=key+" · "+NAV_TYPES.get(key[1],"NAVTEX"),
                                        text=self.preview.strip(), code=key, urgent=key[1] in "BD",
                                        partial=not self.preview.rstrip().endswith("NNNN")))
        self.stage = "Ricerca ZCZC" if self.n==7 else "Ricerca DSC"
        self.cursor = None
        self.preview = ""
        self.words = []


class FaxPage:
    """One buffer per chart. A subsequent sync must not mutate a published page."""
    def __init__(self,width,limit):
        self.image = Image.new("L",(width,limit),255)
        self.lines = 0

    def png(self, small=False):
        if not self.lines:
            return b""
        img = self.image.crop((0,0,self.image.width,self.lines))
        if small:
            img.thumbnail((740,900),Image.Resampling.BILINEAR)
        buf = io.BytesIO()
        img.save(buf,"PNG",compress_level=1)
        return buf.getvalue()


class Fax:
    """120 LPM / IOC 576, USB baseband black 1500 and white 2300 Hz.
    Follow 300/450 Hz APT and the narrow white phasing pulse. Manual phased
    override allows joining a weather chart when its start has already passed.
    """
    WIDTH = 1809
    LIMIT = 2350

    def __init__(self, shift=400):
        self.shift = shift
        self.mix = np.exp(-2j*np.pi*1900*np.arange(6000)/12000)
        win = np.hanning(19)
        self.kernel = win / win.sum()
        self.tail = np.zeros(19,dtype=complex)
        self.pending = bytearray()
        self.pulses = deque(maxlen=5)
        self.page = FaxPage(self.WIDTH,self.LIMIT)
        self.offset = 0
        self.phase_offset = None
        self.stage = "Attesa APT / fase"
        self.drawing = False
        self.apt_start = self.apt_end = 0
        self.seq = 0
        self.preview = ""
        self.corrected = self.errors = 0
        self.done = False

    @property
    def lines(self):
        return self.page.lines

    @property
    def image(self):
        return self.page.image

    @property
    def can_join(self):
        return not self.drawing and not self.done and self.phase_offset is None

    def manual(self):
        if self.can_join:
            self.begin(0)

    def begin(self, offset):
        if self.drawing or self.done:
            return
        if self.lines:
            self.page = FaxPage(self.WIDTH,self.LIMIT)
        self.offset = offset
        self.apt_start = self.apt_end = 0
        self.part = self.phase_offset = None
        self.pulses.clear()
        self.drawing = True
        self.stage = "Carta in ricezione"

    def feed(self, pcm):
        self.pending.extend(pcm)
        while len(self.pending) >= 12000:
            samples = np.frombuffer(bytes(self.pending[:12000]),"<i2")
            del self.pending[:12000]
            x = np.concatenate((self.tail, samples*self.mix))
            self.tail = x[-19:].copy()
            y = np.convolve(x,self.kernel,"valid")
            delta = np.angle(y[1:]*np.conj(y[:-1])) * (12000/(2*np.pi*self.shift))
            self.row(delta)
        return []

    def row(self, delta):
        transitions = np.count_nonzero(np.diff(delta>0))
        def apt(rate):
            if abs(transitions-rate)>35:
                return False
            spectrum = abs(np.fft.rfft(np.clip(delta,-1,1)))
            return max(spectrum[rate//2-2:rate//2+3])>1300
        if self.drawing:
            # Image features (including the end bars) can resemble phasing.
            # Once locked, never search for phase or reinitialise this page.
            self.apt_end = self.apt_end+1 if apt(450) else 0
            if self.apt_end>=2:
                self.finish()
                return
        else:
            self.apt_start = self.apt_start+1 if apt(300) else 0
            if self.apt_start>=2:
                self.done = False
                self.pulses.clear()
                self.phase_offset = None
                self.stage = "APT · attesa fase"
                return
            # A completed chart stays locked until a fresh APT start. On
            # initial tuning we can also acquire directly during phasing.
            if self.done or self._phasing(delta):
                return
            if self.phase_offset is None:
                return
            self.begin(self.phase_offset)
        self._append_line(delta)

    def _phasing(self, delta):
        white = delta > 0
        if .025 < white.mean() < .09:
            # A circular pulse may straddle our local line boundary.
            counts = np.cumsum(np.r_[0,white,white[:299]])
            score = counts[300:] - counts[:-300]
            offset = int(np.argmax(score))
            if score[offset] >= 220:
                self.pulses.append(offset)
                if len(self.pulses)>=3:
                    mid = self.pulses[-1]
                    diffs = [(i-mid+3000)%6000-3000 for i in self.pulses]
                    if max(map(abs,diffs)) < 100:
                        self.phase_offset = (mid+int(np.median(diffs)))%6000
                        self.stage = "Fase sincronizzata"
                return True
        self.pulses.clear()
        return False

    def _append_line(self, delta):
        # Splice two lines in time order instead of wrapping a row onto itself.
        pixels = np.clip(127.5*(delta+1),0,255).astype(np.uint8)
        if self.offset:
            part = pixels[self.offset:].copy()
            if self.part is None:
                self.part = part
                return
            pixels = np.concatenate((self.part,pixels[:self.offset]))
            self.part = part
        line = Image.fromarray(pixels[None,:]).resize((self.WIDTH,1),Image.Resampling.BOX)
        self.image.paste(line,(0,self.lines))
        self.page.lines += 1
        self.seq += 1
        if self.lines >= self.LIMIT:
            self.finish()

    def finish(self):
        if self.done:
            return
        self.drawing = False
        self.done = True
        self.apt_start = self.apt_end = 0
        self.phase_offset = self.part = None
        self.pulses.clear()
        self.stage = "Fine carta" if self.lines else "Attesa APT / fase"
        self.seq += 1

    def png(self, small=False):
        return self.page.png(small)
