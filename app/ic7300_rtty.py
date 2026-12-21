"""Streaming ITA2 RTTY decoder for 12 kHz mono USB audio."""

import math
import struct

import numpy as np

MARK_HZ = 2125
SPACE_HZ = 2295
RTTY_PROFILES = {
    "45/170": (45.45, 170, 264),
    "50/170": (50, 170, 240),
    "50/450": (50, 450, 240),
    "75/170": (75, 170, 160),
    "75/850": (75, 850, 160),
}
AUTO_PROFILES = tuple(RTTY_PROFILES)
RTTY_MODES = ("RTTY", "RTTYR")

LETTERS = ("", "E", "\n", "A", " ", "S", "I", "U", "\r", "D", "R", "J", "N", "F", "C", "K",
           "T", "Z", "L", "W", "H", "Y", "P", "Q", "O", "B", "G", "", "M", "X", "V", "")
FIGURES = ("", "3", "\n", "-", " ", "'", "8", "7", "\r", "$", "4", "", ",", "!", ":", "(",
           "5", '"', ")", "2", "#", "6", "0", "1", "9", "?", "&", "", ".", "/", ";", "")


class RTTYDecoder:
    # 45.4545 baud gives 264 samples per bit. Decisions are made every 12
    # samples using a window of half a bit to avoid neighbouring transitions.
    hop = 12
    window = 132
    bit_ticks = 22
    afc_samples = 4096
    afc_window = np.hanning(afc_samples)
    offsets = np.arange(-100, 101, 2)
    search_bins = np.arange(1340, 2110)

    def __init__(self, reverse=False, afc=False, profile="45/170"):
        self.reverse = reverse
        self.pending = bytearray()
        self.text = ""
        self.figures = False
        self.mark_ticks = 0
        self.frame_tick = None
        self.value = 0
        self.afc = afc
        self.auto = profile == "AUTO"
        self.profile = "45/170" if self.auto else profile
        self.profile_ready = not self.auto
        self.candidate = None
        self.candidate_count = 0
        self.sample_clock = 0
        self.last_character = -120000
        self.afc_bins = {
            name: ((MARK_HZ + self.offsets) * 8192 / 12000,
                   (MARK_HZ + RTTY_PROFILES[name][1] + self.offsets) * 8192 / 12000)
            for name in (AUTO_PROFILES if self.auto else (self.profile,))
        }
        self.afc_audio = bytearray()
        self.offset = 0
        self.use_profile(self.profile)

    def set_offset(self, offset):
        self.offset = offset
        self.coefficients = tuple(2*math.cos(2*math.pi*(hz+offset)/12000) for hz in (MARK_HZ, self.space_hz))

    def use_profile(self, profile):
        self.profile = profile
        self.baud, self.shift, bit_samples = RTTY_PROFILES[profile]
        self.space_hz = MARK_HZ + self.shift
        self.bit_ticks = bit_samples / self.hop
        self.window = bit_samples // 2
        self.bit_centers = {round((index+.5)*self.bit_ticks): index for index in range(7)}
        self.frame_tick = None
        self.mark_ticks = 0
        self.figures = False
        self.text = ""
        self.set_offset(0)

    @staticmethod
    def modulation_score(samples, mark_hz, space_hz, baud):
        # Recover the two tone envelopes at 1 ms spacing. Two unrelated
        # carriers do not normally alternate on one ITA2 bit clock.
        width = 96
        frames = np.lib.stride_tricks.sliding_window_view(samples, width)[::12]
        window = np.hanning(width)
        t = np.arange(width) / 12000
        powers = []
        for hz in (mark_hz, space_hz):
            kernel = window * np.exp(-2j * np.pi * hz * t)
            powers.append(np.abs(np.sum(frames * kernel, axis=1)) ** 2)
        mark, space = powers
        total = mark + space
        useful = total > max(float(np.percentile(total, 80)) * .07, 1)
        if useful.sum() < 80:
            return None
        balance = (mark-space) / np.maximum(total, 1)
        strong_mark = useful & (balance > .45)
        strong_space = useful & (balance < -.45)
        if min(strong_mark.sum(), strong_space.sum()) < 12:
            return None
        correlation = np.corrcoef(mark[useful], space[useful])[0, 1]
        if not np.isfinite(correlation) or correlation > -.12:
            return None
        valid = np.flatnonzero(strong_mark | strong_space)
        flip = np.flatnonzero(np.diff(balance[valid] > 0) != 0)
        edges = (valid[flip] + valid[flip+1]) / 2
        intervals = np.diff(edges)
        if len(intervals) < 3:
            return None
        periods = intervals * baud / 1000
        residual = np.abs(periods - np.maximum(1, np.rint(periods)))
        error = float(np.median(residual))
        if error > .22 or np.mean(residual < .25) < .65:
            return None
        return error, -float(correlation)

    def track(self, pcm):
        self.afc_audio.extend(pcm)
        frame_bytes = self.afc_samples * 2
        while len(self.afc_audio) >= frame_bytes:
            samples = np.frombuffer(bytes(self.afc_audio[:frame_bytes]), dtype="<i2")
            del self.afc_audio[:frame_bytes]
            power = np.abs(np.fft.rfft(samples * self.afc_window, n=8192)) ** 2
            bins = self.search_bins
            floor = max(float(np.median(power[bins])), 1.0)
            candidates = {}
            pair_cache = {}
            for profile, tone_bins in self.afc_bins.items():
                baud, shift, _ = RTTY_PROFILES[profile]
                if shift not in pair_cache:
                    mark, space = (np.interp(positions, bins, power[bins]) for positions in tone_bins)
                    pair = np.minimum(mark, space)
                    peak = int(np.argmax(pair))
                    pair_cache[shift] = (pair[peak], max(mark[peak], space[peak]), int(self.offsets[peak]))
                strength, strongest, drift = pair_cache[shift]
                if strength <= 16*floor or strongest >= 30*strength:
                    continue
                evidence = self.modulation_score(samples, MARK_HZ+drift, MARK_HZ+shift+drift, baud) if self.auto else (0,1)
                if evidence is not None:
                    error, alternation = evidence
                    candidates[profile] = (error, alternation, strength, drift)

            # Preserve the decoded stream when a nearby signal appears.
            current = candidates.get(self.profile)
            if self.profile_ready and current is not None:
                self.candidate, self.candidate_count = None, 0
                if self.afc:
                    self.set_offset(round((self.offset + current[3])/2))
                continue
            if self.profile_ready and self.sample_clock-self.last_character < 4*12000:
                self.candidate, self.candidate_count = None, 0
                continue
            if not candidates:
                self.candidate, self.candidate_count = None, 0
                continue
            profile = min(candidates, key=lambda name: (candidates[name][0], -candidates[name][1], -candidates[name][2]))
            drift = candidates[profile][3]
            if profile != self.candidate:
                self.candidate, self.candidate_count = profile, 0
            self.candidate_count += 1
            if self.auto and self.candidate_count >= (7 if self.profile_ready else 3):
                previous_text = self.text
                self.use_profile(profile)
                self.text = previous_text
                self.profile_ready = True
                self.candidate, self.candidate_count = None, 0
                if self.afc:
                    self.set_offset(drift)

    def feed(self, pcm):
        self.sample_clock += len(pcm)//2
        if self.afc or self.auto:
            self.track(pcm)
        if not self.profile_ready:
            return self.text
        self.pending.extend(pcm)
        stride = self.hop * 2
        end = len(self.pending) - self.window * 2 + 1
        offset = 0
        for offset in range(0, end, stride):
            samples = struct.unpack_from(f"<{self.window}h", self.pending, offset)
            mark, space = (self.power(samples, coefficient) for coefficient in self.coefficients)
            strong, weak = max(mark, space), min(mark, space)
            # Require both a usable level and evidence of one dominant tone.
            energy = sum(sample * sample for sample in samples)
            symbol = None
            if strong > max(weak * 1.8, energy * 9, (self.window * 12) ** 2):
                symbol = (mark > space) != (self.reverse != (self.profile == "50/450"))
            self.tick(symbol)
        if end > 0:
            del self.pending[:offset + stride]
        return self.text

    @staticmethod
    def power(samples, coefficient):
        a = b = 0.0
        for sample in samples:
            a, b = sample + coefficient * a - b, a
        return a * a + b * b - coefficient * a * b

    def tick(self, symbol):
        if self.frame_tick is None:
            if symbol is False and self.mark_ticks >= 5:
                self.frame_tick = 0
                self.value = 0
            if symbol is True:
                self.mark_ticks = min(self.bit_ticks, self.mark_ticks + 1)
            elif symbol is None:
                self.mark_ticks = max(0, self.mark_ticks - 1)
            else:
                self.mark_ticks = 0
            return
        self.frame_tick += 1
        bit = self.bit_centers.get(self.frame_tick)
        if bit is None:
            return
        if symbol is None or (bit == 0 and symbol):
            self.frame_tick = None
        elif 1 <= bit <= 5:
            self.value |= int(symbol) << (bit - 1)
        elif bit == 6:
            self.frame_tick = None
            if symbol:
                self.mark_ticks = 1
                self.append(self.value)

    def append(self, value):
        if value in (27, 31):
            self.figures = value == 27
            return
        char = (FIGURES if self.figures else LETTERS)[value]
        if char and not char.isspace():
            self.last_character = self.sample_clock
        if char == "\r":
            char = "\n"
        if char == "\n" and self.text.endswith("\n"):
            return
        self.text = (self.text + char)[-700:]
