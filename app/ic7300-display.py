#!/usr/bin/env python3
"""Start the boot-selected display and calibrate the Spotpear touchscreen."""
import fcntl
import glob
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import threading
import xml.etree.ElementTree as ET

import gi
import numpy as np

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, WebKit2
from ic7300_i18n import LANGUAGES, current_language, flag_image, save_language, tr
from ic7300_updates import VERSION

HOME = Path.home()
PROFILE = Path("/run/ic7300-display/profile")
CALIBRATION = HOME / ".config/ic7300-web/spotpear-touch.json"
LABWC = HOME / ".config/labwc/rc.xml"
LABWC_NS = "http://openbox.org/3.4/rc"
TOUCH = "ADS7846 Touchscreen"
EVENT = struct.Struct("@llHHi")
ABS_INFO = struct.Struct("=6i")
TARGETS = ((.12, .15), (.88, .15), (.88, .85), (.12, .85), (.50, .50))
URL = "http://127.0.0.1:8080/"
NATIVE_WIDTH, NATIVE_HEIGHT = 1024, 600


def fit_calibration(samples):
    source = np.column_stack((samples, np.ones(len(samples))))
    matrix, _, rank, _ = np.linalg.lstsq(source, TARGETS, rcond=None)
    if rank != 3 or np.max(np.abs(source @ matrix - TARGETS)) > .045:
        raise ValueError("Tocchi fuori centro. Ripeti la calibrazione.")
    return matrix.T.reshape(-1).tolist()


def apply_calibration(matrix):
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(LABWC, parser=parser) if LABWC.exists() else ET.ElementTree(ET.Element("labwc_config"))
    root = tree.getroot()
    namespace = root.tag.split("}")[0][1:] if root.tag.startswith("{") else ""
    if namespace:
        ET.register_namespace("", namespace)
    def tag(name):
        return f"{{{namespace}}}{name}" if namespace else name
    inputs = root.find(tag("libinput"))
    if inputs is None:
        inputs = ET.SubElement(root, tag("libinput"))
    device = next((item for item in inputs.findall(tag("device")) if item.get("category") == TOUCH), None)
    if device is None:
        device = ET.SubElement(inputs, tag("device"), category=TOUCH)
    calibration = device.find(tag("calibrationMatrix"))
    if calibration is None:
        calibration = ET.SubElement(device, tag("calibrationMatrix"))
    calibration.text = " ".join(f"{value:.8f}" for value in matrix)
    touch = next((item for item in root.findall(tag("touch")) if item.get("deviceName") == TOUCH), None)
    if touch is None:
        touch = ET.SubElement(root, tag("touch"), deviceName=TOUCH)
    touch.set("mapToOutput", "HDMI-A-1")
    touch.set("mouseEmulation", "yes")
    LABWC.parent.mkdir(parents=True, exist_ok=True)
    tmp = LABWC.with_suffix(".ic7300.tmp")
    tree.write(tmp, encoding="utf-8", xml_declaration=True)
    tmp.replace(LABWC)
    env = dict(os.environ)
    if "LABWC_PID" not in env:
        pids = subprocess.check_output(["pgrep", "-u", str(os.getuid()), "-x", "labwc"], text=True).split()
        if len(pids) != 1:
            raise ValueError("Sessione grafica Labwc non identificata.")
        env["LABWC_PID"] = pids[0]
    subprocess.run(["labwc", "--reconfigure"], env=env, check=True, timeout=5)


def touchscreen_path():
    devices = glob.glob("/dev/input/by-path/platform-*.spi-cs-1-event")
    if len(devices) != 1:
        raise OSError("Touch Spotpear non disponibile.")
    return devices[0]


def touch_ranges(fd):
    ranges = []
    for axis in (0, 1):
        info = ABS_INFO.unpack(fcntl.ioctl(fd, 0x80184540 + axis, bytes(ABS_INFO.size)))
        ranges.append((info[1], info[2]))
    return ranges


def panel_viewport(width, height):
    scale = min(width / NATIVE_WIDTH, height / NATIVE_HEIGHT)
    return scale, (width - NATIVE_WIDTH * scale) / 2, (height - NATIVE_HEIGHT * scale) / 2


def panel_transform(matrix, ranges, width, height):
    (xmin, xmax), (ymin, ymax) = ranges
    dx, dy = xmax - xmin, ymax - ymin
    raw_to_unit = np.array([[1/dx, 0, 0], [0, 1/dy, 0], [-xmin/dx, -ymin/dy, 1]])
    scale, left, top = panel_viewport(width, height)
    transform = (raw_to_unit @ np.asarray(matrix).reshape(2, 3).T) * [width/scale, height/scale]
    transform[2] -= [left/scale, top/scale]
    return transform


class NativeSurface:
    """Receive RGB565 frames from the native touch panel."""
    frame = None

    def seek(self, offset, _):
        if offset != 0:
            raise ValueError("Posizione di disegno non valida.")

    def write(self, data):
        self.frame = data
        return len(data)


class HdmiDisplay:
    def __init__(self, spotpear):
        self.window = Gtk.Window(title="IC-7300")
        self.window.connect("destroy", Gtk.main_quit)
        self.window.connect("key-press-event", self.key_press)
        self.spotpear = spotpear
        self.fd = None
        self.timer = None
        self.panel = None
        self.samples = []
        self.xy = [None, None]
        self.pressed = False
        self.status = ""
        style = Gtk.CssProvider()
        style.load_from_data(b"""
            window { background: #0a111b; color: #f0f5fa; }
            button { background: #152434; color: #f0f5fa; border: 1px solid #354c61;
                     border-radius: 8px; padding: 8px 18px; font-weight: bold; }
            button:hover, button:focus { background: #164b83; border-color: #77bdff; }
        """)
        Gtk.StyleContext.add_provider_for_screen(self.window.get_screen(), style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def key_press(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.fd is not None:
                self.show_panel()
            else:
                self.window.destroy()
            return True
        return False

    def replace(self, content):
        old = self.window.get_child()
        if old is not None:
            self.window.remove(old)
        self.window.add(content)
        self.window.show_all()

    def start(self):
        self.window.fullscreen()
        if not self.spotpear:
            self.show_panel()
        else:
            menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22,
                           halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
            menu.add(Gtk.Label(label=f"IC-7300 DYE-Controller V{VERSION}"))
            menu.add(Gtk.Label(label=tr("Lingua del pannello")))
            choices = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
            language = current_language()
            for code, name in LANGUAGES.items():
                button = Gtk.Button()
                tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
                flag = flag_image(code, 48, 32)
                pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(flag.tobytes()), GdkPixbuf.Colorspace.RGB,
                                                        False, 8, 48, 32, 48*3)
                tile.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)
                tile.pack_start(Gtk.Label(label=name), False, False, 0)
                button.add(tile)
                if code == language:
                    button.get_style_context().add_class("suggested-action")
                button.set_size_request(118, 74)
                button.connect("clicked", lambda _, choice=code: self.choose_language(choice))
                choices.add(button)
            menu.add(choices)
            for label, callback in (("Apri pannello", self.open_after_setup), ("Calibra touch", self.calibrate)):
                button = Gtk.Button(label=tr(label))
                button.set_size_request(220, 48)
                button.connect("clicked", lambda _, action=callback: action())
                menu.add(button)
            self.replace(menu)
            self.timer = GLib.timeout_add_seconds(9, self.open_after_setup)
        Gtk.main()

    def choose_language(self, language):
        save_language(language)
        print(f"Lingua pannello: {language}", flush=True)
        self.open_after_setup()

    def open_after_setup(self):
        if self.spotpear and not CALIBRATION.exists():
            self.calibrate()
        else:
            self.show_panel()
        return False

    def stop_timer(self):
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None

    def show_panel(self):
        self.stop_timer()
        if self.fd is not None:
            GLib.source_remove(self.watch)
            os.close(self.fd)
            self.fd = None
        if self.spotpear and CALIBRATION.exists():
            return self.show_native_panel()
        if self.panel is None:
            self.panel = WebKit2.WebView()
            self.panel.get_settings().set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.NEVER)
            self.panel.connect("load-failed", lambda *_: GLib.timeout_add_seconds(2, self.load) and True)
            self.load()
        self.replace(self.panel)
        return False

    def show_native_panel(self):
        from ic7300_spotpear import SpotpearPanel

        native = runpy.run_path(str(HOME / "ic7300-kuman.py"))
        presenter = SpotpearPanel(native)
        with open(touchscreen_path(), "rb", buffering=0) as touch:
            ranges = touch_ranges(touch.fileno())
        matrix = json.loads(CALIBRATION.read_text())
        surface = NativeSurface()
        canvas = Gtk.DrawingArea()
        canvas.set_size_request(NATIVE_WIDTH, NATIVE_HEIGHT)
        last_frame = pixbuf = None

        def draw(widget, cr):
            nonlocal last_frame, pixbuf
            frame = surface.frame
            if frame is not None and frame is not last_frame:
                rgb565 = np.frombuffer(frame, dtype="<u2").reshape(NATIVE_HEIGHT, NATIVE_WIDTH)
                rgb = np.stack(((rgb565 >> 11)*255//31, ((rgb565 >> 5)&63)*255//63,
                                (rgb565&31)*255//31), axis=-1).astype("uint8")
                pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(rgb.tobytes()), GdkPixbuf.Colorspace.RGB,
                                                        False, 8, NATIVE_WIDTH, NATIVE_HEIGHT, NATIVE_WIDTH*3)
                last_frame = frame
            cr.set_source_rgb(.025, .055, .07)
            cr.paint()
            if pixbuf is not None:
                scale, x, y = panel_viewport(widget.get_allocated_width(), widget.get_allocated_height())
                cr.translate(x, y)
                cr.scale(scale, scale)
                Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
                cr.paint()

        def refresh():
            if last_frame is not surface.frame:
                canvas.queue_draw()
            return True

        self.panel = canvas
        canvas.connect("draw", draw)
        self.replace(canvas)
        monitor = self.window.get_display().get_monitor_at_window(self.window.get_window())
        geometry = monitor.get_geometry()
        transform = panel_transform(matrix, ranges, geometry.width, geometry.height)
        threading.Thread(target=native["main"], args=(surface, transform, presenter), daemon=True).start()
        GLib.timeout_add(45, refresh)
        return False

    def load(self):
        self.panel.load_uri(URL)
        return False

    def calibrate(self):
        self.stop_timer()
        try:
            self.fd = os.open(touchscreen_path(), os.O_RDONLY | os.O_NONBLOCK)
        except OSError as error:
            print(error, flush=True)
            return self.show_panel()
        self.ranges = touch_ranges(self.fd)
        self.samples.clear()
        self.xy[:] = [None, None]
        self.pressed = False
        self.canvas = Gtk.DrawingArea()
        self.canvas.connect("draw", self.draw_calibration)
        self.replace(self.canvas)
        self.watch = GLib.io_add_watch(self.fd, GLib.IO_IN, self.read_touch)

    def draw_calibration(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        cr.set_source_rgb(.039, .067, .106)
        cr.paint()
        tx, ty = TARGETS[len(self.samples)]
        x, y = width * tx, height * ty
        cr.set_source_rgb(.612, .945, .835)
        cr.set_line_width(3)
        cr.arc(x, y, 17, 0, 6.2832)
        cr.stroke()
        cr.move_to(x-26, y)
        cr.line_to(x+26, y)
        cr.move_to(x, y-26)
        cr.line_to(x, y+26)
        cr.stroke()
        cr.set_font_size(22)
        cr.move_to(28, 38)
        cr.show_text(f"{tr('Calibrazione touch')} {len(self.samples)+1}/5")
        cr.set_font_size(16)
        cr.move_to(28, height-22)
        cr.show_text(self.status or tr("Tocca il centro della croce con lo stilo."))

    def read_touch(self, fd, _):
        for _, _, kind, code, value in EVENT.iter_unpack(os.read(fd, EVENT.size * 64)):
            if kind == 3 and code in (0, 1):
                self.xy[code] = value
            elif kind == 1 and code == 330:
                released = self.pressed and value == 0
                self.pressed = value != 0
                if released and None not in self.xy:
                    self.samples.append([(v-lo)/(hi-lo) for v, (lo, hi) in zip(self.xy, self.ranges)])
                    if len(self.samples) == len(TARGETS):
                        try:
                            matrix = fit_calibration(self.samples)
                            apply_calibration(matrix)
                            CALIBRATION.parent.mkdir(parents=True, exist_ok=True)
                            CALIBRATION.write_text(json.dumps(matrix))
                            print("Calibrazione Spotpear salvata", flush=True)
                            self.show_panel()
                            return False
                        except (OSError, ValueError, subprocess.SubprocessError) as error:
                            self.samples.clear()
                            self.status = str(error)[:95]
                    self.canvas.queue_draw()
        return True


def main():
    if not PROFILE.exists():
        return
    profile = PROFILE.read_text().strip()
    if profile == "headless":
        return
    if profile == "kuman":
        os.execv("/usr/bin/python3", ["python3", str(HOME / "ic7300-kuman.py")])
    os.environ["PULSE_SINK"] = "alsa_output.platform-3f00b840.mailbox.stereo-fallback"
    HdmiDisplay(profile == "spotpear").start()


if __name__ == "__main__":
    main()
