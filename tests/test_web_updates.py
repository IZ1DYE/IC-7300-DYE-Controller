"""Offline update tests. No radio, real accounts, sudo or network requests."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import ssl
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import ic7300_updates as updates
import ic7300_web_update as web
from ic7300_update_page import page

PEER = ("127.0.0.1", "https://localhost:8443")
TAG = "v8.8.8"
DIGEST = "b" * 64
APPROVAL = dict(current=updates.VERSION, version=TAG, sha256=DIGEST)


class BrowserTests(unittest.TestCase):
    def setUp(self):
        web.tickets.clear()
        web.attempts.clear()
        self.status = dict(connected=True, available=True, busy=False, staged=True, webAuthorizationAvailable=True,
                           rxReady=True, latest=TAG, current=updates.VERSION, sha256=DIGEST)
        self.calls = []

        def controller(action="", **data):
            self.calls.append((action, data))
            return (202 if action else 200), self.status

        for name, value in (("web_authorization_available", lambda: True), ("controller", controller)):
            p = patch.object(web, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(web, "authenticate", return_value=0)
        self.original_auth = web.authenticate
        self.authenticate = p.start()
        self.addCleanup(p.stop)

    def form(self):
        code, result = web.operate(dict(action="prepare", **APPROVAL), PEER)
        self.assertEqual(code, 200)
        return dict(action="install", ticket=result["ticket"], password="example")

    def test_reserved_socket_delivers_only_this_password(self):
        import socket
        import os
        if not hasattr(socket, "SO_PEERCRED"):
            # Windows checks the authorization API separately.
            with self.assertRaises(ValueError):
                web._socket_path("../untrusted")
            return
        with patch.object(web, "_run_helper", return_value=0) as helper:
            auth = self.original_auth
            job = "e" * 32
            if os.geteuid() == 0:
                with patch.object(web, "_same_user", return_value=True):
                    web.open_approval(APPROVAL, job)
                    self.assertEqual(auth(b"example", APPROVAL, job), 0)
            else:
                web.open_approval(APPROVAL, job)
                self.assertEqual(auth(b"example", APPROVAL, job), 0)
            helper.assert_called_once_with(b"example", APPROVAL, job)
            with self.assertRaises(OSError):
                auth(b"example", APPROVAL, job)

    def test_restricted_service_only_adds_updates(self):
        from ic7300_wifi import WifiPage
        for verb in ("GET", "POST"):
            handler = Mock()
            handler.server.qrz_only = True
            handler.path = "/updates.json"
            getattr(WifiPage, "do_" + verb)(handler)
            handler.update_panel.assert_called_once()
            handler.path = "/hotspot"
            getattr(WifiPage, "do_" + verb)(handler)
            handler.send_error.assert_called_once_with(404)
            handler.page.assert_not_called()

    def test_password_only_on_https(self):
        for lang in ("it", "en"):
            http = page(lang)
            self.assertNotIn('type="password"', http)
            self.assertIn('id="web"', http)
            self.assertIn(':8443/updates', http)
            self.assertIn('type="password"', page(lang, "nonce"))
            self.assertNotIn("[[", page(lang, "nonce"))

    def test_only_approved_target_and_no_secret_on_http(self):
        fields = self.form()
        code, result = web.operate(fields.copy(), PEER)
        self.assertEqual(code, 202)
        self.authenticate.assert_called_once_with(b"example", APPROVAL, result["job"])
        self.assertEqual(self.calls[-1], ("reserve-web", dict(job=result["job"], **APPROVAL)))
        self.assertNotIn("example", repr((self.calls, result, web.tickets)))
        self.assertEqual(web.operate(fields, PEER)[0], 409)
        self.assertEqual(self.authenticate.call_count, 1)

    def test_reject_stale_wrong_peer_and_changed_digest(self):
        with patch.object(web.time, "monotonic", return_value=1):
            expired = self.form()
        with patch.object(web.time, "monotonic", return_value=190):
            self.assertEqual(web.operate(expired, PEER)[0], 409)
        self.assertEqual(web.operate(self.form(), ("127.0.0.2", PEER[1]))[0], 409)
        changed = self.form()
        self.status["sha256"] = "e" * 64
        self.assertEqual(web.operate(changed, PEER)[0], 409)
        self.authenticate.assert_not_called()

    def test_reject_not_ready_tx_and_unsupported_actions(self):
        for field in ("webAuthorizationAvailable", "available", "connected", "staged", "rxReady", "busy"):
            self.status[field] = not self.status[field]
            self.assertEqual(web.operate(dict(action="prepare", **APPROVAL), PEER)[0], 409)
            self.status[field] = not self.status[field]
        for action in ("reserve-web", "release-web", "claim", "finish", "command", "rollback"):
            self.assertEqual(web.operate(dict(action=action), PEER)[0], 400)
        for action in ("check", "download", "authorize", "cancel-authorization"):
            self.assertEqual(web.operate(dict(action=action), PEER)[0], 202)
            self.assertEqual(web.operate(dict(action=action, password="example"), PEER)[0], 400)
        self.authenticate.assert_not_called()

    def test_bad_password_unlocks_and_rate_limits(self):
        self.authenticate.return_value = 3
        for _ in range(3):
            self.assertEqual(web.operate(self.form(), PEER), (403, {"error": "denied"}))
            self.assertEqual(self.calls[-1][0], "release-web")
        self.assertEqual(web.operate(dict(action="prepare", **APPROVAL), PEER)[0], 429)
        self.assertEqual(self.authenticate.call_count, 3)

    def test_no_multiline_or_empty_credentials(self):
        for bad in ("", "a\nb", "x\r", "\0", "y" * 513):
            fields = self.form()
            fields["password"] = bad
            self.assertEqual(web.operate(fields, PEER)[0], 400)
        self.authenticate.assert_not_called()

    def test_same_origin_and_tls_required(self):
        from email.message import Message
        for tls, origin, custom, status in (
                (False, PEER[1], "1", 403), (True, "https://unrelated.test:8443", "1", 403),
                (True, PEER[1], "0", 403), (True, PEER[1], "1", 202)):
            handler = Mock()
            handler.connection = Mock(spec=ssl.SSLSocket) if tls else object()
            handler.headers = Message()
            handler.command, handler.path = "POST", "/updates.json"
            handler.client_address = (PEER[0], 1234)
            handler.rfile = io.BytesIO(b'{"action":"check"}')
            for k, v in (("Origin", origin), ("Host", "localhost:8443"), ("Content-Type", "application/json"),
                         ("Content-Length", "18"), ("X-DYE-Update", custom)):
                handler.headers[k] = v
            web.handle(handler, {PEER[1]}, "it")
            handler.send_response.assert_called_once_with(status)


class UpdateTests(unittest.TestCase):
    def test_no_overlap_with_touch(self):
        service = updates.UpdateService()
        service.connected = service.staged = True
        service.info = dict(version=TAG, sha256=DIGEST, size=1)
        fields = dict(job="a"*32, **APPROVAL)
        with patch.object(updates, "web_job", return_value={}) as job, \
                patch.object(updates, "local_authorization_available", return_value=True), \
                patch.object(updates, "web_authorization_available", return_value=True):
            with self.assertRaises(ValueError):
                service.reserve_web(dict(fields, sha256="d"*64))
            service.reserve_web(fields)
            for fn in (service.request_authorization, lambda: service.start("download"), lambda: service.reserve_web(fields)):
                with self.assertRaises(ValueError):
                    fn()
            service.release_web("unrelated")
            self.assertTrue(service.status()["webBusy"])
            job.return_value = dict(job=fields["job"], phase="installing")
            self.assertTrue(service.status()["webBusy"])
            job.return_value["phase"] = "done"
            self.assertFalse(service.status()["busy"])
            service.request_authorization()
            with self.assertRaises(ValueError):
                service.reserve_web(fields)
            self.assertTrue(service.claim_authorization())

    def test_must_be_in_rx(self):
        s = SimpleNamespace(lock=updates.threading.Lock(), state={"transmitting": False},
                            transmitter=SimpleNamespace(enabled=False, lock=updates.threading.Lock()),
                            msk_tx=SimpleNamespace(armed=False, running=False))
        self.assertTrue(updates.rx_ready(s))
        for field in ("transmitting", "js8TxBusy", "antennaMeasuring", "js8TxArmed", "antennaComparing", "swrScan"):
            s.state[field] = {"running": True} if field == "swrScan" else True
            self.assertFalse(updates.rx_ready(s))
            s.state[field] = False
        for obj, attr in ((s.msk_tx, "armed"), (s.msk_tx, "running"), (s.transmitter, "enabled")):
            setattr(obj, attr, True)
            self.assertFalse(updates.rx_ready(s))
            setattr(obj, attr, False)
        with s.transmitter.lock:
            self.assertFalse(updates.rx_ready(s))

    def test_marine_blocks_update_until_stop(self):
        station = SimpleNamespace(lock=updates.threading.Lock(), state={"transmitting": False},
                                  transmitter=SimpleNamespace(enabled=False, lock=updates.threading.Lock()),
                                  msk_tx=SimpleNamespace(armed=False, running=False))
        for mode in ("NAVTEX", "DSC", "WXFAX"):
            with self.subTest(mode=mode):
                station.state["marineRx"] = {"mode": mode}
                self.assertFalse(updates.rx_ready(station))
                station.state["marineRx"] = None
                self.assertTrue(updates.rx_ready(station))

    def test_staged_file_integrity(self):
        good = b"installer"
        meta = dict(id=1, size=len(good), sha256=hashlib.sha256(good).hexdigest())
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "stage.run"
            with patch.object(updates, "open_api", return_value=io.BytesIO(good)):
                updates.stage_release(meta, dest)
            for bad in (b"tamper!!!", good+b"!", good[:-1]):
                with patch.object(updates, "open_api", return_value=io.BytesIO(bad)):
                    with self.assertRaises(ValueError):
                        updates.stage_release(meta, dest)
                self.assertEqual(dest.read_bytes(), good)
                self.assertFalse(dest.with_suffix(".part").exists())


class HelperTests(unittest.TestCase):
    def setUp(self):
        dummy = SimpleNamespace(getpwnam=lambda user: SimpleNamespace(pw_uid=1101))
        with patch.dict(sys.modules, {"pwd": dummy}):
            self.helper = runpy.run_path(str(ROOT / "system/ic7300-authorize-update"))["main"].__globals__
        self.args = [TAG, DIGEST, "c"*32]

    def test_denial_never_calls_sudo(self):
        sys_mock = SimpleNamespace(argv=["helper", "--web", *self.args],
                                   stdin=SimpleNamespace(buffer=io.BytesIO(b"example")))
        child = Mock()
        self.helper.update(sys=sys_mock, os=SimpleNamespace(geteuid=lambda: 1101),
                           valid_account=lambda password: False, subprocess=SimpleNamespace(run=child))
        with self.assertRaises(SystemExit) as exc:
            self.helper["main"]()
        self.assertEqual(exc.exception.code, 3)
        child.assert_not_called()

    def test_fixed_privileged_argv_and_detached_unit(self):
        child = Mock(return_value=SimpleNamespace(returncode=0))
        system = SimpleNamespace(argv=["helper", "--web", *self.args],
                                 stdin=SimpleNamespace(buffer=io.BytesIO(b"example")))
        self.helper.update(sys=system, os=SimpleNamespace(geteuid=lambda: 1101),
                           valid_account=lambda password: True, subprocess=SimpleNamespace(run=child, DEVNULL=-3))
        with self.assertRaises(SystemExit) as exc:
            self.helper["main"]()
        self.assertEqual(exc.exception.code, 0)
        self.assertEqual(child.call_args.args[0], ["/usr/bin/sudo", "-k", "-S", "-p", "", "--",
                                                 updates.WEB_HELPER, "--schedule", *self.args])
        self.assertEqual(child.call_args.kwargs["input"], b"example\n")
        self.helper.update(os=SimpleNamespace(geteuid=lambda: 0, environ={"SUDO_UID": "1101"}))
        system.argv[1] = "--schedule"
        self.helper["main"]()
        self.assertEqual(child.call_args.args[0][0], "/usr/bin/systemd-run")
        self.assertEqual(child.call_args.args[0][-5:], [updates.WEB_HELPER, "--apply-web", *self.args])
        self.assertNotIn("input", child.call_args.kwargs)
        child.reset_mock()
        system.argv[2] = "../../bad"
        with self.assertRaises(SystemExit):
            self.helper["main"]()
        child.assert_not_called()

    def test_web_job_records_failure(self):
        job = SimpleNamespace(argv=["helper", "--apply-web", *self.args])
        publish = Mock()
        self.helper.update(sys=job, os=SimpleNamespace(geteuid=lambda: 0), publish=publish,
                           install=Mock(side_effect=RuntimeError))
        with self.assertRaises(RuntimeError):
            self.helper["main"]()
        publish.assert_called_with("failed", *self.args)

    def test_refuse_newer_or_mismatched_asset_after_confirmation(self):
        h = self.helper
        asset = dict(name=h["ASSET"], size=12, digest="sha256:" + DIGEST)
        with patch.object(h["urllib"].request, "build_opener") as opener:
            for tag, digest in (("v9.0.0", "b"*64), (TAG, "d"*64)):
                body = json.dumps(dict(tag_name=tag, assets=[asset])).encode()
                opener.return_value.open.return_value = io.BytesIO(body)
                with self.assertRaisesRegex(SystemExit, "changed"):
                    h["install"]([TAG, digest, self.args[2]])


if __name__ == "__main__":
    unittest.main()
