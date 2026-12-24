"""Exercise the HTTPS QRZ settings route without a network or a radio."""
from email.message import Message
from io import BytesIO
import json
import os
from pathlib import Path
import ssl
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "app")] + sys.path):
    import ic7300_qrz_panel as panel
    import ic7300_qrz_xml as qr
    import ic7300_wifi as wifi


HOST = "localhost:8443"
BASE = "https://" + HOST
NEW = {"username": "unit-call", "password": "unit-password"}
SESSION = b"<QRZDatabase><Session><Key>mock-session</Key></Session></QRZDatabase>"


class PanelTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "qrz-xml.json"
        for target in (patch.object(qr, "CONFIG", self.file),
                       patch.object(wifi, "local_origins", return_value={BASE}),
                       patch.object(wifi, "current_language", return_value="it")):
            target.start()
            self.addCleanup(target.stop)
        net = patch.object(qr, "https", return_value=SESSION)
        self.xml = net.start()
        self.addCleanup(net.stop)

    def visit(self, payload=None, *, secure=True, host=HOST, origin=BASE, mime="application/json",
              flag="1", extra=()):
        request = object.__new__(wifi.WifiPage)
        request.connection = Mock(spec=ssl.SSLSocket) if secure else object()
        request.headers = Message()
        request.headers["Host"] = host
        request.path = "/qrz"
        request.wfile = BytesIO()
        request.send_response, request.send_header, request.end_headers = Mock(), Mock(), Mock()
        if payload is None:
            request.command = "GET"
            request.do_GET()
        else:
            request.command = "POST"
            body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            request.rfile = BytesIO(body)
            request.headers["Content-Length"] = str(len(body))
            request.headers["Content-Type"] = mime
            request.headers["X-DYE-QRZ"] = flag
            request.headers["Origin"] = origin
            for key, value in extra:
                request.headers[key] = value
            request.do_POST()
        text = request.wfile.getvalue().decode()
        headers = dict(c.args for c in request.send_header.call_args_list)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for secret in (*NEW.values(), "mock-session", "secret-error"):
            self.assertNotIn(secret, text + repr(headers))
        code = request.send_response.call_args.args[0]
        if headers["Content-Type"].startswith("application/json"):
            return code, json.loads(text)["result"]
        return code, text

    def test_check_does_not_save_even_with_limited_access(self):
        self.xml.return_value = SESSION.replace(b"</Session>", b"<SubExp>non-subscriber</SubExp></Session>")
        self.assertEqual(self.visit(dict(NEW, action="check")), (200, "checkedLimited"))
        self.assertFalse(self.file.exists())
        self.assertEqual(self.visit(dict(NEW, action="save")), (200, "savedLimited"))
        self.assertEqual(qr.read_config(self.file), NEW)
        if os.name == "posix":
            self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)

    def test_save_reload_and_remove_without_restarting_directory(self):
        directory = qr.Directory(self.file)
        directory.refresh(1)
        self.assertEqual(directory.status, "off")
        self.assertIn('data-state="off"', self.visit()[1])
        self.assertEqual(self.visit(dict(NEW, action="save")), (200, "saved"))
        directory.refresh(5)
        self.assertEqual(directory.status, "ready")
        self.assertIn('data-state="enabled"', self.visit()[1])
        self.assertEqual(self.visit({"action": "disable", "previous": NEW["password"]}), (200, "removed"))
        directory.refresh(9)
        self.assertEqual(directory.status, "off")
        self.assertIsNone(directory.client)
        self.assertFalse(self.file.exists())

    def test_failure_does_not_replace_existing_config(self):
        qr.save_config(self.file, NEW)
        replace = dict(NEW, action="save", password="candidate", previous=NEW["password"])
        self.xml.return_value = b"<QRZDatabase><Session><Error>secret-error</Error></Session></QRZDatabase>"
        self.assertEqual(self.visit(replace), (422, "login"))
        self.xml.side_effect = TimeoutError("secret-error")
        self.assertEqual(self.visit(replace), (502, "offline"))
        self.assertEqual(qr.read_config(self.file), NEW)

    def test_current_password_required_before_replacing_or_disabling(self):
        qr.save_config(self.file, NEW)
        for action in ("disable", "save"):
            for value in ("", "wrong"):
                self.assertEqual(self.visit(dict(NEW, action=action, previous=value)), (403, "previous"))
        self.xml.assert_not_called()
        self.assertEqual(qr.read_config(self.file), NEW)
        self.assertEqual(self.visit(dict(NEW, action="save", previous=NEW["password"], password="new")),
                         (200, "saved"))
        self.assertEqual(qr.read_config(self.file)["password"], "new")

    def test_wrong_protocol_or_origin_never_reaches_qrz(self):
        for args in ({"secure": False}, {"host": "other.invalid"}, {"origin": "http://localhost:8080"},
                     {"origin": ""}, {"mime": "text/plain"}, {"flag": ""}, {"extra": [("Host", HOST)]}):
            self.assertEqual(self.visit(dict(NEW, action="save"), **args), (403, "origin"))
        self.assertEqual(self.visit(secure=False), (403, "origin"))
        self.xml.assert_not_called()

    def test_invalid_input_rejected_without_lookup(self):
        for invalid in (b"", b"\xff", b"{", b" " * 4097, [], {"action": "save"},
                        dict(NEW, action="other"), dict(NEW, action="save", password=5),
                        dict(NEW, action="save", password="\0"), dict(NEW, action="save", username="a" * 81),
                        dict(NEW, action="check", extra="ignored")):
            self.assertEqual(self.visit(invalid), (400, "invalid"))
        self.assertEqual(self.visit(NEW, extra=[("Transfer-Encoding", "chunked")]), (400, "invalid"))
        self.assertFalse(self.file.exists())
        self.xml.assert_not_called()

    def test_broken_settings_are_preserved(self):
        self.file.write_text("invalid", encoding="utf-8")
        self.assertIn('data-state="config"', self.visit()[1])
        self.assertEqual(self.visit(dict(NEW, action="save")), (409, "config"))
        self.assertEqual(self.visit({"action": "disable"}), (409, "config"))
        self.xml.assert_not_called()
        self.assertEqual(self.file.read_text(), "invalid")

    def test_concurrent_change_preserved(self):
        def changed(*args):
            qr.save_config(self.file, dict(NEW, username="cli"))
            return SESSION
        self.xml.side_effect = changed
        self.assertEqual(self.visit(dict(NEW, action="save")), (409, "stale"))
        self.assertEqual(qr.read_config(self.file)["username"], "cli")

    def test_language_and_return_link(self):
        for lang, expected in (("it", "Accesso a QRZ"), ("en", "QRZ sign-in"), ("unknown", "QRZ sign-in")):
            content = panel.page(lang, "localhost", "off", "sample")
            self.assertIn(expected, content)
            self.assertIn('href="http://localhost:8080/"', content)
            self.assertIn('type="password"', content)
            self.assertNotIn("localStorage", content)
