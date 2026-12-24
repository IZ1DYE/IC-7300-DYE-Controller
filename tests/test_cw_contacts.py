"""RX identity cards, with the controller's actual offline country table."""
from pathlib import Path
import runpy
import unittest

from test_cw_decoder import cw


class ContactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app = Path(__file__).resolve().parents[1] / "app"
        geography = runpy.run_path(str(app / "FT8-geografia.py"))["Geography"]
        cls.geo = geography(app / "FT8-geografia.zip", "")

    def lookup(self, call):
        self.geography, self.flags = self.geo, self.geo.flags
        return cw["station_country"](self, call)

    def test_sicily_uses_operating_prefix_and_keeps_region_with_italian_flag(self):
        raw = "IT9KQU DE E72U K "
        single = self.single(raw)
        self.assertEqual(single["kind"], "QSO")
        a, b = single["stations"]
        self.assertEqual((a["call"], a["country"], a["code"], a["flag"]),
                         ("IT9KQU", "Sicily", "it", self.geo.flags["it"]))
        self.assertEqual((b["call"], b["code"], b["flag"]), ("E72U", "ba", self.geo.flags["ba"]))
        self.assertNotEqual(a["flag"], b["flag"])
        self.assertEqual(self.lookup("IT9KQU/P"), self.lookup("IT9/IK0TUJ"))
        self.assertEqual(self.lookup("F/IT9KQU")[1], "fr")
        self.assertEqual(self.lookup("IZ1DYE")[:2], ("Italy", "it"))
        state = dict(mode="CW", transmitting=False, cwSkimmer=True,
                     cwSkimmerRows=[dict(transcript=raw, calls=["IT9KQU", "E72U"])])
        self.enrich(state)
        self.assertEqual(state["cwSkimmerRows"][0]["contacts"], single)

    def enrich(self, state):
        cw["cw_contacts_for_state"](state, self.lookup, {"DK1WI", "IK5LSR"})

    def single(self, raw, own=""):
        text, calls = cw["cw_parse_calls"](raw, own)
        state = dict(mode="CW", transmitting=False, callsign=own,
                     cwText=text, cwRecognizedCalls=calls)
        self.enrich(state)
        return state["cwContacts"]

    def test_cq_and_exact_ag_membership(self):
        info = self.single("CQ CQ DE DK1WI DK1WI K")
        self.assertEqual(info["kind"], "CQ")
        self.assertEqual(len(info["stations"]), 1)
        op = info["stations"][0]
        self.assertEqual((op["call"], op["qrz"], op["country"]), ("DK1WI", "DK1WI", "Germany"))
        self.assertTrue(op["flag"])
        self.assertTrue(op["eqsl"])
        op = self.single("CQ DE F/IK5LSR/P F/IK5LSR/P K")["stations"][0]
        self.assertEqual((op["call"], op["qrz"], op["country"]), ("F/IK5LSR/P", "IK5LSR", "France"))
        self.assertFalse(op["eqsl"])

    def test_exchange_ends_at_new_cq(self):
        qso = "IK5LSR DE IK0TUJKN 599 IK0TUJDE IK5LSR K"
        info = self.single(qso)
        self.assertEqual(info["kind"], "QSO")
        self.assertEqual([(x["call"], x["eqsl"]) for x in info["stations"]],
                         [("IK0TUJ", False), ("IK5LSR", True)])
        self.assertIsNone(self.single(qso + " CQ DE DK1WI"))
        self.assertEqual([x["call"] for x in self.single(qso + " CQ DE DK1WI DK1WI K")["stations"]],
                         ["DK1WI"])
        self.assertIsNone(self.single("CQ DE IZ1DYE IZ1DYE K", "iz1dye"))
        self.assertIsNone(self.single("DE SF2IC DF2IC PSE K"))

    def test_one_directed_exchange_is_enough_after_the_word_gap(self):
        for pair in ("IV3LDUDEF5OKB", "IV3LDUDE F5OKB", "IV3LDU DEF5OKB",
                     "IV3LDU DE F5OKB"):
            for gap in (" ", "=", " == TKS"):
                with self.subTest(pair=pair, gap=gap):
                    info = self.single("·R·RR " + pair + gap)
                    self.assertEqual(info["kind"], "QSO")
                    self.assertEqual([(s["call"], s["qrz"], s["country"]) for s in info["stations"]],
                                     [("IV3LDU", "IV3LDU", "Italy"), ("F5OKB", "F5OKB", "France")])
        self.assertEqual([s["call"] for s in self.single("IV3LDU DE F5OKB ", "iv3ldu")["stations"]],
                         ["F5OKB"])
        self.assertIsNone(self.single("IV3LDUDEF5OKB == TKS CQ DE F1ABC "))

    def test_incomplete_or_uncertain_pairs_do_not_trigger_qrz(self):
        for sample in ("IV3LDUDEF5O", "IV3LDU DE F5OK", "IV3LDU DE F5OKB",
                       "IV3LDU F5OKB ", "IV3LDU D· F5OKB ", "IV3LDU DE F5O·B ",
                       "IV3LDU DE F5 OKB ", "IV3LDU DE R5NN ", "CQ DE F5OKB "):
            self.assertIsNone(self.single(sample), sample)

    def test_latest_qso_replaces_previous_contact_without_mixing_ids(self):
        first = "IV3LDUDEF5OKB == TKS 73= IV3LDUDEF5 OKB · TUEE "
        for sample, expected in (
                (first + "HW?IZ3FJUDEF5OKBKN ", ["IZ3FJU", "F5OKB"]),
                ("·T E 8 F8BCU DE PA9J PA9J E AEE ", ["F8BCU", "PA9J"])):
            info = self.single(sample)
            self.assertEqual(info["kind"], "QSO")
            self.assertEqual([station["call"] for station in info["stations"]], expected)

    def test_skimmer_two_ids_on_one_channel_and_faded_repeat(self):
        sk = cw["CWSkimmer"](600, 1200, (578, 900))
        raw = "·R·RR IV3LDUDEF5OKB == TKS DR PA OL O F OR QSO == 73= IV3LDUDEF5 OKB · TUEE"
        sk.channels[578][0].text = raw
        sk.channels[900][0].text = "DE F5OKB "
        rows = sk.feed(b"")
        self.assertEqual(rows[0]["transcript"].count("IV3LDU DE F5OKB"), 2)
        self.assertEqual(rows[0]["rawText"], raw)
        self.assertEqual(rows[0]["calls"], ["IV3LDU", "F5OKB"])
        self.assertEqual(rows[1]["calls"], [])
        state = dict(mode="CW", transmitting=False, cwSkimmer=True, cwSkimmerRows=rows)
        self.enrich(state)
        a, b = [row["contacts"] for row in state["cwSkimmerRows"]]
        self.assertEqual(a, self.single(raw))
        self.assertIsNone(b)

    def test_skimmer_never_merges_channels_or_mutates_audio_rows(self):
        sk = cw["CWSkimmer"](600, 1200, (601, 850))
        sk.channels[601][0].text = "CQ DK1WI DK1WI K"
        sk.channels[850][0].text = "IK5LSR DE IK0TUJ K IK0TUJ DE IK5LSR KN"
        rows = sk.feed(b"")
        state = dict(mode="CWR", transmitting=False, cwSkimmer=True, cwSkimmerRows=rows,
                     cwText="CQ F1ABC F1ABC", cwRecognizedCalls=["F1ABC"])
        self.enrich(state)
        self.assertIsNone(state["cwContacts"])
        a, b = [row["contacts"] for row in state["cwSkimmerRows"]]
        self.assertEqual((a["kind"], b["kind"]), ("CQ", "QSO"))
        self.assertEqual([x["call"] for x in a["stations"]], ["DK1WI"])
        self.assertEqual({x["call"] for x in b["stations"]}, {"IK0TUJ", "IK5LSR"})
        self.assertNotIn("contacts", rows[0])
        self.assertNotIn("contacts", rows[1])
