"""Signal checks for DeepCW. The network supplies the word, never a spot list."""
import re

import numpy as np


# A closed, standalone word only. Leave short/portable calls, partial words,
# single-element endings and ambiguous traffic suffixes to the repeat parser.
WORD = re.compile(r"(?<![\w/·])([A-Z]{1,2}[0-9]{1,2}[A-Z]{1,3})(?=[ \r\n=])")
MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", (
    ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. "
    "--.- .-. ... - ..- ...- .-- -..- -.-- --.. "
    "----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----."
).split()))
BITS = {c: "0".join("1" if p == "." else "111" for p in code)
        for c, code in MORSE.items()}
ENV_RATE = 200
OFFSETS = np.rint(np.fft.fftfreq(ENV_RATE, 1 / ENV_RATE)).astype(int)
WINDOW = np.exp(-.5 * (OFFSETS / 11.) ** 2).astype("f")


def level_features(mag):
    """Bounded local gain for fading signals, before the model's q90 scaling."""
    # Keep the original frontend on high-contrast signals and flat noise.
    peak = mag.max(axis=1)
    lo, hi = peak.size // 5, peak.size * 19 // 20
    limits = np.partition(peak, (lo, hi))
    if not .05 * limits[hi] < limits[lo] < .40 * limits[hi]:
        return mag
    # 33 frames at 15 ms per frame. Estimate the local noise and upper
    # envelope per lane. Cap gain at 10x to avoid lifting deep fades.
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(peak, 16, mode="edge"), 33)
    q = np.partition(windows, (8, 30), axis=1)
    low, high = q[:, 8:9], q[:, 30:31]
    scale = np.maximum(np.maximum(high, 2 * low), max(1e-5, .1 * peak.max()))
    return np.clip((mag - low) / scale, 0., 1.5)


def envelope(spectrum, hz):
    """One second of narrowband carrier amplitude at 5 ms resolution."""
    return np.abs(np.fft.ifft(spectrum[hz + OFFSETS] * WINDOW)).astype("f")


def matches(word, signal):
    """Check a neural hypothesis against key-down, key-up and word gaps.

    Locate its speed and phase globally, then tolerate small timing errors
    inside each character. Do not repair letters or borrow another lane.
    """
    if (len(word) < 5 or len(MORSE[word[-1]]) < 2 or word.endswith(("KN", "DE"))
            or len(signal) < 2 * ENV_RATE or not signal.any()):
        return False
    letters = [BITS[c] for c in word]
    key = "0000" + "000".join(letters) + "0000"
    template = np.array([float(i) for i in key], dtype="f")
    template = np.repeat(template - template.mean(), 3)
    # Interpolate a one-second 90th percentile reference every 100 ms.
    blocks = np.lib.stride_tricks.sliding_window_view(np.pad(signal, 100, mode="edge"), 201)[::20]
    high = np.partition(blocks, 180)[:, 180]
    gain = np.interp(np.arange(signal.size), np.arange(high.size) * 20, high)
    level = np.clip(signal / np.maximum(gain, max(1e-10, .12 * high.max())), .1, 1.).astype("f")
    best = 0.
    for ms in range(28, 124, 2):  # approximately 10 to 43 WPM
        step = ms * ENV_RATE / 1000.
        # Generate the three samples per dit with integer tick positions.
        # Floating arange could round the last tick up to len(level) on
        # 6 s and 12 s buffers (e.g. at 25 WPM), terminating the worker.
        ticks = np.arange(0, level.size * 3000, ms * ENV_RATE, dtype=np.int32)
        samples = level[ticks // 3000]
        if samples.size < template.size:
            break
        score = np.correlate(samples, template)
        pos = score.argmax()
        if score[pos] > best:
            best, dot = score[pos], step
            start = ((pos - .5) / 3 + 4) * dot
    if best < .44 * template[template > 0].sum():
        return False
    # Ignore any stale match at the beginning of the history.
    age = len(level) - start - (len(key) - 8) * dot
    if not 3 * dot <= age <= 7 * ENV_RATE:
        return False
    shifts = np.arange(-round(dot * .66), round(dot * .66) + 1)[:, None]
    for i, marks in enumerate(letters):
        on = np.array([b == "1" for b in "00" + marks + "00"])
        centers = start + (np.arange(on.size) - 1.5) * dot
        indices = np.rint(centers + shifts).astype(int)
        if indices.min() < 0 or indices.max() >= len(level):
            return False
        chunks = level[indices]
        contrast = chunks[:, on].mean(axis=1) - chunks[:, ~on].mean(axis=1)
        j = contrast.argmax()
        edge = i in (0, len(letters) - 1)
        if (contrast[j] < (.5 if edge else .30)
                or chunks[j, on].min() - chunks[j, ~on].mean() < (.2 if edge else .10)
                or chunks[j, ~on].max() > .58):
            return False
        if edge:
            anchor = indices[j, 2 if not i else -3]
            gap = np.rint(anchor + (-1 if not i else 1) * dot * np.arange(1, 5)).astype(int)
            if gap.min() < 0 or gap.max() >= len(level) or level[gap].mean() > .28:
                return False
        start += (len(marks) + 3) * dot
    return True


class KeyingCheck:
    """Bounded per-lane history. Only inspect new, committed word endings."""
    def __init__(self):
        self.amplitude = np.empty(0, "f")
        self.verified = []

    def push(self, spectrum, hz):
        self.amplitude = np.concatenate((self.amplitude[-13 * ENV_RATE:], envelope(spectrum, hz)))

    def check(self, text, added):
        if not added:
            return
        for match in WORD.finditer(text, max(0, len(text) - added - 8)):
            name = match[1]
            if match.end() >= len(text) - added and matches(name, self.amplitude):
                if name not in self.verified:
                    self.verified = (self.verified + [name])[-8:]
