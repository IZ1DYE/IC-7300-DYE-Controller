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


def bio_image(name="station.jpg", **attrs):
    more = " ".join(f'{key}="{value}"' for key, value in attrs.items())
    return f'<img src="https://cdn-bio.qrz.com/i/dk1wi/{name}" {more}>'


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

    def test_biography_reuses_session_and_takes_first_useful_station_photo(self):
        body = ('<?xml version="1.0"?><QRZDatabase><!DOCTYPE html><html><body>' +
                bio_image("award_2026.jpg") + bio_image("certificate.png") +
                bio_image("counter.jpg") + bio_image("large.jpg", style="width: 700px; height:95px") +
                bio_image("tiny.jpg", width="40") + bio_image("hidden.jpg", style="display: none") +
                bio_image("radio.jpg?p=abc123") + bio_image("second.jpg") + '</body></html></QRZDatabase>')
        client = qr.Callbook(ACCOUNT)
        client.key = "session"
        with patch.object(qr, "https", side_effect=[body.encode(), record_image()]) as net:
            data = client.biography_photo(CALL)
            self.assertEqual(Image.open(io.BytesIO(data)).size, (432,216))
            self.assertEqual(net.call_count, 2)
            self.assertEqual(net.call_args_list[0].args, ("xmldata.qrz.com", "/xml/current/",
                             512*1024, {"s":"session", "html":CALL}))
            self.assertEqual(net.call_args_list[1].args,
                             ("cdn-bio.qrz.com", "/i/dk1wi/radio.jpg?p=abc123", 2*1024*1024))

    def test_biography_excludes_external_other_stations_and_executable_content(self):
        parser = qr.BiographyPhotos(CALL)
        for unsafe in ("../img.jpg", "a%2fb.jpg", "%2e%2e.jpg", "photo.jpg?next=x", "photo.svg",
                       "dir/other.jpg", "img.jpg#f"):
            parser.feed(bio_image(unsafe))
        for site in ("cdn-bio.qrz.com@other.net", "cdn-bio.qrz.com:999", "user@cdn-bio.qrz.com",
                     "cdn-bio.qrz.com.example.org", "localhost", "127.0.0.1", "www.qrz.com", "[invalid"):
            parser.feed(bio_image().replace("cdn-bio.qrz.com", site))
        for tag in ("script", "iframe", "template", "noscript", "style"):
            parser.feed(f"<{tag}>{bio_image()}</{tag}>")
        for invalid in ("i/other", "x/dk1wi", "i/dk1wix"):
            parser.feed(bio_image().replace("i/dk1wi",invalid))
        parser.feed(bio_image().replace("https:", "http:"))
        parser.close()
        self.assertEqual(parser.urls, [])

    def test_biography_bounded_and_validates_actual_picture_shape(self):
        client = qr.Callbook(ACCOUNT)
        client.key = "session"
        body = "".join(bio_image(x) for x in ("one.jpg", "one.jpg", "two.jpg", "three.jpg")).encode()
        banner = io.BytesIO()
        Image.new("RGB",(800,60)).save(banner,"JPEG")
        with patch.object(qr, "https", side_effect=[body, banner.getvalue(), record_image()]) as net:
            self.assertTrue(client.biography_photo(CALL))
            self.assertEqual(net.call_args.args[1], "/i/dk1wi/two.jpg")
        with patch.object(qr, "https", side_effect=[body, b"bad", b"bad"]) as net:
            self.assertIsNone(client.biography_photo(CALL))
            self.assertEqual(net.call_count, 3)

    def test_skip_unlabelled_club_badge_only_for_biography(self):
        logo = Image.new("RGB",(300,250),"white")
        logo.paste("orange", (55,45,245,205))
        out = io.BytesIO()
        logo.save(out,"PNG")
        self.assertTrue(qr.make_thumbnail(out.getvalue()))
        self.assertIsNone(qr.make_thumbnail(out.getvalue(),biography=True))
        client = qr.Callbook(ACCOUNT)
        client.key = "session"
        body = (bio_image("img0001.png")+bio_image("key_anim_01.gif")+bio_image("shack.jpg")).encode()
        with patch.object(qr,"https",side_effect=[body, out.getvalue(), record_image()]) as net:
            self.assertTrue(client.biography_photo(CALL))
            self.assertEqual(net.call_args.args[1], "/i/dk1wi/shack.jpg")

    def test_automatic_bio_no_photo_directory_shared_across_cw_and_skimmer(self):
        qr.save_config(self.file, ACCOUNT)
        d = self.directory
        missing_image = RECORD.replace(b"<image>", b"<other>").replace(b"</image>", b"</other>")
        limited = LOGIN.replace(b"</Session>", b"<SubExp>non-subscriber</SubExp></Session>")
        def qso():
            return dict(station(), cwSkimmer=True, cwSkimmerRows=[{"contacts":{"stations":[
                {"qrz":CALL},{"qrz":"IK0TUJ"}]}}])
        responses = [limited,missing_image,missing_image.replace(b"DK1WI",b"IK0TUJ"),
                     bio_image().encode(),record_image(),b"<html><body>73</body></html>"]
        with patch.object(qr, "https", side_effect=responses) as net, patch.object(qr.time,"sleep"):
            self.assertFalse(d.photos.exists())
            d.decorate(qso())
            worker = d.worker
            if worker:
                worker.join(3)
            state = qso()
            d.decorate(state)
            p = state["cwContacts"]["stations"][0]["profile"]
            both = state["cwSkimmerRows"][0]["contacts"]["stations"]
            self.assertEqual(both[0]["profile"],p)
            self.assertNotIn("photo",both[1]["profile"])
            self.assertEqual(p["name"],"Test Example")
            self.assertEqual(p["photoSource"],"bio")
            self.assertEqual(p["status"],"limited")
            self.assertTrue(d.photo(p["photo"]))
            self.assertNotIn("qrz.com",json.dumps(state))
            self.assertNotIn("session",json.dumps(state))
            self.assertFalse(d.photos.exists())
            self.assertEqual(net.call_count,len(responses))
            self.assertIsNone(d.worker)
            self.file.unlink()
            d.next_check = 0
            d.decorate(qso())
            self.assertIsNone(d.photo(p["photo"]))

    def test_bio_timeout_preserves_record_and_retries_only_once_while_visible(self):
        qr.save_config(self.file,ACCOUNT)
        d = self.directory
        now = time.monotonic()
        d.refresh(now)
        d.client.key = "session"
        d.cache[CALL] = (now+900, {"status":"limited","name":"Test","qth":"Here"}, None)
        def run(t,visible=True):
            with patch.object(qr.time,"monotonic",return_value=now+t), patch.object(qr.time,"sleep"):
                state = station() if visible else {}
                d.decorate(state)
                w = d.worker
                if w:
                    w.join(2)
                if visible:
                    return state["cwContacts"]["stations"][0]["profile"]
        with patch.object(qr, "https", side_effect=TimeoutError()) as net:
            self.assertEqual(run(0)["qth"],"Here")
            run(29)
            run(35,False)
            self.assertEqual(net.call_count,1)
            run(40)
            self.assertEqual(run(80)["name"],"Test")
            self.assertEqual(net.call_count,2)
            self.assertIsNone(d.worker)

    def test_xml_primary_on_current_cdn_precedes_biography(self):
        primary = RECORD.replace(b"files.qrz.com",b"cdn-xml.qrz.com")
        qr.save_config(self.file,ACCOUNT)
        d = self.directory
        with patch.object(qr, "https",side_effect=[LOGIN,primary,record_image()]) as net, \
                patch.object(qr.time,"sleep"), patch.object(qr.Callbook,"biography_photo") as bio:
            d.decorate(station())
            w = d.worker
            if w:
                w.join(2)
            state = station()
            d.decorate(state)
            self.assertEqual(state["cwContacts"]["stations"][0]["profile"]["photoSource"], "qrz")
            self.assertEqual(net.call_count,3)
            bio.assert_not_called()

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

    def test_temporary_photo_failure_retries_once_only_while_wanted(self):
        qr.save_config(self.file, ACCOUNT)
        d = self.directory
        d.photos.mkdir()
        (d.photos / (CALL + ".url")).write_text("https://cdn-bio.qrz.com/i/dk1wi/profile.jpg")
        now = time.monotonic()
        d.refresh(now)
        d.cache[CALL] = (now + 900, {"status": "limited", "name": "Test"}, None)

        def display(seconds, visible=True):
            with patch.object(qr.time, "monotonic", return_value=now + seconds):
                state = station() if visible else {}
                d.decorate(state)
                worker = d.worker
                if worker:
                    worker.join(3)
                    self.assertFalse(worker.is_alive())
                d.decorate(state)
                if visible:
                    return state["cwContacts"]["stations"][0]["profile"]

        with patch.object(qr, "https", side_effect=[TimeoutError(), record_image(),
                                                   TimeoutError(), TimeoutError()]) as net, \
                patch.object(qr.Callbook, "lookup") as lookup:
            self.assertNotIn("photo", display(0))
            self.assertEqual(display(29)["name"], "Test")
            display(31, visible=False)
            self.assertEqual(net.call_count, 1)
            self.assertEqual(display(32)["photoSource"], "qrz")
            self.assertEqual(display(90)["photoSource"], "qrz")
            self.assertEqual(net.call_count, 2)
            d.local_cache.clear()
            self.assertNotIn("photo", display(100))
            self.assertNotIn("photo", display(131))
            self.assertNotIn("photo", display(200))
            self.assertEqual(net.call_count, 4)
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
