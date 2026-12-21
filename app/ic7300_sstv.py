"""Streaming SSTV reception from signed 16-bit, 12 kHz mono audio."""

import io

import numpy as np
from PIL import Image

RATE = 12000
RELOCK_WINDOW_MS = 3300
MODES = {
    56: ("Scottie S2", 256, 277.692, 9.0),
    8: ("Robot 36", 240, 150.0, 9.0),
    44: ("Martin M1", 256, 446.446, 4.862),
    32: ("Martin M2", 256, 226.798, 4.862),
}
RX_MODES = ("Auto", *(mode[0] for mode in MODES.values()))


def samples(milliseconds):
    return round(RATE * milliseconds / 1000)


def video_frequency(pcm):
    count = len(pcm)
    size = 1 << (count - 1).bit_length()
    spectrum = np.fft.fft(pcm, n=size)
    spectrum[1:size//2] *= 2
    spectrum[size//2+1:] = 0
    analytic = np.fft.ifft(spectrum)[:count]
    frequency = np.angle(analytic[1:] * analytic[:-1].conj()) * RATE / (2*np.pi)
    return np.convolve(frequency, (0.25, 0.5, 0.25), mode="same")


class SSTVDecoder:
    header_basis = np.exp(-2j*np.pi*np.array([1100,1200,1300,1900])[:,None]
                          * np.arange(120)/RATE) * np.hanning(120)

    sync_window = np.hanning(48)
    sync_basis = np.exp(-2j*np.pi*1200*np.arange(48)/RATE) * sync_window

    def __init__(self, rx_mode="Auto", immediate=False):
        self.pending = bytearray()
        self.mode = ""
        self.lines = 0
        self.total = 0
        self.image = None
        self.line_start = 0.0
        self.last_chroma = np.full(320, 128, dtype=np.uint8)
        self.header_scan = 0
        self.rx_mode = rx_mode
        self.partial = False
        self.finished = False
        self.missed_sync = 0
        self.search_at = samples(950)*2
        self.immediate = immediate and rx_mode != "Auto"
        self.confirmed_syncs = 0
        self.sync_history = bytearray()
        self.sync_probe = samples(1450)*2

    def start(self, start, code, partial):
        self.mode, self.total, self.period, self.sync = MODES[code]
        self.image = np.zeros((self.total,320,3),dtype=np.uint8)
        self.lines = 0
        # Scottie sends green and blue before the in-line sync and red after it.
        self.lookbehind = 205 if code == 56 else 12
        if code == 56:
            if not partial:
                start += samples(188.128)
            elif start < samples(187):
                start += samples(self.period)
        self.line_start = float(start)
        self.header_scan = 0
        self.search_at = samples(950)*2
        self.partial = partial
        self.finished = False
        self.missed_sync = 0
        self.confirmed_syncs = 0

    def line_sync(self, pcm):
        hop = 12
        windows = np.lib.stride_tricks.sliding_window_view(pcm, 48)[::hop].astype(float)
        tone = np.abs(np.einsum("ij,j->i", windows, self.sync_basis))**2
        energy = np.einsum("ij,j->i", windows**2, self.sync_window)
        active = (energy > 400) & (2*tone > .82*energy*self.sync_window.sum())
        edges = np.flatnonzero(np.diff(np.r_[False, active, False]))
        starts, stops = edges[::2], edges[1::2]
        best = None
        for code, (name, _, period, width) in MODES.items():
            if self.rx_mode not in ("Auto", name):
                continue
            if name == "Scottie S2":
                # Fading can split a short 1200 Hz burst into several fragments.
                scottie = (energy > 400) & (2*tone > .75*energy*self.sync_window.sum())
                for gap in (1, 2):
                    bridged = scottie[:-gap-1] & scottie[gap+1:]
                    for offset in range(1, gap + 1):
                        scottie[offset:offset+len(bridged)] |= bridged
                transitions = np.flatnonzero(np.diff(np.r_[False, scottie, False]))
                on, off = transitions[::2], transitions[1::2]
                pulse = on[(off-on >= 2) & (off-on <= width+3.5)]
            else:
                pulse = starts[(stops-starts >= width-2.5) & (stops-starts <= width+3.5)]
            for start in pulse:
                errors = []
                for number in range(1, 6):
                    error = float(np.min(abs(pulse - start - number*period)))
                    if error > 3:
                        break
                    errors.append(error)
                # Compare the same audio against all eligible line periods.
                if len(errors) >= 3:
                    score = (len(errors), -sum(errors)/len(errors), -int(start))
                    if best is None or score > best[0]:
                        best = score, int(start*hop+24), code
        return None if best is None else best[1:]

    def header(self, pcm):
        # A VIS frame starts with two 1900 Hz leaders separated by a 1200 Hz break.
        hop = 60
        windows = np.lib.stride_tricks.sliding_window_view(pcm, 120)[::hop]
        power = np.abs(np.einsum("ij,kj->ik", windows, self.header_basis)) ** 2
        strongest = power.argmax(axis=1)
        quality = power.max(axis=1) > 1.7 * np.partition(power, -2, axis=1)[:, -2]
        tone = np.where(quality, strongest, -1)
        for start in range(max(0, self.header_scan - 182), len(tone) - 181):
            if (np.count_nonzero(tone[start+8:start+56] == 3) < 44
                    or tone[start+60] != 1
                    or np.count_nonzero(tone[start+67:start+118] == 3) < 47
                    or tone[start+124] != 1 or tone[start+178] != 1):
                continue
            bits = tone[start+130:start+177:6]
            if len(bits) != 8 or not np.isin(bits, (0, 2)).all():
                continue
            ones = bits == 0
            vis = sum(int(bit) << i for i, bit in enumerate(ones[:7]))
            if (sum(ones) % 2) == 0 and vis in MODES:
                return start*hop + samples(910), vis
        self.header_scan = len(tone)
        return None

    @staticmethod
    def channel(freq, start_ms, duration_ms):
        centers = (start_ms + (np.arange(320)+.5)*duration_ms/320)*RATE/1000
        values = np.interp(centers, np.arange(len(freq)), freq)
        return np.clip(np.rint((values-1500)*255/800),0,255).astype(np.uint8)

    def scan_line(self, freq, sync_end):
        if self.mode == "Scottie S2":
            origin = sync_end * 1000 / RATE
            scan = 88.064
            green = self.channel(freq, origin - 9 - 2*scan - 1.5, scan)
            blue = self.channel(freq, origin - 9 - scan, scan)
            red = self.channel(freq, origin + 1.5, scan)
            self.image[self.lines] = np.stack((red, green, blue), axis=-1)
            return
        freq = freq[sync_end:]
        if self.mode.startswith("Martin"):
            scan = 146.432 if self.mode == "Martin M1" else 73.216
            green, blue, red = [self.channel(freq, .572+i*(scan+.572), scan) for i in range(3)]
            self.image[self.lines] = np.stack((red,green,blue),axis=-1)
        else:
            y = self.channel(freq, 3, 88)
            chroma = self.channel(freq, 97, 44)
            index = self.lines
            self.image[index,:,0] = y
            self.image[index,:,1:] = 128
            if index % 2:
                self.image[index-1:index+1,:,1] = chroma
                self.image[index-1:index+1,:,2] = self.last_chroma
            else:
                self.last_chroma = chroma

    def feed(self, chunk):
        self.pending.extend(chunk)
        if self.immediate and self.confirmed_syncs < 4 and not self.finished:
            self.sync_history.extend(chunk)
            self.sync_probe -= len(chunk)
            if self.sync_probe <= 0:
                del self.sync_history[:-samples(2000)*2]
                pcm = np.frombuffer(bytes(self.sync_history),dtype="<i2")
                hit = self.line_sync(pcm)
                self.sync_probe = samples(150)*2
                if hit is not None:
                    self.pending = self.sync_history
                    self.sync_history = bytearray()
                    self.immediate = False
                    self.start(*hit, partial=True)
                    return
        if self.image is None and self.immediate:
            if self.rx_mode in ("Scottie S2", "Martin M2"):
                # These modes start partway through a frame only on periodic line sync.
                del self.pending[:-samples(2000)*2]
                return
            code = next(code for code, mode in MODES.items() if mode[0] == self.rx_mode)
            self.start(0, code, True)
        if self.image is None or self.finished:
            if len(self.pending) < self.search_at:
                return
            pcm = np.frombuffer(bytes(self.pending),dtype="<i2")
            hit = self.header(pcm)
            partial = False
            if hit is None and len(pcm) >= samples(1450):
                hit = self.line_sync(pcm)
                partial = hit is not None
            if hit is None:
                keep = samples(2000)*2
                if len(self.pending) > keep:
                    del self.pending[:-keep]
                    self.header_scan = 0
                self.search_at = len(self.pending) + samples(100)*2
                return
            start, code = hit
            self.immediate = False
            self.start(start, code, partial)
        while self.lines < self.total:
            expected = round(self.line_start)
            relock = self.mode in ("Scottie S2", "Martin M2")
            margin = 30 if relock and self.missed_sync else 12
            end = expected + samples(self.period + margin)
            if len(self.pending) < end*2:
                return
            begin = max(0,expected-samples(self.lookbehind))
            pcm = np.frombuffer(bytes(self.pending[begin*2:end*2]),dtype="<i2")
            freq = video_frequency(pcm)
            sync_end = expected-begin+samples(self.sync)
            # Re-anchor to the rising edge of each 1200 Hz line sync when present.
            low = np.convolve(freq < 1370,np.ones(samples(2)),mode="same") >= samples(2)*.75
            edges = np.flatnonzero(low[:-1]&~low[1:])+1
            nearby = edges[abs(edges-sync_end)<=samples(22 if margin == 30 else 7)]
            if margin == 30:
                nearby = [
                    edge for edge in nearby
                    if abs(edge - sync_end) <= samples(7) or edge >= 48 and abs(np.dot(pcm[edge-48:edge], self.sync_basis))**2 * 2
                    > .7 * np.dot(pcm[edge-48:edge].astype(float)**2, self.sync_window)
                    * self.sync_window.sum()
                ]
            if len(nearby):
                edge = int(min(nearby, key=lambda offset: abs(offset - sync_end)))
                self.line_start += edge-sync_end
                sync_end = edge
                self.confirmed_syncs += 1
            if (self.partial or relock) and not len(nearby) and (
                    not self.immediate or self.confirmed_syncs >= 4):
                self.missed_sync += 1
                limit = round(RELOCK_WINDOW_MS / self.period) if relock else 3
                if self.missed_sync >= limit or (relock and self.lines + self.missed_sync >= self.total):
                    self.partial = True
                    self.finished = True
                    return
                self.line_start += self.period * RATE / 1000
                continue
            gap = self.missed_sync if relock else 0
            if gap:
                self.partial = True
                # Preserve the row positions and fill only gaps followed by a valid sync.
                if self.lines:
                    self.image[self.lines:self.lines + gap] = self.image[self.lines - 1]
                self.lines += gap
            self.missed_sync = 0
            self.scan_line(freq, sync_end)
            self.lines += 1
            self.line_start += self.period * RATE / 1000
            discard = max(0, int(self.line_start)-samples(self.lookbehind + (25 if relock else 3)))
            if self.lines == self.total:
                self.finished = True
                discard = int(self.line_start)
            del self.pending[:discard*2]
            self.line_start -= discard

    def png(self):
        if self.image is None:
            return b""
        rows = self.image[:self.lines] if self.finished and self.partial else self.image
        image = Image.fromarray(rows)
        if self.mode == "Robot 36":
            image = Image.frombytes("YCbCr", image.size,rows.tobytes()).convert("RGB")
        with io.BytesIO() as data:
            image.save(data,format="PNG",compress_level=2)
            return data.getvalue()
