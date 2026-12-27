"""RX-only regression tests for bounded DeepCW level and keying checks."""
import sys
import unittest
from pathlib import Path

import numpy as np
from test_cw_decoder import cw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import ic7300_deepcw as ai
import ic7300_deepcw_keying as key


def carrier(word, dot=12):
    pattern = "0000000" + "000".join(key.BITS[c] for c in word) + "0000000"
    dots = np.array([float(i) for i in pattern], dtype="f").repeat(dot)
    return np.r_[np.zeros(500), dots, np.zeros(620)].astype("f")


class KeyingTests(unittest.TestCase):
    def test_all_startup_windows_at_fractional_frame_steps(self):
        # 48 ms per dit gives 3.2 samples per third-dit at 200 Hz.
        rng = np.random.default_rng(116)
        for seconds in range(2, 15):
            with self.subTest(seconds=seconds):
                samples = rng.random(key.ENV_RATE * seconds)
                self.assertFalse(key.matches("F5OKB", samples))

    def test_closed_word_with_independent_keying(self):
        checker = key.KeyingCheck()
        checker.amplitude = carrier("IK0TUJ")
        checker.check("CQ IK0TUJ", 9)
        self.assertEqual(checker.verified, [])
        checker.check("CQ IK0TUJ K", 2)
        self.assertEqual(checker.verified, ["IK0TUJ"])
        self.assertFalse(key.matches("IK0TUD", checker.amplitude))
        self.assertEqual(cw["cw_parse_calls"]("CQ IK0TUJ K")[1], [])
        raw = dict(text="CQ IK0TUJ K", preview="CQ IK0TUJ K", verified=checker.verified)
        for own, expected in (("", ["IK0TUJ"]), ("ik0tuj", [])):
            row = raw.copy()
            ai.parse_result(row, own, cw["cw_parse_calls"])
            self.assertEqual(row["calls"], expected)
            self.assertEqual(row["text"], raw["text"])

    def test_no_guessing_from_noise_short_endings_or_nearby_tones(self):
        silent = np.zeros(2800, dtype="f")
        self.assertFalse(key.matches("IK0TUJ", silent))
        self.assertFalse(key.matches("DL1ABT", carrier("DL1ABB")))
        self.assertFalse(key.matches("DL1ABD", carrier("DL1ABB")))
        rng = np.random.default_rng(413)
        for _ in range(10):
            self.assertFalse(key.matches("IK0TUJ", rng.random(2800)))
        sample = np.sin(np.arange(12000) * (2*np.pi*650/12000))
        lane = key.KeyingCheck()
        for _ in range(20):
            lane.push(np.fft.rfft(sample), 650)
        self.assertEqual(lane.amplitude.size, 14*key.ENV_RATE)
        self.assertFalse(key.matches("IK0TUJ", lane.amplitude))
        self.assertAlmostEqual(float(np.max(key.envelope(np.fft.rfft(sample), 1050))),0,places=4)

    def test_cannot_inject_or_mix_calls(self):
        for text in ("CQ", "DL1ABB K", "DE IK0TUJ/P K", "DE IK0TUJK"):
            row = dict(text=text, preview=text+" IK0TUJ", verified=["IK0TUJ"])
            ai.parse_result(row, "", cw["cw_parse_calls"])
            self.assertEqual(row["calls"], [])
        other = key.KeyingCheck()
        other.amplitude = carrier("F5OKB")
        other.check("CQ IK0TUJ K", 11)
        self.assertFalse(other.verified)

    def test_gain_bounded_and_preserves_silence(self):
        for value in (0., .05):
            a = np.full((134, 3), value, dtype="f")
            np.testing.assert_array_equal(key.level_features(a), a)
        mag = np.random.default_rng(26).uniform(.05, 1, (401, 3)).astype("f")
        mag[::4] = .12
        changed = key.level_features(mag)
        self.assertTrue(np.all(np.isfinite(changed)) and np.min(changed) >= 0)
        self.assertLessEqual(np.max(changed), 1.5)
        self.assertEqual(changed.shape, mag.shape)


if __name__ == "__main__":
    unittest.main()
