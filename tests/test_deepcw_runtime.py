"""Runtime preparation, no network, hardware or privileged commands."""
import hashlib
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import ic7300_deepcw_runtime as rt
import ic7300_deepcw as ai
from ic7300_updates import rx_ready


def reply(data=b"deb", url="https://deb.debian.org/debian/x"):
    response = io.BytesIO(data)
    response.geturl = lambda: url
    return response


class Runtime(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.parent = home / ".local/share/ic7300"
        self.parent.mkdir(parents=True)
        self.legacy = self.parent / rt.LEGACY
        self.target = self.parent / rt.PRIVATE
        self.changes = [patch.object(rt.Path, "home", return_value=home),
                        patch.object(os, "geteuid", return_value=1000, create=True),
                        patch.object(rt, "PACKAGES", (("x", 3, hashlib.sha256(b"deb").hexdigest()),)),
                        patch.object(rt, "supported", return_value=True),
                        patch.object(rt, "works", return_value=False),
                        patch.object(rt, "urlopen", side_effect=lambda *a, **k: reply()),
                        patch.object(rt.subprocess, "run")]
        for item in self.changes:
            item.start()
            self.addCleanup(item.stop)

    def test_existing_or_system_no_download(self):
        self.legacy.mkdir()
        rt.works.side_effect = lambda path: path == self.legacy
        self.assertEqual(rt.prepare(), self.legacy)
        rt.works.side_effect = lambda path: path is None
        self.assertIsNone(rt.prepare())
        rt.urlopen.assert_not_called()
        rt.subprocess.run.assert_not_called()

    def test_unsupported_or_root_no_download(self):
        rt.supported.return_value = False
        with self.assertRaises(RuntimeError):
            rt.prepare()
        os.geteuid.return_value = 0
        with self.assertRaises(PermissionError):
            rt.prepare()
        rt.urlopen.assert_not_called()

    def test_refuse_truncated_corrupt_oversized_and_http_before_extraction(self):
        for response in (reply(b"de"), reply(b"BAD"), reply(b"deb!"), reply(url="http://example.org")):
            rt.urlopen.side_effect = [response]
            with self.assertRaises(ValueError):
                rt.install_private(self.parent)
        rt.subprocess.run.assert_not_called()
        self.assertFalse(any(self.parent.iterdir()))

    def test_import_failure_keeps_previous_install(self):
        self.target.mkdir()
        marker = self.target / "preserve"
        marker.touch()
        with self.assertRaises(RuntimeError):
            rt.install_private(self.parent)
        self.assertTrue(marker.exists())
        self.assertEqual(list(self.parent.iterdir()), [self.target])

    @unittest.skipUnless(sys.platform == "linux", "POSIX file lock")
    def test_offline_then_success_retry_and_no_repeat(self):
        self.legacy.mkdir()
        rt.urlopen.side_effect = [OSError("offline"), reply()]
        with self.assertRaises(OSError):
            rt.prepare()
        self.assertFalse(self.target.exists())
        def extract(cmd, **kwargs):
            self.assertEqual(cmd[:2], ["/usr/bin/dpkg-deb", "--extract"])
            self.assertEqual(Path(cmd[2]).read_bytes(), b"deb")
            (Path(cmd[3]) / "module").touch()
        rt.subprocess.run.side_effect = extract
        rt.works.side_effect = lambda path: path is not None and (path / "module").exists()
        self.assertEqual(rt.prepare(), self.target)
        self.assertTrue(self.legacy.is_dir())
        self.assertEqual(rt.prepare(), self.target)
        self.assertEqual(rt.urlopen.call_count, 2)
        rt.subprocess.run.assert_called_once()

    def test_only_worker_gets_private_environment(self):
        with patch.dict(os.environ, {"PYTHONPATH":"bad", "LD_LIBRARY_PATH":"bad", "USER_TOKEN":"bad"}):
            self.assertNotIn("LD_LIBRARY_PATH", rt.worker_env())
            self.assertNotIn("PYTHONPATH", rt.worker_env())
            env = rt.worker_env(self.legacy)
            self.assertNotIn("USER_TOKEN", env)
            self.assertIn(str(self.legacy), env["PYTHONPATH"])
            self.assertIn(str(self.legacy), env["LD_LIBRARY_PATH"])

    def test_no_update_during_marine(self):
        radio = SimpleNamespace(lock=threading.Lock(), state={"transmitting": False},
            transmitter=SimpleNamespace(enabled=False,lock=threading.Lock()),
            msk_tx=SimpleNamespace(running=False,armed=False))
        self.assertTrue(rx_ready(radio))
        radio.state["marineRx"] = {"mode": "WXFAX"}
        self.assertFalse(rx_ready(radio))
        if sys.platform == "linux":
            require = runpy.run_path(str(ROOT / "system/ic7300-update-files"))["require_rx"]
            with patch.dict(require.__globals__, {"state": lambda: radio.state}):
                with self.assertRaisesRegex(RuntimeError, "MARINE"):
                    require()

    def _one_job(self, setup):
        station = SimpleNamespace(lock=threading.Lock(), state=dict(mode="CW", transmitting=False,
                                  cwText="CQ DEMO", cwContacts={"stations":[{"call":"DEMO"}]}))
        bridge = ai.NeuralCW(station, Mock())
        bridge.enable(True)
        bridge.feed(bytes(ai.BLOCK))
        def prepare():
            self.assertFalse(station.lock.locked())
            self.assertEqual(station.state["cwAiStatus"],"preparing")
            return setup(bridge)
        with patch.object(rt, "prepare", side_effect=prepare), patch.object(ai, "start_process") as start:
            with patch.object(bridge.wake, "wait", side_effect=[True, StopIteration]):
                with self.assertRaises(StopIteration):
                    bridge.run()
            start.assert_not_called()
        self.assertFalse(station.state["cwAi"])
        self.assertEqual(station.state["cwText"], "CQ DEMO")
        self.assertEqual(station.state["cwContacts"]["stations"][0]["call"], "DEMO")
        return station.state["cwAiStatus"]

    def test_off_cancels_pending_job(self):
        self.assertEqual(self._one_job(lambda bridge: bridge.enable(False)), "off")

    def test_offline_falls_back_to_cw(self):
        def offline(bridge):
            raise OSError("offline")
        self.assertEqual(self._one_job(offline), "error")


if __name__ == "__main__":
    unittest.main()
