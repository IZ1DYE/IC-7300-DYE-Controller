"""The optional callbook must not require a radio, network or any real credentials."""
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import importlib.util
from PIL import Image

spec = importlib.util.spec_from_file_location("cw_qrz", Path(__file__).resolve().parents[1] / "app" / "ic7300_qrz_xml.py")
qr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qr)
ACCOUNT = {"username": "unit", "password": "mock-secret"}
CALL = "DK1WI"
LOGIN = b'<QRZDatabase xmlns="urn:qrz"><Session><Key>mock-key</Key></Session></QRZDatabase>'
RECORD = b"""<QRZDatabase xmlns="urn:qrz">
  <Callsign><call>DK1WI</call><fname>Test</fname><name>Example</name>
  <addr1>PRIVATE</addr1><addr2>City</addr2><email>PRIVATE</email>
  <image>https://files.qrz.com/i/example/mock.jpg</image></Callsign>
  <Session><Key>mock-key</Key></Session></QRZDatabase>"""


def station():
    return {"cwContacts": {"stations": [{"qrz": CALL}]}, "cwSkimmer": False}


def record_image():
    image = io.BytesIO()
    Image.new("RGB", (432, 216), "blue").save(image, "JPEG")
    return image.getvalue()


class XMLTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "qrz-xml.json"
        self.directory = qr.Directory(self.file)

    def test_disabled_default_does_not_contact_qrz(self):
        with patch.object(qr, "https") as network:
            state = station()
            self.directory.decorate(state)
            self.assertEqual(state["cwQrzXml"], "off")
            self.assertIsNone(self.directory.worker)
            network.assert_not_called()

    def test_operator_photo_without_account_is_private_and_channel_specific(self):
        d = self.directory
        d.photos.mkdir()
        photo = d.photos / "DK1WI.jpg"
        photo.write_bytes(record_image())
        def skimmer():
            return {"cwSkimmer": True, "cwSkimmerRows": [
                {"contacts": {"stations": [{"qrz": "DK1WI"}, {"qrz": "IK0TUJ"}]}},
                {"contacts": {"stations": [{"qrz": "IZ1DYE"}]}}]}
        with patch.object(qr, "https") as network:
            d.decorate(skimmer())
            worker = d.worker
            if worker:
                worker.join(3)
            data = skimmer()
            d.decorate(data)
            self.assertEqual(data["cwQrzXml"], "off")
            first, second = data["cwSkimmerRows"]
            person, other = first["contacts"]["stations"]
            self.assertNotIn("profile", other)
            self.assertNotIn("profile", second["contacts"]["stations"][0])
            self.assertEqual(person["profile"]["photoSource"], "local")
            url = person["profile"]["photo"]
            self.assertRegex(url, r"^/cw-qrz-photo/[a-f0-9]{24}$")
            self.assertEqual(Image.open(io.BytesIO(d.photo(url))).size, (180, 90))
            self.assertIsNone(d.photo(str(photo)))
            photo.unlink()
            d.photos.rmdir()
            d.next_check = 0
            d.decorate(station())
            self.assertIsNone(d.photo(url))
            network.assert_not_called()

    def test_local_image_preserves_xml_name_and_yields_to_qrz(self):
        d = self.directory
        d.photos.mkdir()
        (d.photos / "DK1WI.jpg").write_bytes(record_image())
        d.decorate(station())
        worker = d.worker
        if worker:
            worker.join(3)
        limited = {"name": "Test", "qth": "City", "status": "limited"}
        d.cache[CALL] = (time.monotonic() + 60, limited, None)
        state = station()
        d.decorate(state)
        profile = state["cwContacts"]["stations"][0]["profile"]
        self.assertEqual(profile["photoSource"], "local")
        self.assertEqual(profile["qth"], "City")
        self.assertNotIn("photo", limited)
        online = dict(limited, photo="/cw-qrz-photo/" + "a" * 24, photoSource="qrz")
        d.cache[CALL] = (time.monotonic() + 60, online, b"online")
        state = station()
        d.decorate(state)
        self.assertEqual(state["cwContacts"]["stations"][0]["profile"], online)

    def test_local_photos_ignore_path_traversal_corrupt_and_oversized_files(self):
        folder = self.directory.photos
        folder.mkdir()
        (folder.parent / "DK1WI.jpg").write_bytes(record_image())
        self.assertIsNone(qr.local_thumbnail(folder, "../DK1WI"))
        (folder / "DK1WI.jpg").write_bytes(b"not an image")
        (folder / "DK1WI.png").write_bytes(record_image() + bytes(2 * 1024 * 1024))
        self.assertIsNone(qr.local_thumbnail(folder, CALL))

    def test_session_reuse_expiry_and_privacy(self):
        expired = b"<QRZDatabase><Session><Error>Session Timeout</Error></Session></QRZDatabase>"
        with patch.object(qr, "https", side_effect=[LOGIN, expired, LOGIN, RECORD, record_image(), RECORD, record_image()]) as net:
            client = qr.Callbook(ACCOUNT)
            profile, raw = client.lookup(CALL)
            self.assertEqual(profile["name"], "Test Example")
            self.assertEqual(profile["qth"], "City")
            self.assertEqual(Image.open(io.BytesIO(raw)).size, (432, 216))
            self.assertTrue(profile["photo"].startswith("/cw-qrz-photo/"))
            self.assertEqual(profile["photoSource"], "qrz")
            client.lookup(CALL)
            self.assertEqual(net.call_count, 7)
            self.assertEqual(net.call_args_list[0].args[1], "/xml/current/")
            self.assertEqual(net.call_args_list[1].args[3], {"s": "mock-key", "callsign": CALL})
            for text in ("PRIVATE", "mock-key", "mock-secret", "files.qrz.com"):
                self.assertNotIn(text, json.dumps(profile))

    def test_limited_account_can_omit_image_and_city(self):
        limited = b"<QRZDatabase><Session><Key>mock</Key><SubExp>non-subscriber</SubExp></Session></QRZDatabase>"
        partial = b"<QRZDatabase><Callsign><call>DK1WI</call><fname>Test</fname></Callsign></QRZDatabase>"
        with patch.object(qr, "https", side_effect=[limited, partial]):
            profile, photo = qr.Callbook(ACCOUNT).lookup(CALL)
            self.assertEqual(profile, {"status": "limited", "name": "Test", "qth": ""})
            self.assertIsNone(photo)

    def test_primary_cdn_photo_and_limited_profile_link(self):
        prefix = "https://cdn-bio.qrz.com/i/dk1wi/"
        link = prefix + "main.jpg?p=abc123"
        folder = self.directory.photos
        folder.mkdir()
        choice = folder / "DK1WI.url"
        with patch.object(qr, "https", return_value=record_image()) as net:
            for bad in (prefix+"../x.jpg", prefix+"x.jpg?redirect=x",
                        "https://cdn-bio.qrz.com/i/other/image.jpg", "https://example.net/x.jpg"):
                choice.write_text(bad)
                self.assertIsNone(qr.linked_thumbnail(folder, CALL))
            net.assert_not_called()
            choice.write_text(link)
            self.assertIsNotNone(qr.linked_thumbnail(folder, CALL))
            net.assert_called_once_with("cdn-bio.qrz.com", "/i/dk1wi/main.jpg?p=abc123", 2*1024*1024)
        qr.save_config(self.file, ACCOUNT)
        with patch.object(qr, "https", return_value=record_image()), patch.object(
                qr.Callbook, "lookup", return_value=({"status":"limited","name":"Test"},None)):
            self.directory.decorate(station())
            for _ in range(100):
                if self.directory.cache.get(CALL):
                    break
                time.sleep(.01)
            state = station()
            self.directory.decorate(state)
            profile = state["cwContacts"]["stations"][0]["profile"]
            self.assertEqual(profile["photoSource"], "qrz")
            self.assertEqual(profile["name"], "Test")
            self.assertNotIn(link, json.dumps(state))
            self.assertTrue(self.directory.photo(profile["photo"]))
            worker = self.directory.worker
            if worker:
                worker.join(3)

    def test_profile_link_changes_while_limited_xml_record_is_cached(self):
        qr.save_config(self.file, ACCOUNT)
        d = self.directory
        d.photos.mkdir()
        choice = d.photos / (CALL + ".url")
        d.refresh(time.monotonic())
        d.cache[CALL] = (time.monotonic() + 900, {"status": "limited", "name": "Test"}, None)

        def profile():
            d.next_check = 0
            d.decorate(station())
            thread = d.worker
            if thread:
                thread.join(3)
                self.assertFalse(thread.is_alive())
            state = station()
            d.decorate(state)
            return state["cwContacts"]["stations"][0]["profile"]

        with patch.object(qr, "https", return_value=record_image()) as net, patch.object(
                qr.Callbook, "lookup") as lookup:
            self.assertNotIn("photo", profile())
            choice.write_text("https://cdn-bio.qrz.com/i/dk1wi/profile.jpg")
            first = profile()
            self.assertEqual(first["photoSource"], "qrz")
            self.assertTrue(d.photo(first["photo"]))
            self.assertEqual(profile(), first)
            choice.write_text("https://cdn-bio.qrz.com/i/dk1wi/second-photo.jpg")
            second = profile()
            self.assertTrue(d.photo(second["photo"]))
            self.assertIsNone(d.photo(first["photo"]))
            choice.unlink()
            self.assertEqual(profile(), {"status": "limited", "name": "Test"})
            self.assertIsNone(d.photo(second["photo"]))
            self.assertEqual(net.call_count, 2)
            lookup.assert_not_called()

    def test_untrusted_or_missing_photo_cannot_trigger_requests(self):
        with patch.object(qr, "https") as net:
            for url in ("http://files.qrz.com/image", "https://example.org/a", "file:///etc/test",
                        "https://www.qrz.com.user.invalid/pic", "https://user@files.qrz.com/a", ""):
                self.assertIsNone(qr.thumbnail(url))
            net.assert_not_called()
        with patch.object(qr, "https", side_effect=[LOGIN, RECORD, b"not an image"]):
            profile, photo = qr.Callbook(ACCOUNT).lookup(CALL)
            self.assertIsNone(photo)
            self.assertEqual(profile["name"], "Test Example")

    def test_worker_does_not_block_prevents_repeats_and_clears_after_disable(self):
        qr.save_config(self.file, ACCOUNT)
        self.assertEqual(qr.read_config(self.file), ACCOUNT)
        entered, release = threading.Event(), threading.Event()

        def wait_for_call(call):
            entered.set()
            release.wait(5)
            return {"status": "ok", "name": "Test", "photo": "/cw-qrz-photo/test"}, b"jpeg"
        d = self.directory
        with patch.object(qr.Callbook, "lookup", side_effect=wait_for_call) as lookup:
            d.decorate(station())
            self.assertTrue(entered.wait(2))
            pending = station()
            d.decorate(pending)
            self.assertNotIn("profile", pending["cwContacts"]["stations"][0])
            release.set()
            for _ in range(50):
                if d.photo("/cw-qrz-photo/test"):
                    break
                time.sleep(.02)
            state = station()
            d.decorate(state)
            self.assertEqual(state["cwContacts"]["stations"][0]["profile"]["name"], "Test")
            self.assertEqual(d.photo("/cw-qrz-photo/test"), b"jpeg")
            self.assertEqual(lookup.call_count, 1)
            self.file.unlink()
            d.next_check = 0
            d.decorate(station())
            self.assertIsNone(d.photo("/cw-qrz-photo/test"))
            self.assertIsNone(d.client)

    def test_session_error_and_mismatched_response_are_rejected(self):
        with patch.object(qr, "https", side_effect=[LOGIN, RECORD.replace(b"DK1WI", b"K1ABC")]):
            with self.assertRaises(qr.Unavailable):
                qr.Callbook(ACCOUNT).lookup(CALL)
        with patch.object(qr, "https", return_value=b"<QRZDatabase><Session><Error>bad password</Error></Session></QRZDatabase>"):
            with self.assertRaisesRegex(qr.Unavailable, "login"):
                qr.Callbook(ACCOUNT).login()
