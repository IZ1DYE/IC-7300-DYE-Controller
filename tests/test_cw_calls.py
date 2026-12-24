"""Morse exchange parsing and independent CW streams."""
import unittest
from test_cw_decoder import cw, Decoder, chunks, tone


parse = cw["cw_parse_calls"]


class CallTests(unittest.TestCase):
    def test_return_exchange(self):
        raw = "IK5LSR DE IK0TUJKN R ·CHE ... V IK0TUJDE IK5LSR 0 LTO"
        display, calls = parse(raw)
        self.assertEqual(display, "IK5LSR DE IK0TUJ KN R ·CHE ... V IK0TUJ DE IK5LSR 0 LTO")
        self.assertEqual(calls, ["IK5LSR", "IK0TUJ"])
        self.assertEqual(parse(display), (display, calls))

    def test_prefix_and_trailing_k(self):
        self.assertEqual(parse("DEIK0TUJK IK0TUJKN"), ("DE IK0TUJ K IK0TUJ KN", ["IK0TUJ"]))
        self.assertEqual(parse("IK0TUJDEIK5LSRKN IK5LSRDEIK0TUJK"),
                         ("IK0TUJ DE IK5LSR KN IK5LSR DE IK0TUJ K", ["IK0TUJ", "IK5LSR"]))
        self.assertEqual(parse("DEDF2IC DF2ICK = K"), ("DE DF2IC DF2IC K = K", ["DF2IC"]))

    def test_real_suffixes_portable_and_own(self):
        text = "K1AK K1AK N2BKN N2BKN F3ADE F3ADE DE1ABC DE1ABC F/IK0TUJ/P F/IK0TUJ/P"
        self.assertEqual(parse(text, "k1ak"), (text, ["N2BKN","F3ADE","DE1ABC","F/IK0TUJ/P"]))
        self.assertEqual(parse("DEIZ1DYE IZ1DYEKN","iz1dye"), ("DE IZ1DYE IZ1DYE KN", []))

    def test_no_invented_confirmations(self):
        for text in ("IK0TUJKN", "IK0TUJDE IK5LSR", "IK0TUJ IK0T·UJ", "K KN DE",
                     "ES NQ CQ HG2NX I·E E A RQ EEG2DX EIG2DX K", "DE IK5LSR· DE IK5LXR"):
            self.assertEqual(parse(text)[1], [], text)
        self.assertEqual(parse("·DE SF2IC DF2IC PSE K ···DE DF·C ·· · DE DF2ICE DF2IC GSE M")[1], ["DF2IC"])

    def test_channel_isolation_and_raw_text(self):
        sk = cw["CWSkimmer"](600, 1200, (601, 850))
        first = sk.channels[601][0]
        second = sk.channels[850][0]
        first.text = "IK5LSR DE IK0TUJKN"
        second.text = "IK0TUJDE IK5LSR"
        self.assertTrue(all(not row["calls"] for row in sk.feed(b"")))
        first.text += " " + second.text
        a, b = sk.feed(b"")
        self.assertEqual(a["calls"], ["IK5LSR","IK0TUJ"])
        self.assertEqual(a["call"],"IK0TUJ")
        self.assertEqual(a["rawText"], first.text)
        self.assertEqual(a["text"], "IK5LSR DE IK0TUJ KN IK0TUJ DE IK5LSR")
        self.assertEqual(b["calls"], [])
        self.assertEqual(sk.feed(b"", "IK5LSR")[0]["calls"], ["IK0TUJ"])

    def test_pcm_on_single_and_skimmer(self):
        single = Decoder(601)
        sk = cw["CWSkimmer"](600, 1200, (601,))
        for chunk in chunks(tone("VVV CQ DE IK5LSR DE IK0TUJKN IK0TUJDE IK5LSR K", 601, 20)):
            single.feed(chunk)
            row, = sk.feed(chunk)
        self.assertEqual(single.readout()[1], ["IK5LSR", "IK0TUJ"])
        self.assertEqual(single.readout(), (row["text"], row["calls"]))
        self.assertIn("IK0TUJKN IK0TUJDE",row["rawText"])

    def test_independent_afc_and_off(self):
        sk = cw["CWSkimmer"](600, 1200, (1133,604))
        a = tone("VVV DE IK0TUJ IK0TUJ K", 1100)
        b = tone("VVV DE IK5LSR IK5LSR K", 606, 18)
        for part in chunks(a + b[:len(a)]):
            rows = sk.feed(part)
        self.assertEqual([(r["channel"], r["anchorHz"], r["hz"]) for r in rows],
                         [(1,1133,1100),(2,604,606)])
        self.assertIsNot(sk.channels[1133][0],sk.channels[604][0])
        self.assertEqual([r["hz"] for r in sk.feed(b"",afc=False)], [1133,604])
        for part in chunks(a):
            rows = sk.feed(part,afc=False)
        self.assertEqual([r["hz"] for r in rows], [1133,604])

    def test_audio_shift_requires_evidence(self):
        sk = cw["CWSkimmer"](600,1200,(1133,604))
        sk.follow_tuning(7034000,7034200,"USB")
        self.assertEqual(sk.shift,-200)
        # Silence, one transient and a far neighbour must not move either marker.
        silence = bytes(12000)
        for _ in range(4):
            rows = sk.feed(silence)
        self.assertEqual([r["hz"] for r in rows],[1133,604])
        for part in chunks(tone("VVV CQ DE W1AW K",770)):
            rows = sk.feed(part)
        self.assertEqual([r["hz"] for r in rows],[1133,604])
        a = tone("VVV CQ DE IZ1DYE K",987)
        b = tone("VVV CQ DE IZ1DYE K",405)
        for part in chunks(a+b):
            rows = sk.feed(part)
        self.assertLessEqual(abs(rows[0]["hz"]-987),2)
        self.assertLessEqual(abs(rows[1]["hz"]-405),2)
        self.assertEqual([r["hz"] for r in sk.feed(b"",afc=False)],[1133,604])
        sk.follow_tuning(7034000,7035000,"USB")
        self.assertEqual(sk.shift,0)
        sk.follow_tuning(7034000,7034200,"LSB")
        self.assertEqual(sk.shift,200)

    def test_strong_tone_recovery_and_neighbour_guard(self):
        sk = cw["CWSkimmer"](600,1200,(1100,392))
        def pair(high, low=393):
            for part in chunks(tone("VVVVV CQ DE W1AW K",high)+tone("VVVVV CQ DE W1AW K",low)):
                result = sk.feed(part)
            return [r["hz"] for r in result]
        for hz in (1031,1100,987):
            a,b = pair(hz)
            self.assertLessEqual(abs(a-hz),2)
            self.assertLessEqual(abs(b-393),2)
        sk = cw["CWSkimmer"](600,1200,(600,750))
        self.assertEqual(pair(750,750), [600,750])
        sk = cw["CWSkimmer"](600,1200,(600,1000))
        self.assertEqual(pair(600,710), [600,1000])

    def test_return_after_fading(self):
        display, calls = parse("NWIK5LSR DE IK0TUJ K IK0TUJ QSO DE IK5LSR FB")
        self.assertEqual(display, "NW IK5LSR DE IK0TUJ K IK0TUJ QSO DE IK5LSR FB")
        self.assertEqual(calls, ["IK5LSR", "IK0TUJ"])
        exchange = "DE IK0TUJRRQSL = I/M0KTZ DE IK 0 TUJKN"
        self.assertEqual(parse(exchange), ("DE IK0TUJ RRQSL = I/M0KTZ DE IK0TUJ KN", ["IK0TUJ"]))
        self.assertEqual(parse("IU7RAL DE IW5DUAKN"), ("IU7RAL DE IW5DUA KN", []))
        self.assertEqual(parse("DE IW5DUA IU7RAL DE IW5DUAKN")[1], ["IW5DUA"])

    def test_guard_doubtful_fragments(self):
        for text in ("DE IK 0 TUJKN", "IK0TUJ IK0 TUJ", "IK0TUJ DE IK 0 TU·KN",
                     "F/IK0TUJ/P DE IK 0 TUJKN", "IK0TUJ K DE IK 0 TUIKN",
                     "DF2IC DE DF 2 ICN", "DE IW5D·· OK DE IW5D·", "DE IW5D· IW5D"):
            self.assertEqual(parse(text)[1], [], text)
        self.assertEqual(parse("A1FFB DE A1FFB"), ("A1FFB DE A1FFB", ["A1FFB"]))

    def test_fades_at_two_speeds(self):
        import numpy as np
        sample_rate = cw["RATE"]
        sk = cw["CWSkimmer"](600,1200,(1100,400))
        a = tone("VVV CQ DE IW5DUA IW5DUA KN",1101,16)
        b = tone("VVV CQ DE IK0TUJ IK0TUJ K",401,28)
        a = np.pad(a,(0,max(0,len(b)-len(a))))
        b = np.pad(b,(0,max(0,len(a)-len(b))))
        t = np.arange(len(a))/sample_rate
        fade = .60 + .40*np.cos(2*np.pi*t/1.35)
        fade = np.maximum(.23,fade)
        mix = a*fade+b*np.roll(fade,int(.45*sample_rate))
        mix += np.random.default_rng(42).normal(0,14,len(a))
        for chunk in chunks(mix):
            one,two = sk.feed(chunk)
        self.assertEqual(one["calls"],["IW5DUA"],one)
        self.assertEqual(two["calls"],["IK0TUJ"],two)


if __name__ == "__main__":
    unittest.main()
