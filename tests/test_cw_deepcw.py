"""Decoder integration tests, excluding device, network and transmitter I/O."""
import importlib.util
from pathlib import Path
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from test_cw_decoder import cw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import ic7300_deepcw as ai


class SidecarTests(unittest.TestCase):
    def setUp(self):
        self.s = dict(mode="CW", transmitting=False, hz=7033000, cwPitchHz=600,
                      cwAfc=True, cwAfcVfoHz=7033000, cwAfcDecodeHz=623, cwSkimmer=False,
                      cwClearRevision=0, cwText="STANDARD", cwContacts={"kind": "CQ"},
                      cwSkimmerRows=[], cwRecognizedCalls=["I0ABC"])
        self.bridge = ai.NeuralCW(SimpleNamespace(lock=threading.Lock(), state=self.s),
                                  cw["cw_parse_calls"])
        self.bridge.enable(True)

    def displayed(self):
        copy = dict(self.s)
        self.bridge.decorate(copy, cw["cw_contact_info"], lambda c: ("Italy","it",""), set())
        return copy

    def result(self, number, hz, text):
        display, calls = cw["cw_parse_calls"](text)
        return dict(channel=number, hz=hz, text=display, calls=calls, frames=3, preview=display+" K")

    def test_single_afc_and_classic_fallback(self):
        self.assertEqual(ai.tones(self.s), [(0,623)])
        self.bridge.result = ai.context(self.s), [self.result(0,623,"TEST")]
        self.assertEqual(self.displayed()["cwText"], "TEST K")
        self.assertIs(self.displayed()["cwContacts"], self.s["cwContacts"])
        self.assertEqual(self.s["cwText"], "STANDARD")
        self.s["cwAfcVfoHz"] -= 50
        self.assertEqual(ai.tones(self.s), [(0,600)])
        self.s.update(mode="CWR", cwAfcVfoHz=self.s["hz"])
        self.assertNotIn("cwAiActive", self.displayed())
        self.bridge.enable(False)
        self.assertFalse(self.s["cwAi"])
        self.assertEqual(self.displayed()["cwText"], "STANDARD")

    def test_skimmer_contacts_are_per_lane_and_snapshot_only(self):
        original = [dict(hz=622, channel=1), dict(hz=874,channel=2)]
        self.s.update(cwSkimmer=True,cwSkimmerRows=original)
        self.bridge.result = ai.context(self.s), [
            self.result(1,662,"IV3LDU DE F5OKB PSE"), self.result(2,874,"CQ DF2IC DF2IC")]
        rows = self.displayed()["cwSkimmerRows"]
        self.assertEqual([[p["call"] for p in r["contacts"]["stations"]] for r in rows],
                         [["IV3LDU","F5OKB"],["DF2IC"]])
        self.assertNotIn("transcript", original[0])
        self.assertEqual(self.s["cwAfcDecodeHz"], 623)
        original[0]["hz"] = 410
        self.assertNotIn("cwAiActive", self.displayed()["cwSkimmerRows"][0])
        self.s["cwClearRevision"] += 1
        self.assertFalse(any("cwAiActive" in r for r in self.displayed()["cwSkimmerRows"]))

    def test_rx_only_and_bounded_queue(self):
        for _ in range(6 * 50):
            self.bridge.feed(bytes(480))
        self.assertEqual(len(self.bridge.pending),6)
        self.assertEqual(self.s["cwAiDropped"],0)
        for _ in range((ai.START_BLOCKS - 6 + 1) * 50):
            self.bridge.feed(bytes(480))
        self.assertEqual(len(self.bridge.pending), ai.START_BLOCKS)
        self.assertEqual(self.s["cwAiDropped"],1)
        self.s["transmitting"] = True
        self.bridge.feed(bytes(480))
        self.assertFalse(self.bridge.pending or self.bridge.partial)
        with self.assertRaises(ValueError):
            self.bridge.enable(True)
        self.s.update(transmitting=False,controllerStandby=True)
        self.bridge.feed(bytes(480))
        self.assertIsNone(self.bridge.key)

    def test_inflight_result_does_not_cross_clear_or_vfo(self):
        self.bridge.result = ai.context(self.s), [self.result(0,623,"OV1CDX OV1CDX")]
        original = self.s["hz"]
        self.s["hz"] += 10
        self.assertNotIn("cwAiActive", self.displayed())
        self.s["hz"] = original
        self.s["cwClearRevision"] += 1
        self.assertNotIn("cwAiActive", self.displayed())
        self.bridge.reset()
        self.assertIsNone(self.bridge.result)

    def test_confirmed_cq_survives_noisy_restarts_without_reverting_to_classic(self):
        self.s.update(cwRecognizedCalls=["I3GYO"],
                      cwContacts=dict(kind="CQ", stations=[dict(call="I3GYO")]))
        for tail in ("R CQ FQ CQ DE IN3GXOSB3GYO",
                     "R CQ FQ CQ DE IN3GXOSB3GYO IN3B3 CQ CQ CQ DE3M YO IN3GTM GY",
                     "K CQ CQ DE I3GYO "):
            text = "O3RB O3RB K 73 CQ CQ DE IN3GYO IN3GYO IN3GYO " + tail
            row = self.result(0,623,text)
            row["verified"] = ["IN3GYO"]
            self.bridge.result = ai.context(self.s), [row]
            view = self.displayed()
            self.assertEqual(view["cwRecognizedCalls"], ["IN3GYO"])
            self.assertEqual(view["cwContacts"]["stations"][0]["qrz"], "IN3GYO")
            self.assertEqual(view["cwText"], text+" K")
            self.assertEqual(view["cwClassicText"], "STANDARD")
            self.assertEqual(self.s["cwRecognizedCalls"], ["I3GYO"])

    def test_cq_recovery_is_local_to_each_lane(self):
        original = [dict(hz=622,channel=1,calls=["I3GYO"],call="I3GYO"),
                    dict(hz=874,channel=2,calls=["D2ABC"],call="D2ABC")]
        self.s.update(cwSkimmer=True,cwSkimmerRows=original)
        first = self.result(1,622,"CQ DE IN3GYO IN3GYO IN3GYO R CQ DE IN3GXOSB3GYO")
        second = self.result(2,874,"CQ DL2ABC DL2ABC K CQ CQ DE D2ABC ")
        second["verified"] = ["DL2ABC"]
        self.bridge.result = ai.context(self.s), [first,second]
        rows = self.displayed()["cwSkimmerRows"]
        for row, name in zip(rows, ["IN3GYO","DL2ABC"]):
            self.assertEqual(row["calls"], [name])
            self.assertEqual(row["call"], name)
            self.assertEqual(row["contacts"]["stations"][0]["qrz"], name)
        self.assertEqual(original[0]["call"], "I3GYO")

    def test_cq_recovery_never_invents_or_latches_an_id(self):
        initial = "CQ DE IN3GYO IN3GYO IN3GYO K "
        for end, names in (("CQ DE I3GYO I3GYO K", ["I3GYO"]),
                           ("CQ DE F5OKB F5OKB K", ["F5OKB"]),
                           ("CQ IV3LDU DE F5OKB K", ["IV3LDU","F5OKB"])):
            self.bridge.result = ai.context(self.s), [self.result(0,623,initial+end)]
            self.assertEqual(self.displayed()["cwRecognizedCalls"],names)
        for text in (initial+"CQ DE W1XYZ K", initial+"CQ "+"TEST "*30,
                     "CQ DE IV3LDU DE F5OKB K CQ DE XX",
                     "CQ DE IN3GYO IN3GYO K CQ DE XX", "CQ DE I3GYO K"):
            self.bridge.result = ai.context(self.s), [self.result(0,623,text)]
            self.assertIs(self.displayed()["cwContacts"],self.s["cwContacts"])

    @unittest.skipUnless(importlib.util.find_spec("onnxruntime"), "requires ONNX Runtime")
    def test_transient_afc_shift_and_bounded_history(self):
        from ic7300_deepcw_worker import Receiver, RATE, HISTORY
        with patch("ic7300_deepcw_worker.load_model"), patch("ic7300_deepcw_worker.Lane.decode"):
            receiver = Receiver()
            for i, hz in enumerate([622,662,623] + [623]*25,1):
                receiver.block(bytes(ai.BLOCK), [(1,hz)])
                self.assertEqual(receiver.lanes[1].end, RATE*i)
                self.assertLessEqual(receiver.lanes[1].samples.size,HISTORY)
            receiver.block(bytes(ai.BLOCK), [(1,1000)])
            self.assertEqual(receiver.lanes[1].end, RATE)
            receiver.block(bytes(ai.BLOCK), [(1,1000)], reset=True)
            self.assertEqual(receiver.lanes[1].end, RATE)


if __name__ == "__main__":
    unittest.main()
