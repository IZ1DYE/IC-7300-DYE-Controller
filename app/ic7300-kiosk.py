#!/usr/bin/env python3
"""Local web panel for the calibrated Kuman framebuffer."""
import contextlib
from pathlib import Path
import os
import secrets
import string
import subprocess
import sys
import tempfile
import time

import numpy as np

RADIO = "http://127.0.0.1:8080/"
WIFI = "https://127.0.0.1:8443/"
DISPLAY = ":73"
WIDTH, HEIGHT = 480, 320
PAGES = {"decoder": "Decoder", "radio": "Controlli radio", "settings": "Impostazioni"}
TOUCH_STYLE = """
html { overscroll-behavior:contain }
main { margin:.25rem auto!important; padding:0 .45rem!important }
button, select, input:not([type=checkbox]) { min-height:32px }
button, select { touch-action:manipulation }
dialog { box-sizing:border-box; max-width:calc(100vw - 12px)!important;
         max-height:calc(100vh - 12px); overflow:auto; margin:auto }
.band-grid { grid-template-columns:repeat(4,minmax(0,1fr)); gap:4px; margin:.4rem 0 }
.band-grid button { min-width:0; padding:4px 2px }
#tune input { max-width:55% }
#ft8-tx-panel input { max-width:100% }
.scroll { max-height:45vh; overscroll-behavior:contain }
html[data-touch-page] .panel-title,
html[data-touch-page] .frequency-line,
html[data-touch-page] .radio-indicators,
html[data-touch-page] .vfo-controls,
html[data-touch-page] #tune { display:none!important }
html[data-touch-page] .live-panel,
html[data-touch-page] .radio-display { padding:.45rem!important; margin:0!important }
html:is([data-touch-page=decoder],[data-touch-page=settings]) .meter,
html:is([data-touch-page=decoder],[data-touch-page=settings]) .receiver-controls,
html:not([data-touch-page=settings])[data-touch-page] .display-footer,
html:not([data-touch-page=radio])[data-touch-page] #rf-panel,
html:is([data-touch-page=decoder],[data-touch-page=radio]) #feedback,
html:is([data-touch-page=radio],[data-touch-page=settings]) :is(.ft8-heading,.plots,#cw-display,#ft8-progress-panel,#ft8-results)
{ display:none!important }
html[data-touch-page=settings] .panel-title { display:flex!important }
html[data-touch-page=settings] .panel-title :is(h1,span) { display:none }
html[data-touch-page=settings] .display-footer { justify-content:flex-start; flex-wrap:wrap }
html[data-touch-page=settings] #utc { position:static }
html[data-touch-page=settings] .radio-indicators { display:flex!important }
html[data-touch-page=settings] .radio-indicators > :not(#utc) { display:none }
"""


@contextlib.contextmanager
def virtual_display():
    if Path("/tmp/.X11-unix/X73").exists():
        raise OSError("Il display virtuale del Kuman è già in uso.")
    with tempfile.TemporaryDirectory(prefix="ic7300-touch-") as directory:
        auth = Path(directory) / "authority"
        auth.touch(mode=0o600)
        subprocess.run(["xauth", "-f", str(auth), "add", DISPLAY, ".", secrets.token_hex(16)],
                       check=True, timeout=3)
        env = dict(os.environ, DISPLAY=DISPLAY, XAUTHORITY=str(auth), GDK_BACKEND="x11")
        env.pop("WAYLAND_DISPLAY", None)
        # Monitor RX on the Pi analog jack, never on the radio USB playback device.
        env["PULSE_SINK"] = "alsa_output.platform-3f00b840.mailbox.stereo-fallback"
        runtime = Path("/run/user") / str(os.getuid())
        if runtime.is_dir():
            env.setdefault("XDG_RUNTIME_DIR", str(runtime))
            if (runtime / "bus").exists():
                env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={runtime / 'bus'}")
        server = subprocess.Popen(
            ["Xvfb", DISPLAY, "-screen", "0", f"{WIDTH}x{HEIGHT}x24", "-auth", str(auth), "-nolisten", "tcp"],
            env=env,
        )
        try:
            for _ in range(50):
                if server.poll() is not None:
                    raise OSError("Xvfb non è partito.")
                if Path("/tmp/.X11-unix/X73").exists():
                    break
                time.sleep(.04)
            else:
                raise OSError("Display virtuale non disponibile.")
            yield env
        finally:
            server.terminate()
            server.wait(timeout=5)


def rotate_frame(root):
    from Xlib import X

    frame = root.get_image(0, 0, WIDTH, HEIGHT, X.ZPixmap, 0xFFFFFF)
    if frame is None:
        raise OSError("Immagine del pannello non disponibile.")
    pixels = np.frombuffer(frame.data, dtype=np.uint8).reshape((HEIGHT, WIDTH, 4))
    blue, green, red = (pixels[:, :, i].astype(np.uint16) for i in range(3))
    return (((red >> 3) << 11) | ((green >> 2) << 5) | (blue >> 3)).astype("<u2").tobytes()


def touch_event(connection, gesture, transform):
    from Xlib import X
    from Xlib.ext import xtest

    x0, y0, x1, y1 = [round(v) for v in (np.array(gesture).reshape(2, 2).dot(transform[:2]) + transform[2]).flat]
    x = max(0, min(WIDTH - 1, x0))
    y = max(0, min(HEIGHT - 1, y0))
    xtest.fake_input(connection, X.MotionNotify, x=x, y=y)
    dx, dy = x1 - x0, y1 - y0
    if max(abs(dx), abs(dy)) < 26:
        buttons = [1]
    elif abs(dy) >= abs(dx):
        buttons = [5 if dy < 0 else 4] * max(1, min(8, abs(dy) // 28))
    else:
        buttons = [7 if dx < 0 else 6] * max(1, min(8, abs(dx) // 28))
    for button in buttons:
        xtest.fake_input(connection, X.ButtonPress, button)
        xtest.fake_input(connection, X.ButtonRelease, button)
    connection.flush()


def run(touch, transform, framebuffer, page):
    from Xlib import display

    with virtual_display() as env:
        # python-xlib reads XAUTHORITY and DISPLAY directly.
        original_auth = os.environ.get("XAUTHORITY")
        os.environ["XAUTHORITY"] = env["XAUTHORITY"]
        try:
            connection = display.Display(DISPLAY)
        finally:
            if original_auth is None:
                del os.environ["XAUTHORITY"]
            else:
                os.environ["XAUTHORITY"] = original_auth
        root = connection.screen().root
        browser = subprocess.Popen([sys.executable, __file__, "--browser", page], env=env)
        try:
            while browser.poll() is None:
                for gesture in touch.taps(gestures=True):
                    touch_event(connection, gesture, transform)
                framebuffer.seek(0, os.SEEK_SET)
                framebuffer.write(rotate_frame(root))
                time.sleep(.12)
            if browser.returncode:
                raise OSError("Il pannello web sul Kuman si è chiuso con un errore.")
        finally:
            if browser.poll() is None:
                browser.terminate()
                browser.wait(timeout=5)
            connection.close()


def browser_main(page):
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("WebKit2", "4.1")
    from gi.repository import Gio, GLib, Gtk, WebKit2
    from Xlib import X, XK, display
    from Xlib.ext import xtest

    keys = display.Display()
    context = WebKit2.WebContext.new_ephemeral()
    certificate = Path.home() / ".config/ic7300-web/wifi-cert.pem"
    if certificate.is_file():
        trusted = Gio.TlsCertificate.new_from_file(str(certificate))
        for host in ("127.0.0.1", "ic-7300.local"):
            context.allow_tls_certificate_for_host(trusted, host)

    web = WebKit2.WebView.new_with_context(context)
    web.get_settings().set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.NEVER)
    web.get_settings().set_enable_developer_extras(False)
    content = web.get_user_content_manager()
    content.add_style_sheet(WebKit2.UserStyleSheet.new(
        TOUCH_STYLE, WebKit2.UserContentInjectedFrames.TOP_FRAME, WebKit2.UserStyleLevel.USER, None, None))
    content.register_script_message_handler("keyboard")
    content.add_script(WebKit2.UserScript.new(f"""
        if (location.port === '8080') document.documentElement.dataset.touchPage = '{page}';
        function editField(event) {{
            const field = event.target;
            if (field.matches('textarea,input:not([type]),input:is([type=text],[type=search],[type=email],[type=password],[type=number],[type=tel])')
                && !field.disabled && !field.readOnly)
                window.webkit.messageHandlers.keyboard.postMessage(true);
        }}
        document.addEventListener('focusin', editField);
        document.addEventListener('click', editField);
        """, WebKit2.UserContentInjectedFrames.TOP_FRAME,
        WebKit2.UserScriptInjectionTime.END, None, None))
    window = Gtk.Window(title="IC-7300")
    window.set_decorated(False)
    window.set_default_size(WIDTH, HEIGHT)
    window.move(0, 0)
    window.connect("destroy", Gtk.main_quit)
    column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    toolbar = Gtk.Box(spacing=2)
    column.pack_start(toolbar, False, False, 0)
    column.pack_start(web, True, True, 0)
    status = Gtk.Label()
    status.set_no_show_all(True)
    column.pack_start(status, False, False, 0)
    keyboard = Gtk.Grid(column_homogeneous=True, row_homogeneous=True, column_spacing=1, row_spacing=1)
    keyboard.set_no_show_all(True)
    keyboard.get_style_context().add_class("touch-keyboard")
    keyboard_style = Gtk.CssProvider()
    keyboard_style.load_from_data(b".touch-keyboard button { min-width: 24px; min-height: 23px; padding: 1px 2px; }")
    Gtk.StyleContext.add_provider_for_screen(window.get_screen(), keyboard_style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    column.pack_end(keyboard, False, False, 0)
    window.add(column)

    def button(parent, label, action, col=None, row=None, width=1):
        control = Gtk.Button(label=label)
        control.set_focus_on_click(False)
        control.connect("clicked", action)
        if col is None:
            parent.pack_start(control, False, False, 0)
        else:
            parent.attach(control, col, row, width, 1)

    def key_press(symbol):
        web.grab_focus()
        names = {"⌫": "BackSpace", "Invio": "Return", "Spazio": "space", "←": "Left", "→": "Right"}
        keysym = XK.string_to_keysym(names.get(symbol, symbol))
        if not keysym and len(symbol) == 1:
            keysym = ord(symbol)
        code = keys.keysym_to_keycode(keysym)
        if not code:
            return
        shifted = keys.keycode_to_keysym(code, 1) == keysym and keys.keycode_to_keysym(code, 0) != keysym
        shift = keys.keysym_to_keycode(XK.string_to_keysym("Shift_L"))
        if shifted:
            xtest.fake_input(keys, X.KeyPress, shift)
        xtest.fake_input(keys, X.KeyPress, code)
        xtest.fake_input(keys, X.KeyRelease, code)
        if shifted:
            xtest.fake_input(keys, X.KeyRelease, shift)
        keys.flush()
        if symbol == "Invio":
            keyboard.hide()

    def show_keys(mode):
        for child in keyboard.get_children():
            keyboard.remove(child)
        rows = (("1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm") if mode != "symbols"
                else (string.punctuation[:10], string.punctuation[10:20],
                      string.punctuation[20:30], string.punctuation[30:]))
        for y, row in enumerate(rows):
            for x, symbol in enumerate(row.upper() if mode == "upper" else row):
                # GTK interprets an underscore as a mnemonic only when explicitly enabled.
                button(keyboard, symbol, lambda _, key=symbol: key_press(key), x, y)
        button(keyboard, "ABC" if mode == "lower" else "abc",
               lambda _: show_keys("upper" if mode == "lower" else "lower"), 10, 0, 2)
        button(keyboard, "123 / !", lambda _: show_keys("symbols"), 10, 1, 2)
        button(keyboard, "⌫", lambda _: key_press("⌫"), 10, 2, 2)
        button(keyboard, "Spazio", lambda _: key_press("Spazio"), 7 if mode != "symbols" else 2, 3,
               3 if mode != "symbols" else 8)
        button(keyboard, "Invio", lambda _: key_press("Invio"), 10, 3)
        button(keyboard, "↓", lambda _: keyboard.hide(), 11, 3)
        for child in keyboard.get_children():
            child.show()
        keyboard.show()

    def show_keyboard(*_):
        if not keyboard.get_visible():
            show_keys("lower")

    def scroll(direction):
        web.evaluate_javascript(
            f"(document.querySelector('dialog[open]') || window).scrollBy(0,{direction * 156})",
            -1, None, None, None, None)

    def download_started(_, download):
        def destination(item, filename):
            directory = Path.home() / "Downloads"
            directory.mkdir(exist_ok=True)
            name = Path(filename).name
            target = directory / name
            if target.exists():
                stamp = time.strftime("%Y%m%d-%H%M%S")
                target = directory / f"{target.stem}-{stamp}{target.suffix}"
            item.set_destination(target.as_uri())
            return True

        def finished(item):
            status.set_text(f"Scaricato in Download: {Path(item.get_destination()).name}")
            status.show()
            GLib.timeout_add_seconds(8, lambda: status.hide() or False)

        download.connect("decide-destination", destination)
        download.connect("finished", finished)

    context.connect("download-started", download_started)
    content.connect("script-message-received::keyboard", show_keyboard)
    button(toolbar, "Indietro", lambda _: window.destroy())
    toolbar.pack_start(Gtk.Label(label=PAGES[page]), True, True, 0)
    button(toolbar, "↑", lambda _: scroll(-1))
    button(toolbar, "↓", lambda _: scroll(1))
    web.connect("load-changed", lambda _, event: keyboard.hide() if event == WebKit2.LoadEvent.STARTED else None)
    window.show_all()
    web.load_uri(RADIO)
    Gtk.main()
    keys.close()


if __name__ == "__main__":
    browser_main(sys.argv[2] if len(sys.argv) > 2 else "decoder")
