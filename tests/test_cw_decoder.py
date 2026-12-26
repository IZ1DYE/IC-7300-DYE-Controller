"""RX-only regression tests for the CW detectors, with no station or device access."""
import ast
import collections
from pathlib import Path
import re
import statistics
import unittest

import numpy as np


def load_cw():
    """Load just DSP code; the dashboard imports Raspberry Pi device drivers."""
    path = Path(__file__).resolve().parents[1] / "app" / "ic7300-web.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in (
                "RATE", "LIVE_AUDIO_BYTES"):
            nodes.append(node)
        if getattr(node, "name", "") in ("CWDecoder", "CWSkimmer", "cw_parse_calls", "cw_recognized_calls",
                                         "cw_contact_info", "cw_contacts_for_state"):
            nodes.append(node)
        if isinstance(node, ast.ClassDef) and node.name == "Station":
            peak = next(m for m in node.body if getattr(m, "name", "") == "rbn_cw_peak_samples")
            peak.decorator_list.clear()
            nodes.append(peak)
            nodes.append(next(m for m in node.body if getattr(m, "name", "") == "station_country"))
    scope = dict(np=np, collections=collections, statistics=statistics, re=re)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)
    return scope


cw = load_cw()
RATE = cw["RATE"]
CHUNK = cw["LIVE_AUDIO_BYTES"]
Decoder = cw["CWDecoder"]


def tone(text, pitch, wpm=22, char_units=3, word_units=7):
    symbols = {char: code for code, char in Decoder.alphabet.items()}
    dot = round(RATE * 1.2 / wpm)
    parts = [np.zeros(RATE)]
    for char in text:
        if char == " ":
            parts.append(np.zeros(round(dot * (word_units - char_units))))
            continue
        for bit in symbols[char]:
            parts.extend((np.ones(dot * (3 if bit == "-" else 1)), np.zeros(dot)))
        parts.append(np.zeros(round(dot * (char_units - 1))))
    parts.append(np.zeros(RATE))
    envelope = np.concatenate(parts)
    ramp = np.hanning(round(RATE * .005))
    envelope = np.convolve(envelope, ramp / ramp.sum(), mode="same")
    return 1200 * envelope * np.sin(2 * np.pi * pitch * np.arange(len(envelope)) / RATE)


def chunks(signal):
    pcm = np.rint(signal).astype("<i2").tobytes()
    for i in range(0, len(pcm), CHUNK):
        yield pcm[i:i+CHUNK]


class CWTests(unittest.TestCase):
    def test_afc_covers_the_filter_without_locking_on_its_boundary(self):
        samples = np.arange(2 * RATE) / RATE
        peak = cw["rbn_cw_peak_samples"]
        for hz in (410, 460, 510, 801):
            signal = 1200 * np.sin(2 * np.pi * hz * samples)
            self.assertAlmostEqual(peak(signal, 600, 500), hz, delta=1)
        for hz in (333, 868):
            self.assertIsNone(peak(1200 * np.sin(2 * np.pi * hz * samples), 600, 500))
        self.assertIsNone(peak(np.zeros_like(samples), 600, 500))

    def test_two_transcripts_with_different_character_spacing(self):
        # Same passband, one tightly keyed station and one with stretched gaps.
        a = "CQ DE F1ABC F1ABC K = RST 599 NAME LEO QTH ROMA = TNX 73"
        b = "VVV TEST DE W1AW W1AW K = RST 579 QTH BOSTON"
        x = tone("VVVV " + a, 1140, 20, char_units=2.1, word_units=5.8)
        y = tone(b, 405, 16, char_units=4.2, word_units=8.5)
        n = max(len(x), len(y))
        signal = np.pad(x, (0,n-len(x))) + np.pad(y, (0,n-len(y)))
        signal += np.random.default_rng(42).normal(0,40,n)
        sk = cw["CWSkimmer"](600,1200,(1140,405))
        for part in chunks(signal):
            first, second = sk.feed(part)
        self.assertIn(a, first["transcript"])
        self.assertIn(b[4:], second["transcript"])
        self.assertEqual((first["calls"],second["calls"]), (["F1ABC"],["W1AW"]))

    def test_transcript_keeps_text_after_calls_and_preserves_short_field(self):
        message = "DE K1ABC K1ABC " + "RST 599 QTH ROMA = " * 5 + "TNX 73"
        sk = cw["CWSkimmer"](600,1200,(600,))
        for part in chunks(tone("VVV " + message, 600, 20)):
            row, = sk.feed(part)
        self.assertIn(message, row["transcript"])
        self.assertEqual("K1ABC", row["call"])
        self.assertEqual(row["text"], row["transcript"][-80:])

    def test_single_matches_manually_selected_channel_with_interference(self):
        main = tone("CQ DE IZ1DYE IZ1DYE K", 600)
        other = tone("VVV TEST DE W1AW W1AW K " * 2, 680, 20)
        samples = main + other[:len(main)] + np.random.default_rng(42).normal(0, 130, len(main))
        single = Decoder(600)
        skimmer = cw["CWSkimmer"](600, 500, (600,))
        for chunk in chunks(samples):
            text = single.feed(chunk)
            row, = skimmer.feed(chunk)
            self.assertEqual((text[-80:], single.wpm), (row["text"], row["wpm"]))
        self.assertIn("IZ1DYE IZ1DYE", text)
        self.assertEqual("IZ1DYE", row["call"])

    def test_afc_updates_filter_without_losing_an_element(self):
        d = Decoder(600)
        for chunk in chunks(tone("VVV CQ DE IZ1DYE IZ1DYE K", 600)):
            d.feed(chunk)
            if d.key and d.symbols and d.text and d.speed:
                break
        self.assertTrue(d.key and d.symbols and d.text and d.speed)
        previous = (d.text, d.key, d.run, d.symbols, d.wpm, d.levels, tuple(d.envelope))
        d.set_pitch(612)
        self.assertEqual(previous, (d.text, d.key, d.run, d.symbols, d.wpm, d.levels, tuple(d.envelope)))
        np.testing.assert_allclose(d.envelope_bank, Decoder(612).envelope_bank)
        self.assertFalse(np.allclose(d.envelope_bank, Decoder(600).envelope_bank))

    def test_acquire_new_tone_and_keep_completed_text(self):
        d = Decoder(600)
        for chunk in chunks(tone("CQ DE IZ1DYE K", 600)):
            d.feed(chunk)
        first = d.text
        self.assertIn("IZ1DYE", first)
        target = tone("CQ DE DF2IC DF2IC K", 713)
        peak = cw["rbn_cw_peak_samples"](target[RATE:RATE*5//2], 600)
        self.assertAlmostEqual(peak, 713, delta=2)
        d.set_pitch(peak)
        self.assertFalse(d.key or d.symbols or d.envelope or d.detected)
        for chunk in chunks(target):
            d.feed(chunk)
        self.assertTrue(d.text.startswith(first))
        self.assertIn("DF2IC DF2IC", d.text)
        self.assertIn("DF2IC", cw["cw_recognized_calls"](d.text))

    def test_two_simultaneous_exchanges(self):
        """Two independent QSOs in one audio stream, no profile requests."""
        messages = [
            "Q2DEMO DE Q1DEMO GM THEO UR RST 599 K Q1DEMO DE Q2DEMO R TNX LINA UR 579 K",
            "Q4DEMO DE Q3DEMO HI NORA UR RST 579 K Q3DEMO DE Q4DEMO R TNX MILO UR 599 K",
        ]
        first = tone("VVV VVV " + messages[0], 600, 20)
        second = tone("VVV VVV " + messages[1], 1100, 24)
        length = max(len(first), len(second))
        mix = np.pad(first, (0, length - len(first))) + 0.84 * np.pad(second, (length - len(second), 0))
        mix += np.random.default_rng(20261224).normal(0, 100, length)
        skimmer = cw["CWSkimmer"](600, 1800, (600, 1100))
        for chunk in chunks(mix):
            rows = skimmer.feed(chunk)
        state = dict(mode="CW", transmitting=False, cwSkimmer=True, cwSkimmerRows=rows)
        cw["cw_contacts_for_state"](state, lambda call: ("", "", ""), set())
        decoded = state["cwSkimmerRows"]
        self.assertEqual([(r["channel"], r["hz"]) for r in decoded], [(1, 600), (2, 1100)])
        for row, text, pair in zip(decoded, messages, [("Q1DEMO", "Q2DEMO"), ("Q3DEMO", "Q4DEMO")]):
            self.assertIn(text, row["transcript"])
            self.assertEqual(row["contacts"]["kind"], "QSO")
            self.assertEqual(tuple(s["call"] for s in row["contacts"]["stations"]), pair)

    def test_manual_retune_preserves_each_exchange_and_clear_keeps_markers(self):
        old = cw["CWSkimmer"](600, 1800, (1100, 600))
        old.channels[1100][0].text = "IV3LDU DE F5OKB "
        old.channels[600][0].text = "IK5LSR DE IK0TUJ "
        before = old.feed(bytes(CHUNK))
        new = cw["CWSkimmer"](600, 1800, (450, 900))
        new.resume(old, 3555064, 3555001, "USB")
        after = new.feed(bytes(CHUNK))
        for rows in (before, after):
            state = dict(mode="CW", transmitting=False, cwSkimmer=True, cwSkimmerRows=rows)
            cw["cw_contacts_for_state"](state, lambda call: ("", "", ""), set())
            self.assertEqual([[p["call"] for p in row["contacts"]["stations"]]
                              for row in state["cwSkimmerRows"]],
                             [["IV3LDU","F5OKB"], ["IK5LSR","IK0TUJ"]])
        self.assertEqual([r["transcript"] for r in before], [r["transcript"] for r in after])
        new.clear_text()
        rows = new.feed(bytes(CHUNK))
        self.assertEqual([(r["channel"], r["hz"]) for r in rows], [(1,450),(2,900)])
        self.assertFalse(any(r["calls"] or r["transcript"] or r["rawText"] for r in rows))
        self.assertFalse(new.held_rows(rows))

    def test_auto_reacquisition_does_not_transfer_another_stations_calls(self):
        for side, expected in (("USB", 500), ("LSB", 700)):
            old = cw["CWSkimmer"](600, 1800)
            old.history = {1:(600, "IV3LDU DE F5OKB "), 2:(1100, "IK5LSR DE IK0TUJ ")}
            new = cw["CWSkimmer"](600, 1800)
            new.resume(old, 7030000, 7030100, side)
            self.assertFalse(new.feed(bytes(CHUNK)))
            held = new.held_rows([])
            self.assertEqual([r["channel"] for r in held], [1,2])
            self.assertTrue(all("hz" not in row for row in held))
            other = Decoder(850)
            new.assign_channel(other)
            self.assertFalse(other.text)
            self.assertEqual(other.channel, 3)
            for part in chunks(tone("VVV TEST", expected)):
                rows = new.feed(part)
            self.assertEqual(rows[0]["channel"], 1)
            self.assertIn("IV3LDU DE F5OKB", rows[0]["transcript"])
            self.assertNotIn("IK5LSR", rows[0]["transcript"])
            self.assertEqual([r["channel"] for r in new.held_rows(rows)], [2])
            new.clear_text()
            self.assertFalse(new.held_rows([]))

    def test_noise_and_silence(self):
        d = Decoder()
        for chunk in chunks(np.r_[np.zeros(RATE), np.random.default_rng(3).normal(0, 200, RATE*5)]):
            d.feed(chunk)
        self.assertFalse(d.text)


if __name__ == "__main__":
    unittest.main()
