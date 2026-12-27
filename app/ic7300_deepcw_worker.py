"""DYE receive-only DeepCW Narrow process. Only stdin/stdout carry audio and results."""
import base64
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
import onnxruntime as ort

from ic7300_deepcw import FOLLOW_HZ
from ic7300_deepcw_ctc import PosteriorStitcher
from ic7300_deepcw_keying import KeyingCheck, level_features

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "ic7300_deepcw_narrow.onnx"
SHA256 = "fc80c4baec72d756af1dbce9b70357a731b0b1a6b8306815bcfc61b6403c46e5"
META = json.loads((ROOT / "ic7300_deepcw_narrow.onnx.json").read_text(encoding="utf-8"))
HANN = np.hanning(257)[:-1].astype(np.float32)
RATE = 3200
HISTORY = 6 * RATE
MAX_TEXT = 2048


def load_model():
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != SHA256:
        raise ValueError("DeepCW Narrow model checksum")
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    return ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])


def append_text(text, span):
    if not span or not span.text:
        return text
    return (text + (" " if text and span.prepend_space else "") + span.text)[-MAX_TEXT:]


class Lane:
    """One bounded CTC stream. Absolute frame indices survive ring-buffer rotation."""
    def __init__(self, hz):
        self.hz = hz
        self.end = self.last = 0
        self.samples = np.zeros(0, dtype=np.float32)
        self.stitcher = PosteriorStitcher(META)
        self.keying = KeyingCheck()
        self.text = self.preview = ""

    def push(self, spectrum, hz):
        # One-second blocks and integer frequencies give continuous phase at
        # each boundary. Move the AFC peak to 800 Hz and reject nearby lanes.
        shifted = np.zeros(1601, dtype=np.complex64)
        shifted[675:926] = spectrum[hz-125:hz+126]
        part = np.fft.irfft(shifted, n=RATE) * (RATE / 12000)
        self.keying.push(spectrum, hz)
        self.samples = np.concatenate((self.samples[-(HISTORY-RATE):], part.astype("f")))
        self.hz = hz
        self.end += RATE

    def decode(self, session, seconds):
        st = self.stitcher
        st.max_segment_samples = seconds * RATE
        start = st.window_start_frame(self.end)
        offset = start * st.hop_length - (self.end - self.samples.size)
        signal = self.samples[offset:]
        # Vectorized version of e04's q90-log1p frontend for Narrow.
        frames = np.lib.stride_tricks.sliding_window_view(
            np.pad(signal, 128, mode="reflect"), 256)[::48]
        mag = np.abs(np.fft.rfft(frames * HANN, axis=-1)[:, 63:66]).astype("f")
        mag = level_features(mag)
        k = math.floor(.9 * (mag.size - 1))
        noise = max(float(np.partition(mag.ravel(), k)[k]) / math.sqrt(2 * math.log(10)),
                    float(mag.max()) * .001, 1e-5)
        spec = np.log1p(mag / np.float32(noise))[None, None, :, :]
        scores = session.run(None, {"spectrogram": spec})[0][0]
        st.add_window(start, scores, False)
        fixed, pending = st.take(False)
        self.text = append_text(self.text, fixed)
        if fixed and fixed.text:
            self.keying.check(self.text, len(fixed.text) + int(bool(fixed.prepend_space)))
        # Revisions in the overlap are for display only, never for QRZ.
        self.preview = append_text(self.text, pending)
        self.last = self.end


class Receiver:
    def __init__(self):
        self.session = load_model()
        self.lanes = {}

    def block(self, pcm, tones, reset=False):
        begin = time.monotonic()
        if len(pcm) != 24000 or len(tones) > 4:
            raise ValueError("invalid input")
        if reset:
            self.lanes.clear()
        spectrum = np.fft.rfft(np.frombuffer(pcm, "<i2").astype("f") / 32768.)
        live = {}
        for channel, hz in tones:
            if channel not in range(5) or not 125 <= hz <= 3000:
                continue
            lane = self.lanes.get(channel)
            if lane is None or abs(lane.hz - hz) > FOLLOW_HZ:
                lane = Lane(hz)
            lane.push(spectrum, hz)
            live[channel] = lane
        self.lanes = live
        # No sample is skipped. Interleave inference in 3/4-channel Auto.
        due = sorted((a for a in live.values() if a.end >= 2 * RATE),
                     key=lambda a: a.end - a.last, reverse=True)
        for lane in due[:2]:
            lane.decode(self.session, 4 if len(live) > 2 else 6)
        return dict(ms=round(1000 * (time.monotonic() - begin)),
                    rows=[dict(channel=c, hz=a.hz, text=a.text, preview=a.preview,
                               verified=list(a.keying.verified),
                               frames=a.last // RATE) for c, a in live.items()])


def main():
    receiver = Receiver()
    for line in sys.stdin.buffer:
        job = json.loads(line)
        result = receiver.block(base64.b64decode(job["pcm"], validate=True),
                                job["tones"], job["reset"])
        print(json.dumps(result, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
