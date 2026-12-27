#!/usr/bin/env python3
"""IC-7300 dashboard for the Kuman 480×320 RGB565 touchscreen."""
import base64
import datetime as dt
from email.utils import parsedate_to_datetime
from contextlib import nullcontext
from functools import lru_cache
import glob
import io
import json
import math
import os
from pathlib import Path
import re
import string
import struct
import subprocess
import sys
import textwrap
import time
import urllib.error
from urllib.parse import urlencode
import urllib.request

import numpy as np
from ic7300_updates import VERSION, web_job
from PIL import Image, ImageDraw, ImageFont
import ic7300_wifi
import ic7300_globe
from ic7300_i18n import LANGUAGES, current_language, flag_image, save_language, tr
import ic7300_js8
import ic7300_aprs
from ic7300_bands import FT4_BANDS, MSK144_BANDS, RTTY_BANDS, SLOT_SECONDS, SSTV_BANDS, WSPR_BANDS, display_mhz
from ic7300_sstv import RX_MODES as SSTV_RX_MODES
from ic7300_rtty import MARK_HZ, RTTY_MODES, RTTY_PROFILES

BASE = "http://127.0.0.1:8080"
HDMI_PLOT_LEVEL = Path.home() / ".config/ic7300-web/hdmi-plot-level"
HDMI_PLOT_LEVEL_TARGET = (0, 330, 48, 350)
PLOT_LEVEL_MIN, PLOT_LEVEL_MAX = -36, 12
SIZE = (480, 320)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
PALETTE = ("#0a111b", "#152434", "#9cf1d5", "#f0f5fa", "#a9bbcc")
CARD = "#101c29"
BORDER = "#354c61"
ACTIVE = "#164b83"
ACTIVE_BORDER = "#77bdff"
WARNING = "#ffb48e"
TX_RED = "#ff6d79"
SMALL, MEDIUM, LARGE = (ImageFont.truetype(FONT, size) for size in (12, 16, 52))
TABLE_FONT = ImageFont.truetype(FONT, size=11)
CONTROL_FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size=13)
TITLE_FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size=17)
WINDOW = np.hanning(2048)
FREQUENCY_BINS = np.rint(np.linspace(0, 512, 448)).astype(int)
TOUCH_EVENT = struct.Struct("@llHHi")
TARGETS = ((42, 42), (438, 42), (42, 278))
CALIBRATION = Path.home() / ".config/ic7300-web/kuman-touch.json"
VFO_X = 15
VFO_DIGIT_Y = 85
VFO_CELL_WIDTH = 34
VFO_UP = (48, 65)
VFO_DOWN = (106, 125)
MODE_BUTTON = (14, 23, 89, 46)
FILTER_BUTTON = (99, 23, 279, 46)
BAND_BUTTON = (384, 23, 466, 46)
WIFI_BUTTON = (297, 23, 373, 46)
DX_BUTTON = (383, 23, 466, 46)
MENU_CLOSE = (373, 12, 462, 44)
SSTV_GALLERY = (20, 270, 105, 304)
SSTV_SYNC = (111, 270, 199, 304)
SSTV_START = (205, 270, 316, 304)
SSTV_PREVIOUS = (17, 278, 153, 312)
SSTV_NEXT = (327, 278, 463, 312)
FT8_PREVIEW = (12, 234, 468, 312)
FT8_PREVIEW_CQ = (180, 241, 270, 258)
JS8_CQ_BUTTON = (145, 240, 218, 257)
JS8_SPEED_BUTTON = (306, 240, 403, 257)
JS8_CHAT_BUTTON = (226, 240, 297, 257)
WSPR_PROFILE_BUTTON = (118, 241, 199, 258)
FT8_PREVIEW_GLOBE = (275, 241, 324, 258)
WATERFALL_TOGGLE = (418, 130, 467, 163)
WATERFALL_SPACE = 70
CW_SPECTRUM = (16, 130, 464, 216)
CW_SIDE_BUTTON = (385, 237, 458, 257)
CW_AUTO_BUTTON = (269, 237, 377, 257)
CW_PITCH_BUTTON = (265, 256, 377, 276)
CW_SKIMMER_BUTTON = (378, 260, 458, 276)
CW_CLEAR_BUTTON = (199, 256, 258, 272)
CW_AI_BUTTON = (99, 256, 194, 273)
CW_SKIMMER_COLORS = ('#4cf19a', '#69baff', '#f8ca64', '#f58fd4')
RTTY_PRESET_BUTTON = (318, 237, 458, 257)
RTTY_AFC_BUTTON = (254, 237, 311, 257)
RTTY_PROFILE_BUTTON = (163, 237, 248, 257)
RTTY_PLOT = (16, 130, 464, 216)
BOOT_CALIBRATE = (246, 207, 457, 255)
BOOT_OPEN = (23, 207, 232, 255)
LANGUAGE_BUTTONS = {code: (17 + 90*i, 101, 103 + 90*i, 176) for i, code in enumerate(LANGUAGES)}
FT8_PREVIOUS = (14, 281, 147, 314)
FT8_NEXT = (333, 281, 466, 314)
FT8_CQ_ONLY = (157, 281, 270, 314)
FT8_GLOBE = (275, 281, 329, 314)
GLOBE_TURNS = (((12, 282, 64, 314), (0, -30), "←"), ((70, 282, 122, 314), (30, 0), "↑"),
               ((128, 282, 180, 314), (-30, 0), "↓"), ((186, 282, 238, 314), (0, 30), "→"))
GLOBE_CENTER = (250, 282, 332, 314)
GLOBE_CQ_ONLY = (344, 282, 466, 314)
GLOBE_CLOSE = (424, 12, 462, 44)
GLOBE_LINKS = (250, 233, 423, 267)
FT8_PAGE_ROWS = 5
FT8_LIST_BODY = (12, 54, 468, 278)
FT8_LIST_FIRST_ROW = 55
FT8_LIST_ROW_HEIGHT = 44
FT8_SWIPE_MIN = 28
FT8_TX_MESSAGE_TOP = 100
FT8_TX_MESSAGE_STEP = 22
FT8_TX_LOCATOR_MESSAGE = 1
FT8_TX_SIMULATE = (16, 270, 148, 312)
FT8_TX_SEND = (157, 270, 319, 312)
FT8_TX_STOP = (328, 270, 464, 312)
FT8_TX_AUTO = (250, 12, 365, 44)
FT8_TX_SETUP = (320, 49, 464, 76)
FT8_TX_CHAT = (16, 49, 153, 76)
CHAT_OLDER = (16,270,148,312)
CHAT_NEWER = (157,270,319,312)
FT8_SETUP_FOLLOW = (16, 54, 233, 95)
FT8_SETUP_SLOT = (247, 54, 464, 95)
FT8_SETUP_DOWN = (16, 108, 110, 150)
FT8_SETUP_UP = (125, 108, 219, 150)
FT8_SETUP_AUTOLOG = (247, 108, 464, 150)
FT8_SETUP_LOG = (16, 165, 219, 208)
FT8_SETUP_EXPORT = (247, 165, 464, 208)
FT8_SETUP_TX_ENABLE = (247, 215, 464, 252)
FT8_SETUP_REPEAT = (16, 215, 233, 252)
FT8_SETUP_AUTO_TX = (16, 280, 233, 315)
FT8_SETUP_TONE_HINT = (247, 280, 464, 315)
FT8_CALL = re.compile(r"(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]+(?:/[A-Z0-9]+)?")
FT8_STANDARD_CALL = re.compile(r"(?:[A-Z]|[0-9][A-Z]|[A-Z][A-Z0-9])[0-9][A-Z]{1,3}(?:/[PR])?")
FT8_GRID = re.compile(r"[A-R]{2}[0-9]{2}")
LOCATOR_BUTTON = (258, 12, 362, 44)
CALLSIGN_BUTTON = (138, 12, 251, 44)
LOCATOR_PREVIEW = (350, 240, 463, 259)
LOCATOR_ACTIONS = {
    "Cancella": (14, 260, 121, 299), "⌫": (128, 260, 235, 299),
    "Annulla": (242, 260, 349, 299), "Salva": (356, 260, 463, 299),
}
BANDS = (
    ("1.8", 1900000, 1840000), ("3.5", 3550000, 3573000),
    ("5.3", 5354000, 5357000),
    ("7", 7074000, 7074000), ("10", 10136000, 10136000),
    ("14", 14074000, 14074000), ("18", 18100000, 18100000),
    ("21", 21074000, 21074000), ("24", 24915000, 24915000),
    ("28", 28074000, 28074000), ("40", 40000000, 40680000),
    ("50", 50000000, 50313000), ("70", 70000000, 70154000),
)


class Touch:
    def __init__(self):
        device, = glob.glob("/dev/input/by-path/platform-*.spi-cs-1-event")
        self.fd = os.open(device, os.O_RDONLY | os.O_NONBLOCK)
        self.x = self.y = None
        self.pressed = False
        self.started = 0.0
        self.origin = None

    def taps(self, gestures=False):
        try:
            data = os.read(self.fd, 64 * TOUCH_EVENT.size)
        except BlockingIOError:
            return
        for seconds, micros, kind, code, value in TOUCH_EVENT.iter_unpack(data):
            if kind == 3 and code == 0:
                self.x = value
            elif kind == 3 and code == 1:
                self.y = value
            elif kind == 0 and code == 0 and self.pressed and self.origin is None:
                if self.x is not None and self.y is not None:
                    self.origin = (self.x, self.y)
            elif kind == 1 and code == 330:
                stamp = seconds + micros / 1e6
                was_pressed = self.pressed
                self.pressed = bool(value)
                if value and not was_pressed:
                    self.started = stamp
                    self.origin = None
                if not value and was_pressed and self.x is not None and self.y is not None:
                    if gestures:
                        yield (*(self.origin or (self.x, self.y)), self.x, self.y)
                    else:
                        yield self.x, self.y, stamp - self.started


def calibrate(points):
    basis = np.array([(x, y, 1) for x, y in points], dtype=float)
    if abs(np.linalg.det(basis)) < 100000:
        raise ValueError("Punti touch troppo vicini")
    return np.linalg.solve(basis, np.array(TARGETS))


def calibration_screen(index):
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    out.rounded_rectangle((63, 107, 417, 186), radius=12, fill=CARD, outline=BORDER)
    x, y = TARGETS[index]
    out.ellipse((x-14, y-14, x+14, y+14), outline=PALETTE[2], width=2)
    out.line((x-18, y, x+18, y), fill=PALETTE[2], width=2)
    out.line((x, y-18, x, y+18), fill=PALETTE[2], width=2)
    out.text((240, 136), f"{tr('Calibrazione touch')} {index+1}/3", font=TITLE_FONT, fill=PALETTE[3], anchor="mm")
    out.text((240, 166), tr("Tocca la croce con lo stilo e rilascia"), font=SMALL, fill=PALETTE[4], anchor="mm")
    return image


def post(path, payload, timeout=4):
    data = json.dumps(payload).encode()
    request = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def toggle_cw_ai(state):
    if state.get("mode") in ("CW", "CWR") and (state.get("cwAi") or state.get("transmitting") is False):
        post("/cw-ai", {"enabled": not bool(state.get("cwAi"))})


def step_vfo(delta, state):
    size = min(abs(delta), 100000)
    if abs(delta) <= 2000000:
        path = "/step"
        payload = {"size": size, "count": delta // size}
    elif state.get("rfHz") is None:
        path = "/tune"
        payload = {"hz": state["hz"] + delta}
    else:
        raise ValueError("Passo non disponibile in TRV")
    result = post(path, payload)
    return result if path == "/step" else json.loads(fetch("/state")[0])


def center_rtty(state, x):
    if (not state.get("hz") or state.get("rfHz") is not None
            or state.get("transmitting") or state.get("ft8TxBusy")):
        return ""
    left, _, right, _ = RTTY_PLOT
    selected = int((x-left)*3000/(right-left) + .5)
    center = MARK_HZ + state.get("rttyShift", 170) // 2
    offset = (center-selected) * (-1 if state["mode"] == "RTTYR" else 1)
    hz = state["hz"] + offset
    if not 30_000 <= hz <= 74_800_000:
        return tr("Frequenza fuori intervallo")
    try:
        post("/tune", {"hz": hz, "digital": state["mode"]})
    except OSError:
        return tr("Comando non completato")
    return f"{selected} → {center} Hz · VFO {offset:+d} Hz"


def inside(rect, x, y):
    left, top, right, bottom = rect
    return left <= x < right and top <= y < bottom


def fit_text(text, font, width):
    if font.getlength(text) <= width:
        return text
    while text and font.getlength(text + "…") > width:
        text = text[:-1]
    return text + "…"


def page_header(out, title, width=234):
    out.rounded_rectangle((8, 6, 472, 48), radius=8, fill=CARD)
    out.line((16, 18, 16, 36), fill=PALETTE[2], width=2)
    out.text((25, 27), fit_text(tr(title), TITLE_FONT, width), font=TITLE_FONT, fill=PALETTE[3], anchor="lm")


def button(out, rect, caption, detail=None, pressed=False):
    left, top, right, bottom = rect
    center = (left + right) / 2
    out.rounded_rectangle(rect, radius=6, fill=ACTIVE if pressed else PALETTE[1],
                          outline=ACTIVE_BORDER if pressed else BORDER, width=2 if pressed else 1)
    label = fit_text(tr(caption), CONTROL_FONT, right - left - 8)
    if detail is None:
        out.text((center, (top + bottom) / 2), label, font=CONTROL_FONT, fill=PALETTE[3], anchor="mm")
    else:
        out.text((center, top + 16), label, font=CONTROL_FONT, fill=PALETTE[3], anchor="mm")
        out.text((center, bottom - 13), detail, font=SMALL, fill=PALETTE[2], anchor="mm")


def boot_language_screen():
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    page_header(out, "IC-7300 DYE-Controller V"+VERSION, width=438)
    out.text((240, 75), tr("Lingua del pannello"), font=TITLE_FONT, fill=PALETTE[3], anchor="mm")
    active = current_language()
    for code, (left, top, right, bottom) in LANGUAGE_BUTTONS.items():
        center = (left+right)//2
        out.rounded_rectangle((left,top,right,bottom), radius=7, fill=ACTIVE if code == active else CARD,
                              outline=ACTIVE_BORDER if code == active else BORDER)
        image.paste(flag_image(code,38,25),(center-19,top+9))
        out.text((center,bottom-19),LANGUAGES[code],font=SMALL,fill=PALETTE[3],anchor="mm")
    button(out, BOOT_OPEN, "Apri pannello")
    button(out, BOOT_CALIBRATE, "Calibra touch")
    return image


MARINE_MODES = ("NAVTEX", "DSC", "WXFAX")
MODE_GROUPS = (
    ("Voce", (("SSB auto", "SSB"), ("USB", "USB"), ("LSB", "LSB"), ("AM", "AM"), ("FM", "FM"))),
    ("CW e RTTY", (("CW", "CW"), ("CW-R", "CWR"), ("RTTY", "RTTY"), ("RTTY-R", "RTTYR"))),
    ("Decoder digitali", (("FT8", "FT8"), ("FT4", "FT4"), ("WSPR", "WSPR"), ("SSTV", "SSTV"), ("MSK144", "MSK144"), ("JS8Call", "JS8"), ("APRS", "APRS"), ("RPR", "RPR"))),
    ("MARINE RX", tuple((mode, mode) for mode in MARINE_MODES)),
)


def band_mode(state):
    if state.get("sstv"):
        return "SSTV"
    mode = state.get("mode")
    return mode if mode in RTTY_MODES else state.get("digitalMode")


class JS8ChatScreen:
    CLOSE = (383, 10, 464, 42)
    OLDER = (313, 10, 377, 42)
    NEWER = (244, 10, 307, 42)
    SIMULATE = (222, 273, 351, 306)
    PREPARE = (358, 273, 463, 306)
    CONFIRM_SIM = (16, 209, 218, 254)
    CONFIRM_RF = (231, 209, 463, 254)
    REVIEW_BACK = (16, 261, 161, 303)
    SYMBOLS = (385,104,463,131)
    GATEWAYS = (((16,280,149,311),"APRS GRID","grid"),
                ((158,280,291,311),"APRS CMD","cmd"),
                ((300,280,463,311),"SOTA","sota"))

    def __init__(self, peer=None):
        self.peer = peer
        self.draft = ""
        self.status = ""
        self.page = 0
        self.symbols = False
        self.detail = None
        self.review = None

    def keys(self):
        layout = ("1234567890", "QWERTYUIOP", "ASDFGHJKL?", "ZXCVBNM.,/")
        if self.symbols:
            layout = ("1234567890", ":;!@+-=()&", "{}[]<>/*?#", ".,'_%$^~|")
        for row, keys in enumerate(layout):
            for column, key in enumerate(keys):
                x = 16 + column * 45
                y = 137 + row * 33
                yield (x, y, x + 42, y + 30), key
        yield (16,273,102,306), "⌫"
        yield (110,273,215,306), "Spazio"

    @staticmethod
    def peers(state):
        return list(dict.fromkeys(row["call"] for row in reversed(state.get("js8Chat", []))
                                  if row["direction"] == "RX" or row["call"] == "@APRSIS"))

    def history(self, state):
        return [row for row in state.get("js8Chat", []) if row["call"] == self.peer]

    def tx_action(self, data):
        try:
            return post("/js8-tx", data, timeout=15 if data.get("action") == "prepare" else 4)
        except urllib.error.HTTPError as error:
            try:
                self.status = json.load(error).get("message") or "Operazione non riuscita"
            except ValueError:
                self.status = "Operazione non riuscita"
        except (OSError, ValueError):
            self.status = "Operazione non riuscita"
        return None

    def tap(self, x, y, state):
        if self.review:
            if inside(self.REVIEW_BACK,x,y) or inside(self.CLOSE,x,y):
                self.review = None
                return True
            simulate = inside(self.CONFIRM_SIM,x,y)
            rf = state.get("js8TxRfAvailable") and inside(self.CONFIRM_RF,x,y)
            if simulate or rf:
                result = self.tx_action({"action":"confirm","token":self.review["token"],
                                         "simulation":simulate,"load":bool(rf)})
                if result:
                    self.review = None
                    self.status = result["message"]
            return True
        if self.detail is not None:
            if inside(self.CLOSE, x, y):
                self.detail = None
            return True
        if inside(self.CLOSE, x, y):
            return False
        total = len(self.history(state)) if self.peer else len(self.peers(state))
        size = 3 if self.peer else 12
        if inside(self.OLDER, x, y) and (self.page + 1) * size < total:
            self.page += 1
        elif inside(self.NEWER, x, y) and self.page:
            self.page -= 1
        elif self.peer is None:
            template = next((kind for rect, _, kind in self.GATEWAYS if inside(rect,x,y)), None)
            if template:
                try:
                    draft = post("/js8-chat", {"template": template})
                except (OSError, ValueError):
                    self.status = "Modello gateway non disponibile"
                else:
                    self.peer, self.draft, self.page = draft["call"], draft["text"], 0
                return True
            for rect, call in self.peer_buttons(state):
                if inside(rect, x, y):
                    self.peer, self.page = call, 0
                    break
        elif 16 <= x < 463 and 44 <= y < 102:
            visible = list(reversed(self.history(state)))[self.page*3:(self.page+1)*3]
            index = int((y-44)//20)
            if index < len(visible):
                self.detail = list(reversed(visible))[index]
        elif inside(self.SYMBOLS, x, y):
            self.symbols = not self.symbols
        elif inside(self.PREPARE,x,y):
            if state.get("js8TxBusy"):
                result = self.tx_action({"action":"cancel"})
                if result:
                    self.status = result["message"]
            elif self.draft.strip():
                self.review = self.tx_action({"action":"prepare","call":self.peer,"text":self.draft})
        elif inside(self.SIMULATE, x, y) and self.draft.strip():
            try:
                result = post("/js8-chat", {"call": self.peer, "text": self.draft})
            except urllib.error.HTTPError as error:
                try:
                    self.status = json.load(error).get("message") or "Simulazione non completata"
                except ValueError:
                    self.status = "Simulazione non completata"
            except (OSError, ValueError):
                self.status = "Simulazione non completata"
            else:
                self.draft, self.page, self.status = "", 0, result["message"]
        else:
            for rect, key in self.keys():
                if inside(rect, x, y):
                    if key == "⌫":
                        self.draft = self.draft[:-1]
                    elif len(self.draft) < 120:
                        self.draft += " " if key == "Spazio" else key
                    self.status = ""
                    break
        return True

    def peer_buttons(self, state):
        for i, call in enumerate(self.peers(state)[self.page*12:(self.page+1)*12]):
            x, y = 16 + (i % 3) * 150, 65 + (i // 3) * 54
            yield (x,y,x+143,y+47), call

    def draw(self, state):
        image = Image.new("RGB", SIZE, PALETTE[0])
        out = ImageDraw.Draw(image)
        page_header(out, "Chat JS8Call" + (f" · {self.peer}" if self.peer else ""))
        button(out, self.CLOSE, "Indietro" if self.detail else "Chiudi")
        if self.review:
            plan = self.review
            out.text((16,57),f"{plan['hz']/1e6:.3f} MHz · {plan['speed']} · {plan['frames']} trame · {plan['tone']} Hz",
                     font=SMALL,fill=PALETTE[3])
            for i,line in enumerate(textwrap.wrap(plan["message"],width=46)):
                out.text((16,85+i*22),line,font=SMALL,fill=PALETTE[4])
            button(out,self.CONFIRM_SIM,"Conferma simulazione",pressed=True)
            if state.get("js8TxRfAvailable"):
                button(out,self.CONFIRM_RF,"Conferma RF su carico")
            button(out,self.REVIEW_BACK,"Indietro")
            if self.status:
                out.text((16,305),fit_text(self.status,SMALL,448),font=SMALL,fill=PALETTE[3])
            return image
        if self.detail:
            row = self.detail
            out.text((16,60),f"{row['utc']} UTC · {row.get('speed') or 'Simulata'}",
                     font=SMALL,fill=PALETTE[3])
            for i, line in enumerate(textwrap.wrap(row["message"],width=46)):
                out.text((16,90+i*23),line,font=SMALL,fill=PALETTE[4])
            return image
        total = len(self.history(state)) if self.peer else len(self.peers(state))
        size = 3 if self.peer else 12
        if self.page:
            button(out, self.NEWER, "Più nuovi")
        if (self.page + 1) * size < total:
            button(out, self.OLDER, "Prima")
        if self.peer is None:
            for rect, peer in self.peer_buttons(state):
                button(out, rect, peer)
            if not total:
                out.text((16,69), "Nessun nominativo ricevuto", font=SMALL, fill=PALETTE[3])
            for rect, label, _ in self.GATEWAYS:
                button(out, rect, label)
            return image
        visible = list(reversed(self.history(state)))[self.page*3:(self.page+1)*3]
        for i, row in enumerate(reversed(visible)):
            y = 45 + i*20
            badge = row.get("speed", "RX") if row["direction"] == "RX" else row["direction"]
            out.text((16,y), f"{row['utc']} {badge}", font=SMALL, fill=PALETTE[3])
            out.text((139,y), fit_text(row["message"],SMALL,321), font=SMALL, fill=PALETTE[4])
        out.rounded_rectangle((16,104,463,131),radius=6,fill="#0b1821",outline="#426783")
        out.text((23,111),fit_text(self.draft[-46:] or "Scrivi la risposta",SMALL,325),
                 fill=PALETTE[4],font=SMALL)
        out.text((375,112),str(len(self.draft)),anchor="ra",fill=PALETTE[3],font=SMALL)
        button(out, self.SYMBOLS, "ABC" if self.symbols else "Simboli")
        for rect, key in self.keys():
            button(out, rect, key)
        button(out, self.SIMULATE, "Simula risposta", pressed=bool(self.draft.strip()))
        button(out,self.PREPARE,"Annulla TX" if state.get("js8TxBusy") else "TX JS8")
        status = state.get("js8TxStatus") if state.get("js8TxBusy") else self.status
        if status:
            out.text((16,307),fit_text(status,SMALL,448),font=SMALL,fill=PALETTE[3])
        return image


def menu_items(menu, digital):
    if menu in ("Wait Sync", "Parti subito"):
        immediate = menu == "Parti subito"
        modes = SSTV_RX_MODES[1:] if immediate else SSTV_RX_MODES
        return [(mode if mode != "Auto" else "Auto · VIS/Sync", "/sstv-sync",
                 {"mode": mode, "immediate": immediate}) for mode in modes]
    if menu == "Velocità JS8Call":
        return [((f"{speed} · {period} s" if period else speed), "/js8-speed", {"speed": speed})
                for speed, (_, period) in ic7300_js8.SPEEDS.items()]
    if menu == "Profilo WSPR":
        return [(p, "/wspr-profile", {"profile": p}) for p in ("Fast", "Standard")]
    if menu == "Tono CW":
        return [(f"{hz} Hz", "/cw-pitch", {"hz": hz}) for hz in range(500, 901, 50)]
    if menu == "Filtro":
        return [(f"FIL{number}", "/filter", {"filter": number}) for number in (1, 2, 3)]
    if menu == "TRV":
        return [(str(mhz), "/tune", {"hz": 28000000, "trv": mhz})
                for mhz in (144, 432, 1296, 2320, 5760, 10368, 24048)]
    extra = [(label, None, None) for label in ("GENE", "TRV", "F-INP")]
    if digital in ("FT4", "WSPR", "SSTV", "MSK144"):
        presets = {"FT4": FT4_BANDS, "WSPR": WSPR_BANDS, "SSTV": SSTV_BANDS, "MSK144": MSK144_BANDS}[digital]
        return [(label, "/tune", {"hz": hz, "digital": digital}) for label, hz in presets] + extra
    if digital in ic7300_aprs.PRESETS:
        return [(f"{label} · {hz/1e6:.6f}", "/tune", {"hz":hz,"digital":digital})
                for label,hz in ic7300_aprs.PRESETS[digital]] + extra
    if digital == "JS8":
        return [(label,"/tune",{"hz":hz,"digital":"JS8"}) for label,hz in ic7300_js8.PRESETS] + extra
    if digital in RTTY_MODES:
        return [(label, "/tune", {"hz": hz, "digital": digital}) for label, hz in RTTY_BANDS] + extra
    ft8 = digital == "FT8"
    return [(label, "/tune", {"hz": digital if ft8 else normal, "usb": ft8})
            for label, normal, digital in BANDS] + extra


def mode_rows():
    """Both displays route a tap through the same 480x320 hit rectangles."""
    for row, (title, modes) in enumerate(MODE_GROUPS):
        step = 452 // len(modes)
        y = 68 + row*60
        cells = []
        for col, (caption, mode) in enumerate(modes):
            x = 14 + col*step
            # A decoder selection opens a view. Tuning is a separate action.
            path = None if mode in MARINE_MODES else "/mode"
            cells.append(((x, y, x+step-5, y+39), (caption, path, {"mode": mode})))
        yield title, cells


def menu_grid(menu, digital):
    if menu == "Modo":
        for _, cells in mode_rows():
            yield from cells
        return
    for index, item in enumerate(menu_items(menu, digital)):
        x = 14 + (index % 4) * 114
        y = 55 + (index // 4) * 58
        yield (x, y, x+108, y+50), item


def menu_screen(menu, digital, status, marine_mode=None):
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    title = "RTTY" if digital in RTTY_MODES else digital
    page_header(out, f"Selezione banda {title}" if menu == "Banda" and title else menu)
    button(out, MENU_CLOSE, "Chiudi")
    if menu == "Modo":
        for title, cells in mode_rows():
            out.text((14, cells[0][0][1]-17), tr(title), font=SMALL, fill=PALETTE[4])
    for rect, (caption, path, payload) in menu_grid(menu, digital):
        detail = display_mhz(payload["hz"]) if menu == "Banda" and digital and path == "/tune" else None
        if menu == "Modo" and CONTROL_FONT.getlength(tr(caption)) > rect[2]-rect[0]-8:
            button(out, rect, "")
            out.text(((rect[0]+rect[2])/2, (rect[1]+rect[3])/2), tr(caption),
                     font=SMALL, fill=PALETTE[3], anchor="mm")
        else:
            button(out, rect, caption, detail, pressed=menu=="Modo" and caption==marine_mode)
    if status:
        out.text((16, 297), fit_text(status, SMALL, 448), font=SMALL, fill=WARNING)
    return image


def frequency_keys():
    for i, key in enumerate(("1", "2", "3", "⌫", "4", "5", "6", "Cancella", "7", "8", "9", "OK", ".", "0")):
        x, y = 14 + (i % 4) * 114, 87 + (i // 4) * 51
        yield (x, y, x + 108, y + 46), key


def frequency_hz(value):
    if re.fullmatch(r"[0-9]{1,2}(?:\.[0-9]{1,6})?", value):
        mhz, _, fraction = value.partition(".")
        hz = int(mhz) * 1_000_000 + int(fraction.ljust(6, "0"))
        if 30_000 <= hz <= 74_800_000:
            return hz
    raise ValueError("Inserisci da 0.030 a 74.800 MHz")


def frequency_screen(menu, value, status):
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    page_header(out, menu)
    button(out, MENU_CLOSE, "Indietro")
    out.rounded_rectangle((14, 53, 465, 80), radius=5, fill=CARD, outline=BORDER)
    out.text((24, 66), f"{value or '—'} MHz", font=MEDIUM, fill=PALETTE[2], anchor="lm")
    for rect, key in frequency_keys():
        button(out, rect, key)
    if status:
        out.text((16, 297), status[:60], font=SMALL, fill="#ffb28e")
    return image


def is_cq(row):
    words = row[3].split(maxsplit=1)
    return bool(words and words[0] == "CQ")


def directed_ft8(state, message):
    words = [word.strip("<>").upper() for word in message.split()]
    own = state.get("callsign")
    return words[1:] if state.get("ft8") and own and len(words) >= 2 and words[0] == own and words[1] != own else []


def ft8_rows(state, cq_only):
    rows = state.get("messages", [])
    return [row for row in rows if is_cq(row) or directed_ft8(state, row[3])] if cq_only and state.get("digitalMode") != "WSPR" else rows


def ft8_swipe_page(page, row_count, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    if not inside(FT8_LIST_BODY, *start) or abs(dy) < FT8_SWIPE_MIN or abs(dy) <= abs(dx):
        return page
    last_page = max(0, (row_count - 1) // FT8_PAGE_ROWS)
    return max(0, min(last_page, page + (1 if dy < 0 else -1)))


def ft8_reply(snapshot, row):
    db, _, tone, message, *_ = row
    words = message.split()
    directed = directed_ft8(snapshot, message)
    selection, stage, received = FT8_TX_LOCATOR_MESSAGE, "report", ""
    if directed:
        if len(directed) != 2:
            return None
        call, tail = directed
        if FT8_GRID.fullmatch(tail) and tail != "RR73":
            selection, stage = 2, "ack"
        elif re.fullmatch(r"[+-][0-9]{2}", tail):
            selection, stage, received = 3, "final", tail
        elif re.fullmatch(r"R[+-][0-9]{2}", tail):
            selection, stage, received = 4, "73", tail[1:]
        elif tail in ("RRR", "RR73"):
            selection, stage = 5, "done"
        elif tail == "73":
            selection, stage = None, "done"
        else:
            return None
    elif is_cq(row) and len(words) >= 2:
        index = 2 if re.fullmatch(r"[A-Z]{1,4}|[0-9]{3}", words[1]) else 1
        call = words[index].strip("<>") if index < len(words) else ""
    else:
        return None
    if not FT8_CALL.fullmatch(call) or FT8_GRID.fullmatch(call) or len(call) > 11:
        return None
    own = (snapshot.get("callsign") or "").upper()
    locator = (snapshot.get("locator") or "").upper()[:4]
    slot = snapshot.get("slot") or ""
    if not FT8_CALL.fullmatch(own) or own == call or len(own) > 11:
        raise ValueError("Imposta un nominativo FT8 valido.")
    if not FT8_GRID.fullmatch(locator):
        raise ValueError("Imposta il locator FT8 prima di rispondere.")
    if not re.fullmatch(r"\d{2}:\d{2}:(00|15|30|45)", slot):
        raise ValueError("UTC dello slot ricevuto non disponibile.")
    tone, db = int(tone), int(db)
    limits = snapshot.get("ft8TxToneLimits")
    if not limits:
        raise ValueError("Banda TX USB-D in attesa di lettura CI-V.")
    low, high = limits
    follow = low <= tone <= high
    if not -50 <= db <= 49 or (not follow and not directed):
        raise ValueError(f"Tono o rapporto fuori intervallo TX ({low}–{high} Hz).")
    parity = "odd" if int(slot[-2:]) % 30 == 0 else "even"
    now = dt.datetime.now(dt.timezone.utc)
    start = dt.datetime.combine(now.date(), dt.time.fromisoformat(slot), dt.timezone.utc)
    if start > now + dt.timedelta(seconds=15):
        start -= dt.timedelta(days=1)
    grid = words[-1] if FT8_GRID.fullmatch(words[-1]) and words[-1] != "RR73" else ""
    try:
        post("/ft8-peer", {"call":call,"hz":snapshot.get("hz"),"tone":tone})
    except (OSError,ValueError):
        pass
    return {
        "call": call, "own": own, "locator": locator, "slot": slot, "db": db,
        "hz": snapshot.get("hz"), "tone": tone if follow else min(high,max(low,1500)), "parity": parity, "last_slot": slot, "stage": stage,
        "cq_tone": tone, "follow_tone": follow, "repeat": True, "auto_tx": True, "start": start.isoformat(timespec="seconds")[:-6], "grid": grid,
        "messages": ft8_messages(call, own, locator, db),
        "directed": bool(directed), "selection": selection, "received": received,
        "chat_start": int(start.timestamp()), "chat_initial": message,
        "rf_hz": snapshot.get("rfHz") or snapshot.get("hz"),
    }


def ft8_messages(call, own, locator, db):
    head = " ".join(value if FT8_STANDARD_CALL.fullmatch(value) else f"<{value}>" for value in (call, own))
    return (f"CQ {own} {locator}", f"{head} {locator}", f"{head} {db:+03d}",
            f"{head} R{db:+03d}", f"{head} RR73", f"{head} 73")


def advance_ft8_reply(reply, state):
    slot = state.get("slot") or ""
    if (reply["stage"] == "done" or not state.get("ft8") or state.get("mode") != "PKTUSB"
            or state.get("hz") != reply["hz"] or state.get("rfHz") is not None
            or slot == reply["last_slot"] or not re.fullmatch(r"\d{2}:\d{2}:(00|15|30|45)", slot)):
        return None
    rx_parity = "even" if int(slot[-2:]) % 30 == 0 else "odd"
    if rx_parity == reply["parity"]:
        return None
    for row in state.get("messages", []):
        words = [word.removeprefix("<").removesuffix(">") for word in row[3].split()]
        if len(words) != 3 or words[:2] != [reply["own"], reply["call"]]:
            continue
        tail = words[2]
        stage = reply["stage"]
        if stage == "report" and re.fullmatch(r"[+-][0-9]{2}", tail):
            db = int(row[0])
            if not -50 <= db <= 49:
                continue
            reply["db"] = db
            reply["messages"] = ft8_messages(reply["call"], reply["own"], reply["locator"], db)
            step, selection = "final", 3
        elif stage in ("report", "ack", "final") and re.fullmatch(r"R[+-][0-9]{2}", tail):
            step, selection = "73", 4
        elif stage == "final" and tail in ("RRR", "RR73"):
            step, selection = "done", 5
        elif stage in ("final", "73") and tail == "73":
            step, selection = "done", None
        else:
            continue
        if re.fullmatch(r"R?[+-][0-9]{2}", tail):
            reply["received"] = tail.removeprefix("R")
        reply["stage"], reply["last_slot"] = step, slot
        return selection, f"RX {slot} UTC · {tail} da {reply['call']}"
    return None


def start_directed_ft8(reply, state):
    selection = reply["selection"]
    limits = state.get("ft8TxToneLimits")
    if (reply["directed"] and selection is not None and reply["follow_tone"] and reply["auto_tx"]
            and limits and limits[0] <= reply["tone"] <= limits[1]
            and state.get("ft8") and state.get("mode") == "PKTUSB" and state.get("ft8TxEnabled")
            and not any(state.get(key) for key in ("ft8TxBusy", "ft8TxNextSlot", "transmitting", "rfHz"))
            and state.get("slot") == reply["slot"] and state.get("hz") == reply["hz"]):
        return ft8_tx_request(reply, selection, "send")
    return ""


def ft8_tx_request(reply, message, action):
    payload = {"action": action}
    if action not in ("stop", "enable", "disable"):
        text = reply["messages"][message]
        repeat = reply.get("repeat",False) and text.split()[-1] not in ("RRR","RR73","73")
        auto = reply.get("auto_tx",False) and text.split()[-1] not in ("RRR","73")
        payload.update(text=text, tone=reply["tone"], hz=reply["hz"], parity=reply["parity"], repeat=repeat, auto=auto)
    request = urllib.request.Request(BASE + "/ft8-tx", json.dumps(payload).encode(),
                                     {"Content-Type": "application/json", "Origin": BASE})
    with urllib.request.urlopen(request, timeout=6) as result:
        if action == "wav":
            wav = result.read()
            if result.headers.get_content_type() != "audio/wav" or wav[8:12] != b"WAVE":
                raise ValueError("Il server non ha restituito un WAV valido.")
            save_ft8_export("ft8-risposta.wav", wav)
            print(f"WAV FT8 simulato · {payload['text']} · tono {reply['tone']} Hz · "
                  f"rapporto RX {reply['db']:+03d} dB · CQ {reply['slot']} UTC", flush=True)
            return "WAV salvato in Downloads/ft8-risposta.wav"
        return json.load(result)["message"]


def adjust_ft8_tone(reply, state, tone):
    limits = state.get("ft8TxToneLimits")
    if not limits or not limits[0] <= tone <= limits[1]:
        raise ValueError("Tono fuori dalla banda TX USB-D confermata.")
    if state.get("transmitting"):
        raise ValueError("Tono bloccato durante ON AIR.")
    if state.get("ft8TxBusy"):
        payload = {"action": "tone", "tone": tone}
        req = urllib.request.Request(BASE + "/ft8-tx", json.dumps(payload).encode(),
                                     {"Content-Type": "application/json", "Origin": BASE})
        with urllib.request.urlopen(req, timeout=6) as result:
            message = json.load(result)["message"]
    else:
        message = f"Tono TX · {tone} Hz"
    reply["tone"] = tone
    return message


def save_ft8_export(name, data):
    directory = Path.home() / "Downloads"
    directory.mkdir(exist_ok=True)
    (directory / name).write_bytes(data)


def save_touch_qso(reply, state, auto=False):
    start = dt.datetime.fromisoformat(reply["start"]).replace(tzinfo=dt.timezone.utc).timestamp()
    proof = next((tx for tx in reversed(state.get("ft8RecentTx", []))
                  if tx["hz"] == reply["hz"] and tx["slot"] >= start
                  and re.fullmatch(r"R?[+-][0-9]{2}", tx["text"].split()[-1])
                  and [word.strip("<>") for word in tx["text"].split()[:2]] == [reply["call"], reply["own"]]), None)
    received = reply.get("received", "")
    if auto and (not proof or not received):
        return None
    data = dict(call=reply["call"], start=reply["start"], hz=reply["hz"], grid=reply["grid"], received=received)
    if auto:
        data.update(auto=True, txSlot=proof["slot"])
    elif proof:
        data["sent"] = proof["text"].split()[-1].removeprefix("R")
    return post("/ft8-log", data)["message"]


def ft8_setup_screen(reply, auto_log, status, tx_enabled=False):
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    page_header(out, "Impostazioni FT8 TX")
    button(out, MENU_CLOSE, "Indietro")
    button(out, FT8_SETUP_FOLLOW, "Segui tono CQ", pressed=reply["follow_tone"])
    button(out, FT8_SETUP_SLOT, "UTC " + ("15 / 45" if reply["parity"] == "odd" else "00 / 30"))
    button(out, FT8_SETUP_DOWN, "−10 Hz")
    button(out, FT8_SETUP_UP, "+10 Hz")
    button(out, FT8_SETUP_AUTOLOG, "Log auto", pressed=auto_log)
    button(out, FT8_SETUP_LOG, "Registra QSO")
    button(out, FT8_SETUP_EXPORT, "Esporta log .adi")
    button(out, FT8_SETUP_TX_ENABLE, "Disabilita TX RF" if tx_enabled else "Abilita TX RF", pressed=tx_enabled)
    button(out, FT8_SETUP_REPEAT, "Ripeti · max 3 invii", pressed=reply.get("repeat",False))
    button(out, FT8_SETUP_AUTO_TX, "TX sequenza auto", pressed=reply.get("auto_tx",False))
    hint = reply.get("tone_suggestion")
    label = f"Usa {hint['tone']} Hz" if hint else "Suggerisci tono libero"
    button(out, FT8_SETUP_TONE_HINT, label, detail=f"Tono TX {reply['tone']} Hz")
    guide = "Indietro → Avvia TX → Conferma TX" if tx_enabled else "Attiva il TX RF per usare Avvia TX."
    for i, line in enumerate(textwrap.wrap((status + " · " if status else "") + guide, 58)[:2]):
        out.text((16,256+i*15),line,font=SMALL,fill=PALETTE[4])
    return image


def ft8_tx_screen(reply, state, message, confirm, status, auto_advance):
    background, _, mint, white, muted = PALETTE
    image = Image.new("RGB", SIZE, background)
    out = ImageDraw.Draw(image)
    next_slot = state.get("ft8TxNextSlot")
    page_header(out, f"Risposta FT8 · {reply['call']}", width=215)
    button(out, FT8_TX_AUTO, "Avanza auto", pressed=auto_advance)
    button(out, MENU_CLOSE, "Indietro")
    button(out, FT8_TX_CHAT, "Conversazione")
    out.text((163, 57), f"RX {reply['slot']} UTC", font=SMALL, fill=white)
    button(out, FT8_TX_SETUP, "Impostazioni TX")
    parity = "15 / 45" if reply["parity"] == "odd" else "00 / 30"
    out.text((16, 82), f"Tono {reply['tone']} Hz · Rapporto {reply['db']:+03d} dB · TX {parity} UTC",
             font=SMALL, fill=muted)
    for index, option in enumerate(reply["messages"]):
        y = FT8_TX_MESSAGE_TOP + index * FT8_TX_MESSAGE_STEP
        selected = index == message
        out.rounded_rectangle((16, y, 464, y+20), radius=4, fill=ACTIVE if selected else CARD,
                              outline=ACTIVE_BORDER if selected else BORDER)
        out.text((24, y+1), option, font=MEDIUM, fill=white)
    if confirm == "check-send":
        out.text((16, 237), "Conferma di prova · TX RF disattivato", font=MEDIUM, fill=mint)
    elif confirm:
        repeat = reply.get("repeat") and reply["messages"][message].split()[-1] not in ("RRR","RR73","73")
        auto = reply.get("auto_tx") and reply["messages"][message].split()[-1] not in ("RRR","73")
        question = "Confermi TX auto" if auto else "Confermi fino a 3 invii" if repeat else "Confermi un solo slot"
        out.text((16, 237), f"{question} su {format_vfo(reply['hz'])} MHz?", font=MEDIUM, fill=mint)
    elif status and not (state.get("ft8Tx") and (state.get("ft8TxBusy") or
                         status.startswith(("Ripetizione FT8 attiva", "Sequenza TX automatica attiva", "Annullamento TX")))):
        for index, line in enumerate(textwrap.wrap(status, 58)[:1 if next_slot else 2]):
            out.text((16, 233 + 15*index), line, font=SMALL, fill=mint)
    elif state.get("ft8Tx"):
        out.text((16, 237), str(state["ft8Tx"])[:60], font=SMALL, fill=muted)
    elif not state.get("ft8TxEnabled"):
        out.text((16, 237), "TX RF spento · tocca per aprire le impostazioni", font=SMALL, fill=muted)
    if next_slot:
        tone = state.get("ft8TxTone")
        detail = f" · {tone} Hz" if tone else ""
        out.text((16, 253), f"Prossimo slot TX · {next_slot} UTC{detail}", font=SMALL, fill=mint)
    if message is not None:
        button(out, FT8_TX_SIMULATE, "Salva WAV")
    if state.get("ft8TxBusy"):
        if state.get("transmitting"):
            out.rounded_rectangle(FT8_TX_SEND, radius=5, fill="#8c263a", outline="#ff8293")
            l, t, r, b = FT8_TX_SEND
            out.text(((l+r)//2,(t+b)//2), "ON AIR", font=CONTROL_FONT, fill=white, anchor="mm")
        else:
            button(out, FT8_TX_SEND, "TX WAIT", pressed=True)
    elif message is not None:
        label = "Conferma TX" if confirm else "Avvia TX"
        if confirm == "check-send":
            label = "Conferma prova"
        elif not confirm and not state.get("ft8TxEnabled"):
            label = "TX RF spento"
        button(out, FT8_TX_SEND, label)
    if state.get("ft8TxBusy") or confirm:
        button(out, FT8_TX_STOP, "Annulla TX")
    return image


def ft8_chat_rows(reply, state):
    initial = (reply["chat_start"], "RX", reply["cq_tone"], reply["chat_initial"])
    rows = [initial]
    for key, direction in (("ft8RecentRx", "RX"), ("ft8RecentTx", "TX")):
        expected = [reply["own"], reply["call"]] if direction == "RX" else [reply["call"], reply["own"]]
        for entry in state.get(key, ()):
            if entry["hz"] != reply["rf_hz"] or entry["slot"] < reply["chat_start"]:
                continue
            calls = [word.strip("<>") for word in entry["text"].split()[:2]]
            item = (entry["slot"], direction, entry.get("tone"), entry["text"])
            if calls == expected and not (item[0:2] == initial[0:2] and item[3] == initial[3]):
                rows.append(item)
    return sorted(rows, key=lambda row: row[0])


def ft8_chat_screen(reply, state):
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    page_header(out, f"QSO · {reply['call']}")
    button(out, MENU_CLOSE, "Indietro")
    rows = ft8_chat_rows(reply, state)
    end = max(0, len(rows) - 6*reply["chat_page"])
    for index, (slot, direction, tone, message) in enumerate(rows[max(0,end-6):end]):
        y = 52 + index*35
        stamp = dt.datetime.fromtimestamp(slot, dt.timezone.utc).strftime("%H:%M:%S")
        out.rounded_rectangle((14,y,466,y+32), radius=4, fill=CARD)
        color = PALETTE[2] if direction == "RX" else WARNING
        out.text((22,y+3), f"{stamp} UTC  {direction}  {str(tone)+' Hz' if tone is not None else '—'}", font=SMALL, fill=color)
        out.text((22,y+17), fit_text(message, SMALL, 432), font=SMALL, fill=PALETTE[3])
    if end > 6:
        button(out, CHAT_OLDER, "Precedenti")
    if reply["chat_page"]:
        button(out, CHAT_NEWER, "Successivi")
    if state.get("ft8TxBusy"):
        button(out, FT8_TX_STOP, "Annulla TX")
    return image


def ft8_worked_call(message, worked):
    if not worked:
        return ""
    words = message.strip().split()
    if len(words) < 2:
        return ""
    index = 1
    if words[0] == "CQ" and re.fullmatch(r"[A-Z]{1,4}|[0-9]{3}", words[1]):
        index = 2
    call = words[index].strip("<>").upper() if index < len(words) else ""
    return call if call in worked else ""


FT8_WORKED_RED = "#ff8585"


def draw_worked_message(out, xy, message, call, font, color, anchor=None):
    if not call:
        out.text(xy, message, font=font, fill=color, anchor=anchor)
        return
    x, y = xy
    pattern = rf"(?<![A-Z0-9/])({re.escape(call)})(?![A-Z0-9/])"
    for index, chunk in enumerate(re.split(pattern, message, maxsplit=1, flags=re.I)):
        out.text((x, y), chunk, font=font,
                 fill=FT8_WORKED_RED if index == 1 else color, anchor=anchor)
        x += font.getlength(chunk)


def draw_ft8_table(image, rows, slot, top, row_height, font, columns, wspr=False, worked=None):
    _, _, mint, white, _ = PALETTE
    out = ImageDraw.Draw(image)
    headers = ("UTC", "dB", "DT", "MHz", "Beacon · Potenza", "Paese", "km") if wspr else ("UTC", "dB", "DT", "Hz", "Messaggio", "Paese", "km")
    for x, label in zip(columns, headers):
        out.text((x, top), tr(label), font=font, fill=white)
    for index, row in enumerate(rows, start=1):
        db, dt, audio_hz, message, country, _, flag, distance = row
        y = top + index * row_height
        out.line((14, y, 465, y), fill=BORDER)
        positions = list(columns)
        if flag:
            with Image.open(io.BytesIO(base64.b64decode(flag))) as icon:
                image.paste(icon.convert("RGB"), (positions[5], y+4))
            positions[5] += 16
        if wspr:
            value, _, unit = message.rpartition(" ")
            message = value.replace(" dBm · ", "dBm/") + unit
            fields = message.split()
            if len(fields) == 3 and font.getlength(message) > columns[5]-columns[4]-2:
                message = f"{fields[0]} {fields[-1]}"
        else:
            message = message.strip()
        worked_call = ft8_worked_call(message, worked)
        if worked_call:
            out.ellipse((positions[4],y+3,positions[4]+5,y+8), fill=FT8_WORKED_RED)
            positions[4] += 9
        values = (slot, db, dt, audio_hz, message, country or "—", distance if distance is not None else "—")
        for x, limit, value in zip(positions, (*columns[1:], 465), values):
            label = str(value)
            if font.getlength(label) > limit - x - 2:
                while label and font.getlength(label + "…") > limit - x - 2:
                    label = label[:-1]
                label += "…"
            color = mint if is_cq(row) else white
            draw_worked_message(out, (x, y+1), label, worked_call if x == positions[4] else "",
                                font, color)


def ft8_screen(state, page, cq_only, notice=""):
    background, _, mint, white, muted = PALETTE
    image = Image.new("RGB", SIZE, background)
    out = ImageDraw.Draw(image)
    rows = ft8_rows(state, cq_only)
    slot = state.get("slot") or "—"
    page_header(out, f"{state.get('digitalMode') or 'FT8'} RX", width=105)
    wspr = state.get("digitalMode") == "WSPR"
    cq_only = cq_only and not wspr
    count = f"{sum(is_cq(row) for row in rows)} CQ · {sum(bool(directed_ft8(state, row[3])) for row in rows)} A te" if cq_only else f"{len(rows)} {tr('beacon ricevuti' if wspr else 'messaggi')}"
    hint = " · Tocca CQ o A te" if state.get("ft8") else ""
    out.text((16, 42), notice or f"{slot} UTC · {count}{hint}", font=TABLE_FONT, fill=muted)
    if not wspr:
        button(out, CALLSIGN_BUTTON, "Nominativo")
    button(out, LOCATOR_BUTTON, "Locator")
    button(out, MENU_CLOSE, "Chiudi")
    first = page * FT8_PAGE_ROWS
    for index, row in enumerate(rows[first:first + FT8_PAGE_ROWS]):
        db, dt, audio_hz, message, country, _, flag, distance = row
        y = FT8_LIST_FIRST_ROW + index * FT8_LIST_ROW_HEIGHT
        color = mint if is_cq(row) else white
        directed = directed_ft8(state, message)
        out.rounded_rectangle((12,y,467,y+41), radius=5, fill=ACTIVE if directed else CARD if index % 2 == 0 else background)
        worked = state.get("ft8WorkedToday") if state.get("ft8") else None
        worked_call = ft8_worked_call(message, worked)
        if worked_call or directed:
            label = "A te · Già collegato oggi" if worked_call and directed else "A te" if directed else "Già collegato oggi"
            out.text((459, y+5), label, font=SMALL, fill=FT8_WORKED_RED if worked_call else ACTIVE_BORDER, anchor="ra")
            message = fit_text(message.strip(), MEDIUM, 430 - out.textlength(label, font=SMALL))
        if any(v.strip("<>") in state.get("ft8AG",[]) for v in message.split()):message += " · eQSL"
        draw_worked_message(out, (16, y+3), message.strip(), worked_call, MEDIUM, color)
        out.text((16, y+24), f"{db} dB   DT {dt}   {audio_hz} {'MHz' if wspr else 'Hz'}", font=SMALL, fill=muted)
        if flag:
            with Image.open(io.BytesIO(base64.b64decode(flag))) as icon:
                image.paste(icon.convert("RGB"), (206, y+26))
        out.text((225, y+24), (country or "—")[:22], font=SMALL, fill=color)
        if distance is not None:
            out.text((465, y+24), f"{distance} km", font=SMALL, fill=muted, anchor="ra")
    if page:
        button(out, FT8_PREVIOUS, "▲ Indietro")
    if first + FT8_PAGE_ROWS < len(rows):
        button(out, FT8_NEXT, "▼ Avanti")
    if cq_only and not rows:
        out.text((16, 80), "Nessun CQ in questo slot", font=SMALL, fill=muted)
    if not wspr:
        button(out, FT8_CQ_ONLY, "Solo CQ", pressed=cq_only)
    if state.get("ft8"):
        button(out, FT8_GLOBE, "Globo")
    out.text((466, 44), f"{page+1}/{max(1, (len(rows)+FT8_PAGE_ROWS-1)//FT8_PAGE_ROWS)}",
             font=SMALL, fill=white, anchor="ra")
    return image


def globe_xy(x, y):
    return 125 + 106*x, 166 + 106*y


def rbn_gesture(presenter, touch, transform, release=False):
    """Use calibrated 1024x600 positions before dispatching ordinary taps."""
    if (presenter is None or not presenter.rbn or not presenter.rbn.map_on
            or transform is None or touch.origin is None or touch.x is None or touch.y is None):
        return False
    start = np.array([*touch.origin, 1]) @ transform
    end = np.array([touch.x, touch.y, 1]) @ transform
    return presenter.rbn_drag(start, end, release)


def globe_drag_view(camera, start, end):
    sx, sy = start
    x, y = end
    dx, dy = x-sx, y-sy
    if math.hypot(sx-125, sy-166) > 116 or math.hypot(dx, dy) < 2 or min(x, y) < 0:
        return None
    lat, lon = camera
    degrees = 300 / 212
    return (round(max(-90, min(90, lat+dy*degrees)), 1), round((lon-dx*degrees+180)%360-180, 1))


@lru_cache(maxsize=3)
def globe_screen(locator, slot, serialized, cq_only, camera, selected, show_links=False):
    state = dict(locator=locator, slot=slot, messages=json.loads(serialized), ft8=True)
    origin, spots = ic7300_globe.points(state, cq_only)
    map_data = ic7300_globe.globe(origin, spots, *camera, selected, show_links)
    background, _, mint, white, muted = PALETTE
    image = Image.new("RGB", SIZE, background)
    out = ImageDraw.Draw(image)
    page_header(out, "Globo FT8", width=132)
    button(out, GLOBE_CLOSE, "×")
    colors = map_data["colors"]
    out.ellipse((19, 60, 231, 272), fill=colors["sea"], outline=colors["rim"])
    for ring in map_data["land"]:
        out.polygon([globe_xy(x, y) for x, y in ring], fill=colors["land"])
    for key, color, width in (("grid", colors["grid"], 1), ("coast", colors["coast"], 1),
                              ("connections", "#adff83", 1), ("route", "#dcffb8", 2)):
        for x, y, a, b in map_data[key]:
            out.line((*globe_xy(x, y), *globe_xy(a, b)), fill=color, width=width)
    if map_data["home"]:
        x, y = globe_xy(*map_data["home"][:2])
        out.ellipse((x-4, y-4, x+4, y+4), fill="#ffcd74")
    for spot in map_data["spots"]:
        x, y = globe_xy(spot["x"], spot["y"])
        radius = 7 if spot["index"] == selected else 4
        out.ellipse((x-radius, y-radius, x+radius, y+radius), fill=mint if spot["cq"] else "#87d9ff",
                    outline=white if spot["index"] == selected else CARD)
        if spot["flag"]:
            flag = globe_flag(spot["flag"], (10, 7))
            image.paste(flag, (round(x)-5, round(y)-3))
    for area, _, label in GLOBE_TURNS:
        button(out, area, label)
    button(out, GLOBE_CENTER, "Centra")
    button(out, GLOBE_CQ_ONLY, "Only CQ", pressed=cq_only)
    button(out, GLOBE_LINKS, "Collegamenti", pressed=show_links)
    if show_links and origin is None:
        out.text((250, 213), "Imposta il locator", font=SMALL, fill=muted)
    out.text((250, 71), f"{slot or '—'} UTC", font=MEDIUM, fill=white)
    out.text((250, 98), f"{len(map_data['spots'])}/{map_data['count']} spot"
             + (" · Solo CQ" if cq_only else ""), font=SMALL, fill=muted)
    if selected is not None and 0 <= selected < len(spots):
        spot = spots[selected]
        name_x = 250
        if spot["flag"]:
            image.paste(globe_flag(spot["flag"], (22, 14)), (250, 142))
            name_x = 279
        out.text((name_x, 139), spot["call"], font=TITLE_FONT, fill=mint if spot["cq"] else white)
        out.text((250, 165), f"{spot['grid']} · {spot['db']} dB", font=MEDIUM, fill=white)
        if spot["km"] is not None:
            out.text((250, 190), f"{spot['km']} km", font=MEDIUM, fill=white)
    else:
        out.text((250, 140), "Tocca uno spot" if spots else "Nessuno spot con locator", font=SMALL, fill=muted)
    return image, map_data["spots"]


@lru_cache(maxsize=192)
def globe_flag(encoded, size):
    with Image.open(io.BytesIO(base64.b64decode(encoded))) as picture:
        return picture.convert("RGB").resize(size, Image.Resampling.BILINEAR)


def locator_keys(callsign=False):
    columns, width = (10, 45) if callsign else (9, 50)
    keys = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" + ("/" if callsign else "")
    for index, char in enumerate(keys):
        x = 14 + (index % columns) * width
        y = 80 + (index // columns) * 42
        yield (x, y, x+width-4, y+37), char


def locator_screen(value, status, callsign=False):
    image = Image.new("RGB", SIZE, PALETTE[0])
    out = ImageDraw.Draw(image)
    page_header(out, "Nominativo FT8" if callsign else "Locator FT8")
    out.rounded_rectangle((14, 51, 465, 76), radius=5, fill=CARD, outline=BORDER)
    out.text((23, 63), value or "—", font=MEDIUM, fill=PALETTE[3], anchor="lm")
    out.text((150, 63), "Fino a 11 caratteri" if callsign else "4 o 6 caratteri · es. JN45AC", font=SMALL, fill=PALETTE[4], anchor="lm")
    for rect, char in locator_keys(callsign):
        button(out, rect, char)
    for label, rect in LOCATOR_ACTIONS.items():
        button(out, rect, label)
    if status:
        out.text((15, 302), fit_text(status, SMALL, 448), font=SMALL, fill=WARNING)
    return image


class WifiScreen:
    networks_per_page = 5
    previous = (13, 275, 123, 310)
    next = (356, 275, 467, 310)
    scan = (169, 275, 310, 310)
    hotspot_button = (250, 12, 365, 44)
    controls = {
        "ABC": (14, 241, 97, 275), "abc": (105, 241, 188, 275),
        "123/!": (196, 241, 279, 275), "⌫": (287, 241, 370, 275),
        "Spazio": (378, 241, 467, 275),
        "Reti": (14, 279, 142, 314), "Verifica": (153, 279, 294, 314),
        "Salva": (305, 279, 467, 314),
    }

    def __init__(self):
        self.rows = []
        self.selected = None
        self.password = ""
        self.layout = "abc"
        self.page = 0
        self.status = ""
        self.hotspot = False
        self.edit_name = False
        self.refresh_client()
        try:
            self.rows = ic7300_wifi.networks()
        except (OSError, subprocess.SubprocessError):
            self.status = "Elenco Wi-Fi non disponibile"

    def refresh_client(self):
        try:
            self.client = ic7300_wifi.client_status()
        except (OSError, ValueError, subprocess.SubprocessError):
            self.client = ("", "", "")

    def grid(self):
        chars = {"abc": string.ascii_lowercase + string.digits,
                 "ABC": string.ascii_uppercase + string.digits,
                 "123/!": string.punctuation + "0123"}[self.layout]
        for index, char in enumerate(chars):
            x = 14 + (index % 9) * 50
            top, stride, height = (97, 35, 31) if self.hotspot else (81, 39, 35)
            y = top + (index // 9) * stride
            yield (x, y, x+46, y+height), char

    def network_rows(self):
        first = self.page * self.networks_per_page
        for index, row in enumerate(self.rows[first:first + self.networks_per_page]):
            y = 92 + index * 34
            yield (14, y, 466, y+30), row

    def wifi_controls(self):
        controls = self.controls.copy()
        if not self.hotspot:
            controls["Connetti"] = controls.pop("Verifica")
        return controls

    def tap(self, x, y):
        if inside(MENU_CLOSE, x, y):
            self.password = ""
            return False
        if self.selected is None:
            if inside(self.hotspot_button, x, y):
                self.selected = {"ssid": "IC-7300", "security": "wpa-psk"}
                self.hotspot = True
                self.edit_name = False
                self.status = ""
            elif inside(self.previous, x, y):
                self.page = max(0, self.page-1)
            elif inside(self.next, x, y) and (self.page+1)*self.networks_per_page < len(self.rows):
                self.page += 1
            elif inside(self.scan, x, y):
                self.refresh_client()
                try:
                    self.rows = ic7300_wifi.networks(scan=True)
                    self.page = 0
                    self.status = ""
                except (OSError, subprocess.SubprocessError):
                    self.status = "Scansione Wi-Fi non riuscita"
            else:
                self.selected = next((row for rect, row in self.network_rows() if inside(rect, x, y)), None)
            return True
        action = next((label for label, rect in self.wifi_controls().items() if inside(rect, x, y)), None)
        if action in ("ABC", "abc", "123/!"):
            self.layout = action
        elif action == "⌫":
            if self.edit_name:
                self.selected["ssid"] = self.selected["ssid"][:-1]
            else:
                self.password = self.password[:-1]
        elif action == "Reti":
            self.password = ""
            self.selected = None
            self.hotspot = False
            self.edit_name = False
            self.status = ""
        elif action == "Connetti":
            try:
                self.status = ic7300_wifi.connect_client(
                    self.selected["ssid"], self.selected["security"], self.password)
                self.password = ""
                self.selected = None
                self.refresh_client()
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                self.status = str(error) if isinstance(error, ValueError) else "Connessione non riuscita"
        elif action in ("Verifica", "Salva"):
            try:
                self.status = ic7300_wifi.save(self.selected["ssid"], self.selected["security"],
                                              self.password, test=action == "Verifica", hotspot=self.hotspot)
                if action == "Salva":
                    self.password = ""
                    self.selected = None
                    self.hotspot = False
                    self.edit_name = False
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                self.status = str(error) if isinstance(error, ValueError) else "Salvataggio non riuscito"
        elif self.hotspot and inside(self.hotspot_button, x, y):
            self.edit_name = not self.edit_name
            self.status = ""
        elif self.edit_name and len(self.selected["ssid"]) < 32:
            char = " " if action == "Spazio" else next((char for rect, char in self.grid()
                                                       if inside(rect, x, y)), "")
            self.selected["ssid"] += char
        elif len(self.password) < 64:
            if action == "Spazio":
                self.password += " "
            else:
                self.password += next((char for rect, char in self.grid() if inside(rect, x, y)), "")
        return True

    def draw(self):
        image = Image.new("RGB", SIZE, PALETTE[0])
        out = ImageDraw.Draw(image)
        page_header(out, "Hotspot Wi-Fi" if self.hotspot else "Configurazione Wi-Fi", width=218)
        button(out, MENU_CLOSE, "Chiudi")
        if self.selected is None:
            button(out, self.hotspot_button, "Hotspot")
            ssid, ip, url = self.client
            if ssid:
                out.text((15, 45), f"Attiva: {ssid}", font=SMALL, fill=PALETTE[2])
                out.text((15, 60), f"IP assegnato: {ip}" if ip else "IP in attesa", font=SMALL, fill=PALETTE[4])
                if url:
                    out.text((15, 75), f"Web: {url}", font=SMALL, fill=PALETTE[2])
            else:
                out.text((15, 45), "Wi-Fi client · Nessuna rete attiva", font=SMALL, fill=PALETTE[4])
            for rect, row in self.network_rows():
                button(out, rect, row["ssid"][:34] + (" · attiva" if row["active"] else ""))
            if self.page:
                button(out, self.previous, "Indietro")
            if (self.page+1)*self.networks_per_page < len(self.rows):
                button(out, self.next, "Avanti")
            button(out, self.scan, "Aggiorna reti")
            if self.status:
                out.text((15, 266), self.status[:63], font=SMALL, fill=PALETTE[2])
        else:
            if self.hotspot:
                button(out, self.hotspot_button, "Password" if self.edit_name else "Nome")
            out.text((16, 44), ("SSID: " if self.hotspot else "") + self.selected["ssid"][:48],
                     font=SMALL, fill=PALETTE[2] if self.edit_name else PALETTE[4])
            secret = "•" * min(25, len(self.password))
            caption = "Modifica nome hotspot" if self.edit_name else "Password: " + secret
            out.text((16, 58), self.status[:62] if self.status else caption,
                     font=SMALL, fill=PALETTE[3])
            if self.hotspot:
                out.text((16, 76), ic7300_wifi.HOTSPOT_PANEL_URL, font=SMALL, fill=PALETTE[2])
            for rect, char in self.grid():
                button(out, rect, char)
            for label, rect in self.wifi_controls().items():
                button(out, rect, label)
        return image


def log_ft8_page(state, page, cq_only):
    rows = ft8_rows(state, cq_only)
    first = page * FT8_PAGE_ROWS
    last = min(len(rows), first + FT8_PAGE_ROWS)
    view = "Solo CQ" if cq_only else "Tutti"
    if rows:
        print(f"Lista FT8 · {view} · slot {state['slot']} · righe {first+1}–{last}/{len(rows)} · "
              f"ultima riga: {rows[last-1][3].strip()}", flush=True)
    else:
        print(f"Lista FT8 · {view} · slot {state['slot']} · 0 messaggi", flush=True)


def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=1.5) as response:
        return response.read(), response.headers


class DXScreen:
    BAND = (14, 53, 125, 83)
    MODE = (132, 53, 250, 83)
    SOURCE = (257, 53, 356, 83)
    HISTORY = (363, 53, 466, 83)
    MINUTES = (5,10,15,30,60,180,360)
    LABELS = ("5 min","10 min","15 min","30 min","1 h","3 h","6 h")
    SOURCES = (((14, 58, 466, 96), "auto", "G6NHU-2 / EA4RCH-5"),
               ((14, 108, 466, 146), "summit", "DX Summit"),
               ((14, 158, 466, 196), "manual", "Manuale"))
    HOST = (14, 56, 466, 88)
    PORT = (14, 92, 466, 124)
    ERASE = (14, 259, 143, 296)
    CONNECT = (295, 259, 466, 296)
    PREV = (14, 278, 107, 313)
    NEXT = (117, 278, 210, 313)
    TUNE = (230, 278, 466, 313)
    ROW_TOP, ROW_HEIGHT, ROWS = 112, 39, 4

    def __init__(self):
        self.band = self.mode = ""
        self.minutes = 15
        self.data = {}
        self.page = 0
        self.selected = None
        self.status = ""
        self.next_fetch = 0
        self.settings = ""
        self.host = ""
        self.port = "7300"
        self.field = "host"

    def refresh(self):
        now = time.monotonic()
        if now < self.next_fetch:
            return
        self.next_fetch = now + 2
        try:
            raw, _ = fetch("/dx-cluster?" + urlencode(dict(band=self.band, mode=self.mode, minutes=self.minutes)))
            self.data = json.loads(raw)
            self.page = min(self.page, max(0, (len(self.data["spots"])-1)//self.ROWS))
        except (OSError, ValueError):
            self.data["status"] = "DX Cluster non disponibile"

    def tap(self, x, y):
        if self.settings:
            return self.settings_tap(x,y)
        if inside(MENU_CLOSE, x, y):
            return False
        if inside(self.HISTORY,x,y):
            self.minutes = self.MINUTES[(self.MINUTES.index(self.minutes)+1)%len(self.MINUTES)]
            self.page, self.selected, self.next_fetch, self.status = 0, None, 0, ""
            self.refresh()
            return True
        if inside(self.SOURCE,x,y):
            self.settings, self.status = "sources", ""
            return True
        for area, key, values in ((self.BAND, "band", "bands"), (self.MODE, "mode", "modes")):
            if inside(area, x, y):
                choices = [""] + self.data.get(values, [])
                setattr(self, key, choices[(choices.index(getattr(self, key))+1)%len(choices)])
                self.page, self.selected, self.next_fetch, self.status = 0, None, 0, ""
                self.refresh()
                return True
        rows = self.data.get("spots", [])
        if inside(self.PREV, x, y):
            self.page = max(0, self.page-1)
        elif inside(self.NEXT, x, y):
            self.page = min(self.page+1, max(0, (len(rows)-1)//self.ROWS))
        elif inside(self.TUNE, x, y) and self.selected:
            try:
                self.status = post("/dx-tune", {key:self.selected[key] for key in ("hz","call","spotter","utc")})["message"]
                self.selected = None
            except urllib.error.HTTPError as error:
                self.status = json.load(error).get("message", "Sintonia DX non disponibile")
            except (OSError, ValueError):
                self.status = "Sintonia DX non disponibile"
        elif 14 <= x < 467 and self.ROW_TOP <= y < self.ROW_TOP+self.ROWS*self.ROW_HEIGHT:
            index = self.page*self.ROWS+int((y-self.ROW_TOP)//self.ROW_HEIGHT)
            if index < len(rows):
                row = rows[index]
                self.selected = row if row["hz"] <= 74_800_000 else None
                self.status = "" if self.selected else "Frequenza fuori gamma IC-7300"
        return True

    def configure(self, source):
        try:
            payload = {"source":source}
            if source == "manual":
                payload.update(host=self.host,port=int(self.port))
            post("/dx-config",payload)
            self.data = {}
            self.page, self.selected, self.next_fetch, self.settings, self.status = 0, None, 0, "", ""
        except urllib.error.HTTPError as error:
            self.status = json.load(error).get("message","Configurazione DX non disponibile")
        except (OSError,ValueError):
            self.status = "Controlla host e porta del nodo"

    def keyboard(self):
        keys = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-" if self.field == "host" else "0123456789"
        return [((14+i%10*45,130+i//10*31,55+i%10*45,158+i//10*31),key)
                for i,key in enumerate(keys)]

    def settings_tap(self,x,y):
        if inside(MENU_CLOSE,x,y):
            self.settings = "sources" if self.settings=="manual" else ""
            self.status = ""
        elif self.settings=="sources":
            for area, source, _ in self.SOURCES:
                if inside(area,x,y):
                    if source=="manual":
                        config = self.data.get("config",{})
                        self.host, self.port = config.get("host",""), str(config.get("port",7300))
                        self.field, self.settings = "host", "manual"
                    else:
                        self.configure(source)
                    break
        elif inside(self.CONNECT,x,y):
            self.configure("manual")
        elif inside(self.HOST,x,y) or inside(self.PORT,x,y):
            self.field = "host" if inside(self.HOST,x,y) else "port"
        elif inside(self.ERASE,x,y):
            setattr(self,self.field,getattr(self,self.field)[:-1])
        else:
            for area,key in self.keyboard():
                if inside(area,x,y):
                    value=getattr(self,self.field)
                    if len(value)<(253 if self.field=="host" else 5):
                        setattr(self,self.field,value+key.lower())
                    break
        return True

    def draw(self):
        background, _, mint, white, muted = PALETTE
        image = Image.new("RGB", SIZE, background)
        out = ImageDraw.Draw(image)
        page_header(out, "DX Cluster", width=132)
        button(out, MENU_CLOSE, "×")
        if self.settings:
            if self.settings=="sources":
                active=self.data.get("config",{}).get("source")
                for area, source, label in self.SOURCES:
                    button(out,area,label,pressed=active==source)
            else:
                button(out,self.HOST,"Host · "+(self.host[-38:] or "—"),pressed=self.field=="host")
                button(out,self.PORT,"Porta · "+(self.port or "—"),pressed=self.field=="port")
                for area,key in self.keyboard():
                    button(out,area,key)
                button(out,self.ERASE,"Cancella")
                button(out,self.CONNECT,"Connetti")
            out.text((16,303),self.status[:65],font=TABLE_FONT,fill=muted)
            return image
        button(out, self.BAND, "Banda: " + (self.band or "Tutte"), pressed=bool(self.band))
        button(out, self.MODE, "Modo: " + (self.mode or "Tutti"), pressed=bool(self.mode))
        button(out, self.SOURCE, "Sorgente")
        button(out, self.HISTORY, self.LABELS[self.MINUTES.index(self.minutes)], pressed=True)
        status = " · ".join(filter(None,(self.data.get("node"), self.data.get("status", "Connessione"))))
        out.text((16,92), (self.status or status)[:63], font=SMALL, fill=muted)
        rows = self.data.get("spots", [])
        if not rows:
            empty = "Caricamento storico..." if self.data.get("historyPending") else "Storico non disponibile" if self.data.get("historyError") else "Nessuno spot con questi filtri" if self.band or self.mode else "In attesa di spot"
            out.text((16, self.ROW_TOP+8), empty, font=MEDIUM, fill=muted)
        visible = rows[self.page*self.ROWS:(self.page+1)*self.ROWS]
        if any(row.get("estimated") for row in visible) and not self.status:
            out.text((466,92), "* modo stimato", font=SMALL, fill=muted, anchor="ra")
        for index,row in enumerate(visible):
            y = self.ROW_TOP+index*self.ROW_HEIGHT
            selected = row == self.selected
            out.rounded_rectangle((14,y,466,y+36),5,fill=ACTIVE if selected else CARD)
            mode = row["mode"] + ("*" if row.get("estimated") else "")
            out.text((21,y+2),f"{row['utc']}  {row['call']:<13} {row['hz']/1e6:9.6f}  {mode}",
                     font=CONTROL_FONT,fill=mint if selected else white)
            out.text((21,y+19),f"{row['spotter']}  {row['comment']}"[:60],font=TABLE_FONT,fill=muted)
        if self.page:
            button(out,self.PREV,"Indietro")
        if (self.page+1)*self.ROWS < len(rows):
            button(out,self.NEXT,"Avanti")
        if self.selected:
            button(out,self.TUNE,f"Sintonizza {self.selected['hz']/1e6:.6f}",pressed=True)
        return image


def format_vfo(hz):
    digits = str(hz).zfill(7)
    return f"{digits[:-6]}.{digits[-6:-3]}.{digits[-3:]}"


def digit_cells(value):
    digits = format_vfo(value)
    width = VFO_CELL_WIDTH
    for index, character in enumerate(digits):
        x = VFO_X + index * width
        place = 10**sum(char.isdecimal() for char in digits[index+1:]) if character != "." else None
        yield x, x + width, character, place


def digit_step(value, x, y):
    direction = 1 if VFO_UP[0] <= y < VFO_UP[1] else -1 if VFO_DOWN[0] <= y < VFO_DOWN[1] else 0
    for left, right, _, place in digit_cells(value):
        if left <= x < right and place and direction:
            return direction * place
    return None


def header_menu(value, x, y, held):
    for name, rect in (("Modo", MODE_BUTTON), ("Filtro", FILTER_BUTTON), ("Banda", BAND_BUTTON)):
        if inside(rect, x, y):
            return name
    if value and (VFO_UP[1] <= y < VFO_DOWN[0] or held >= .35 and VFO_UP[0] <= y < VFO_DOWN[1]) and any(
        place is not None and place >= 1000000 and left <= x < right
        for left, right, _, place in digit_cells(value)
    ):
        return "Banda"
    return None


def cw_peak_hz(pcm):
    samples = np.frombuffer(pcm, dtype="<i2")
    power = 20 * np.log10(np.maximum(1, np.abs(np.fft.rfft(samples * WINDOW))))
    bin_hz = 12000 / len(samples)
    start, stop = math.ceil(350 / bin_hz), math.floor(1100 / bin_hz)
    band = power[start:stop+1]
    index = start + int(np.argmax(band))
    if power[index] - np.median(band) < 12:
        return None
    before, peak, after = power[index-1:index+2]
    curvature = before - 2*peak + after
    offset = .5*(before - after)/curvature if curvature < 0 else 0
    return round((index + max(-.5, min(.5, offset))) * bin_hz)


def center_cw(state, tone):
    if state.get("transmitting") or state.get("rfHz") is not None:
        return "Centratura CW solo in RX, fuori TRV", False
    if tone is None:
        return "Nessun tono CW netto tra 350 e 1100 Hz", False
    if state.get("cwAfc"):
        if state.get("transmitting") is not False or not state.get("hz"):
            return "AFC in pausa", False
        try:
            result = post("/cw-afc-tone", {"hz": tone, "vfo": state["hz"]})
            return result.get("message", ""), True
        except (OSError, ValueError):
            return tr("Comando non completato"), False
    pitch = state.get("cwPitchHz", 600)
    if abs(tone - pitch) <= 3:
        return f"Tono già centrato a {pitch} Hz", False
    side = state.get("cwSide")
    if side not in ("LSB", "USB"):
        return "Lato CW in attesa di lettura CI-V", False
    sign = 1 if side == "USB" else -1
    target = state["hz"] + sign*(tone - pitch)
    if not 30000 <= target <= 74800000:
        return tr("Frequenza fuori intervallo"), False
    try:
        post("/tune", {"hz": target})
        return f"{tone} → {pitch} Hz", True
    except OSError:
        return tr("Comando non completato"), False


def update_waterfall(pcm, waterfall, *, cw=False, gain=None, pitch=600, held=False):
    samples = np.frombuffer(pcm, dtype="<i2")
    power = 20 * np.log10(np.maximum(1, np.abs(np.fft.rfft(samples * WINDOW))))[:513]
    floor = np.median(power)
    if cw:
        bins = np.fft.rfftfreq(len(samples), 1 / 12000)[:len(power)]
        peak = np.max(power[(bins >= 350) & (bins <= 1100)])
        floor = max(floor, peak - (29 if gain is None else 42))
    if gain is None:
        scaled = (power[FREQUENCY_BINS] - floor + 3) / 42
    else:
        scaled = (power[FREQUENCY_BINS] - floor + 4 + gain) / 44
        if cw:
            excess = np.maximum(0, scaled - .72)
            scaled = np.where(excess > 0, .72 + .26 * (1 - np.exp(-excess / .28)), scaled)
    signal = np.clip(scaled, 0, 1)
    waterfall.paste(waterfall.crop((0, 0, 448, waterfall.height-1)), (0, 1))
    colors = np.stack((signal**2 * 245, signal**1.25 * 220, 22 + signal * 152), axis=-1)
    if cw:
        nearby = np.flatnonzero(abs(bins - pitch) <= 100)
        candidates = nearby[abs(bins[nearby] - pitch) <= 10] if held else nearby
        peak_bin = candidates[np.argmax(power[candidates])]
        neighbors = nearby[abs(bins[nearby] - bins[peak_bin]) >= 30]
        if (len(neighbors) and power[peak_bin] > max(power[peak_bin-1], power[peak_bin+1])
                and power[peak_bin] - np.median(power[neighbors]) >= 7):
            mark = (FREQUENCY_BINS == peak_bin) & (signal >= .12)
            colors[mark] = (255, 195, 55)
    waterfall.paste(Image.fromarray(colors.astype(np.uint8)[None, :, :], "RGB"), (0, 0))
    return signal


class SSTVGallery:
    def __init__(self):
        self.images = []
        self.index = 0
        self.picture = None
        self.status = "Ancora nessuna immagine SSTV"
        try:
            self.images = json.loads(fetch("/sstv-gallery.json")[0])
            if self.images:
                self.load(0)
        except (OSError, ValueError):
            self.status = "Rullino non disponibile"

    def load(self, index):
        self.index = index
        self.picture = None
        entry = self.images[index]
        try:
            with Image.open(io.BytesIO(fetch(entry["url"])[0])) as picture:
                self.picture = picture.convert("RGB")
            self.status = entry["caption"]
        except (OSError, ValueError):
            self.status = "Immagine non disponibile"

    def tap(self, x, y):
        if inside(MENU_CLOSE, x, y):
            return False
        if self.index > 0 and inside(SSTV_PREVIOUS, x, y):
            self.load(self.index - 1)
        if self.index + 1 < len(self.images) and inside(SSTV_NEXT, x, y):
            self.load(self.index + 1)
        return True

    def draw(self):
        image = Image.new("RGB", (480, 320), "#0b1520")
        out = ImageDraw.Draw(image)
        out.text((17, 20), "Rullino SSTV", font=TITLE_FONT, fill="#8fdefd")
        button(out, MENU_CLOSE, "Indietro")
        out.text((17, 51), self.status, font=SMALL, fill="#e8f4ff")
        if self.picture is not None:
            picture = self.picture.copy()
            picture.thumbnail((448, 204), Image.Resampling.LANCZOS)
            image.paste(picture, ((480 - picture.width) // 2, 65))
        if self.images:
            out.text((240, 296), f"{self.index + 1} / {len(self.images)}",
                     anchor="mm", font=CONTROL_FONT, fill="#e8f4ff")
        if self.index > 0:
            button(out, SSTV_PREVIOUS, "Precedente")
        if self.index + 1 < len(self.images):
            button(out, SSTV_NEXT, "Avanti")
        return image


FT8_AUTO_OPEN = (344, 241, 373, 258)
DISPLAY_OFF = (82, 1, 125, 19)

def set_touch_display(on):
    try:
        subprocess.run(["wlopm","--on" if on else "--off","*"],capture_output=True,timeout=2,check=False)
    except (OSError,subprocess.TimeoutExpired):
        pass



RADIO_TOOLS_OPEN=(130,1,206,19)

class RadioToolsScreen:
    def __init__(self):
        self.data={};self.memory={};self.notice="";self.channel=1;self.band=3
        self.bands=["160m","80m","60m","40m","30m","20m","17m","15m","12m","10m","8m","6m","4m"]
        self.points=[];self.confirm=False;self.edit_name=False;self.name="";self.real_scan=False;self.scan_confirm=False;self.request("read");self.request("swr",band=self.bands[self.band])
    def request(self,action,**kw):
        try:
            d=post("/radio-tools",dict(action=action,**kw))
            if "selected" in d:self.data=d
            if "channel" in d:self.memory=d
            if "points" in d:self.points=d["points"];self.real_scan=not d.get("simulated",True)
            self.notice=f"Memoria M{d['channel']:02d} richiamata" if action=="recall" else f"Memoria M{d['channel']:02d} letta" if action=="memory" else "OK"
            print(f"Touch radio-tools {action}: {d}",flush=True)
        except (OSError,ValueError) as e:self.notice=str(e)
    def tap(self,x,y,state):
        if self.edit_name:
            if inside(MENU_CLOSE,x,y) or inside(LOCATOR_ACTIONS["Annulla"],x,y):self.edit_name=False
            elif inside(LOCATOR_ACTIONS["Salva"],x,y):self.edit_name=False
            elif inside(LOCATOR_ACTIONS["Cancella"],x,y):self.name=""
            elif inside(LOCATOR_ACTIONS["⌫"],x,y):self.name=self.name[:-1]
            else:self.name=(self.name+next((c for a,c in locator_keys(True) if inside(a,x,y)),""))[:10]
            return True
        scan=state.get("swrScan") or {}
        if inside(MENU_CLOSE,x,y):return False
        if inside((212,120,326,150),x,y):
            if scan.get("running"):
                self.request("swr-cancel");self.scan_confirm=False
            elif self.scan_confirm:
                self.request("swr-start",band=self.bands[self.band],load="antenna",confirmed=True)
                self.scan_confirm=False
            elif self.bands[self.band] in ("40m","6m"):self.scan_confirm=True
            else:self.notice="RF reale solo 40 e 6m"
            return True
        if scan.get("running"):return True
        for rect,action,args in [
            ((12,82,110,113),"select",dict(vfo="A")),((116,82,214,113),"select",dict(vfo="B")),
            ((220,82,340,113),"split",dict(on=not self.data.get("split"))),
            ((346,82,468,113),"read",{}),
            ((12,155,100,184),"memory",dict(channel=self.channel)),
            ((106,155,200,184),"recall",dict(channel=self.channel))]:
            if inside(rect,x,y):self.request(action,**args);return True
        if inside((206,155,326,184),x,y):
            if self.confirm:self.request("save",channel=self.channel,name=self.name or f"MEM {self.channel:02d}",confirmed=True);self.confirm=False
            else:self.confirm=True
        elif inside((12,120,75,150),x,y):self.channel=max(1,self.channel-1);self.confirm=False
        elif inside((145,120,208,150),x,y):self.channel=min(99,self.channel+1);self.confirm=False
        elif inside((330,155,468,184),x,y):self.edit_name=True
        elif inside((330,120,468,150),x,y):self.band=(self.band+1)%len(self.bands);self.request("swr",band=self.bands[self.band])
        elif inside((12,49,60,78),x,y) and self.data.get("selected"):self.request("frequency",hz=self.data["selected"]-100,selected=True)
        elif inside((180,49,226,78),x,y) and self.data.get("selected"):self.request("frequency",hz=self.data["selected"]+100,selected=True)
        elif inside((250,49,296,78),x,y) and self.data.get("other"):self.request("frequency",hz=self.data["other"]-100,selected=False)
        elif inside((420,49,468,78),x,y) and self.data.get("other"):self.request("frequency",hz=self.data["other"]+100,selected=False)
        return True
    def draw(self,state):
        image=Image.new("RGB",SIZE,PALETTE[0]);out=ImageDraw.Draw(image)
        page_header(out,"VFO A/B · MEM · SWR");button(out,MENU_CLOSE,"Chiudi")
        if self.edit_name:
            out.text((16,56),"Nome memoria: "+self.name,font=MEDIUM,fill=PALETTE[3])
            for rect,char in locator_keys(True):button(out,rect,char)
            for label,rect in LOCATOR_ACTIONS.items():button(out,rect,label)
            return image
        scan=state.get("swrScan") or {}
        if scan.get("running") or (self.real_scan and scan) or (scan and not getattr(self,"shown_scan",False)):
            self.real_scan=True;self.points=scan.get("points",[]);
            if not getattr(self,"shown_scan",False) or scan.get("running"):self.band=self.bands.index(scan.get("band","40m"))
            self.shown_scan=True
        button(out,(212,120,326,150),"Annulla RF" if scan.get("running") else "Conf. RF "+self.bands[self.band] if self.scan_confirm else "Scan RF "+self.bands[self.band],pressed=bool(scan.get("running") or self.scan_confirm))
        button(out,(330,155,468,184),self.name or "Nome memoria")
        for left,key,label in ((12,"selected","RX"),(250,"other","TX" if self.data.get("split") else "ALT")):
            button(out,(left,49,left+46,78),"-");button(out,(left+170,49,left+216,78),"+")
            hz=self.data.get(key)
            out.text((left+108,63),f"{hz/1e6:.6f}" if hz else "—",font=MEDIUM,fill=PALETTE[2],anchor="mm")
            out.text((left+108,43),label,font=SMALL,fill=PALETTE[3],anchor="mm")
        for r,t,p in [((12,82,110,113),"VFO A",self.data.get("vfo")=="A"),((116,82,214,113),"VFO B",self.data.get("vfo")=="B"),((220,82,340,113),"SPLIT",self.data.get("split")),((346,82,468,113),"Aggiorna",False),((12,120,75,150),"-",False),((145,120,208,150),"+",False),((330,120,468,150),self.bands[self.band]+" SWR",False),((12,155,100,184),"Leggi",False),((106,155,200,184),"Richiama",False),((206,155,326,184),"Conferma" if self.confirm else "Salva VFO",self.confirm)]:
            button(out,r,t,pressed=p)
        out.text((110,135),f"M {self.channel:02d}",font=MEDIUM,fill=PALETTE[3],anchor="mm")
        m=self.memory; msg="Memoria vuota" if m.get("empty") else (f"{m.get('channel')} {m.get('name')} {m.get('hz',0)/1e6:.6f} {m.get('mode')}" if m else "Leggi memoria")
        out.text((12,190),fit_text(msg+" · "+self.notice,SMALL,450),font=SMALL,fill=PALETTE[3])
        label="SWR REALE "+scan.get("band","40m")+" · "+str(len(self.points))+" punti" if self.real_scan else "SWR · SIMULAZIONE"
        if self.scan_confirm:label="Conferma RF · antenna, 0%, tuner OFF"
        out.text((12,210),label,font=CONTROL_FONT,fill=PALETTE[2])
        peak=max((p[1] for p in self.points),default=1)
        top=1.5 if self.real_scan and peak<=1.4 else 2.5 if self.real_scan and peak<=2.4 else 4
        def sy(value):return 290-(min(top,value)-1)*63/(top-1)
        for i in range(4):
            value=1+i*(top-1)/3;y=sy(value)
            out.line((42,y,465,y),fill="#29465a");out.text((12,y),f"{value:.2f}",font=SMALL,fill=PALETTE[3],anchor="lm")
        if self.real_scan:
            low,high=(50,52) if scan.get("band")=="6m" else (7,7.2)
            previous=None
            for point in self.points:
                x=42+(point[0]-low)*423/(high-low);y=sy(point[1])
                if previous and point[0]-previous[0]<(high-low)/7:out.line((42+(previous[0]-low)*423/(high-low),sy(previous[1]),x,y),fill="#75dfb7",width=2)
                out.ellipse((x-3,y-3,x+3,y+3),fill="#75dfb7");previous=point
            for point in scan.get("skipped",[]):
                x=42+(point["hz"]/1e6-low)*423/(high-low);out.rectangle((x-2,286,x+2,290),fill="#c9a96f")
            out.text((42,297),f"{low:.3f}",font=SMALL,fill=PALETTE[3]);out.text((465,297),f"{high:.3f} MHz",font=SMALL,fill=PALETTE[3],anchor="ra")
            self.notice=scan.get("status","") + (" · RX" if scan.get("rx") else "")
            if self.points:self.notice+=f" · SWR {min(p[1] for p in self.points):.2f}–{peak:.2f} · Indic."
        elif self.points:
            out.line([(42+i*423/40,290-(p[1]-1)*21) for i,p in enumerate(self.points)],fill="#75dfb7",width=2)
            out.text((42,297),str(self.points[0][0]),font=SMALL,fill=PALETTE[3]);out.text((465,297),str(self.points[-1][0])+" MHz",font=SMALL,fill=PALETTE[3],anchor="ra")
        out.text((12,310),fit_text(self.notice,SMALL,450),font=SMALL,fill=PALETTE[3])
        return image

class FT8AutoScreen:
    def __init__(self,state):
        self.settings=dict(state.get("ft8AutoSettings") or dict(autoCQ=True,hunt=False,maxCQ=10,retry=3,tone=1500,parity="even"))
        self.notice=""
        self.confirm=""

    def request(self,action,**extra):
        try:
            self.notice=post("/ft8-auto",dict(action=action,**self.settings,**extra)).get("message","")
        except (OSError,ValueError) as error:
            self.notice=str(error)

    def tap(self,x,y,state):
        if inside(MENU_CLOSE,x,y):return False
        for area,key in (((14,50,120,83),"autoCQ"),((125,50,234,83),"hunt")):
            if inside(area,x,y):self.settings[key]=not self.settings[key];return True
        for area,key,limit in (((239,50,345,83),"maxCQ",50),((350,50,466,83),"retry",20)):
            if inside(area,x,y):self.settings[key]=self.settings[key]%limit+1;return True
        if inside((14,88,125,120),x,y):
            self.settings["parity"]="odd" if self.settings["parity"]=="even" else "even"
        elif inside((130,88,235,120),x,y):self.settings["tone"]=max(305,self.settings["tone"]-10)
        elif inside((240,88,345,120),x,y):self.settings["tone"]=min(2650,self.settings["tone"]+10)
        elif inside((350,88,466,120),x,y):self.request("configure")
        elif inside((14,125,155,158),x,y):self.request("simulate")
        elif inside((160,125,310,158),x,y):
            if self.confirm=="start":self.request("start");self.confirm=""
            elif state.get("ft8TxEnabled") and not state.get("ft8TxBusy"):self.confirm="start"
            else:self.notice="Abilita TX RF nelle impostazioni"
        elif inside((315,125,466,158),x,y):self.request("stop");self.confirm=""
        return True

    def draw(self,state):
        image=Image.new("RGB",SIZE,PALETTE[0]);out=ImageDraw.Draw(image)
        page_header(out,"Automazione FT8")
        button(out,MENU_CLOSE,"Indietro")
        s=self.settings
        button(out,(14,50,120,83),"Auto CQ",pressed=s["autoCQ"])
        button(out,(125,50,234,83),"Hunt CQ",pressed=s["hunt"])
        button(out,(239,50,345,83),f"CQ {s['maxCQ']}")
        button(out,(350,50,466,83),f"Retry {s['retry']}")
        button(out,(14,88,125,120),"00/30" if s["parity"]=="even" else "15/45")
        button(out,(130,88,235,120),f"− {s['tone']}")
        button(out,(240,88,345,120),f"+ {s['tone']}")
        button(out,(350,88,466,120),"Salva")
        button(out,(14,125,155,158),"Simula QSO")
        button(out,(160,125,310,158),"Conferma TX" if self.confirm=="start" else "Avvia Auto CQ")
        button(out,(315,125,466,158),"Annulla TX")
        a=state.get("ft8Automation") or {}
        for y,line in [(161,self.notice or a.get("status","Pronto")),(177,f"QSO {a.get('count',0)} / {state.get('ft8AutoTotal',0)} · Retry {a.get('attempts',0)}/{s['retry']}"),
                       (193,"Coda: "+(", ".join(a.get("queue",[])) or "—")+" · Accodati: "+(", ".join(a.get("queued",[])) or "—"))]:
            out.text((14,y),fit_text(line,SMALL,450),font=SMALL,fill=PALETTE[3])
        for i,row in enumerate(a.get("chat",[])[-4:]):
            out.text((14,210+i*12),fit_text(f"{row['utc']} {row['direction']} {row['tone']} Hz {row['message']}",SMALL,450),font=SMALL,fill=PALETTE[2])
        return image


MSK_TX_OPEN = (365, 237, 422, 256)


class MSKTxScreen:
    def __init__(self, state, row=None, slot=None):
        self.period = 15
        self.parity = "even"
        self.auto = self.retry = self.call_first = self.log_auto = True
        self.max_attempts = 3
        self.watchdog = 600
        self.settings = False
        self.confirm = False
        self.notice = ""
        self.messages = []
        self.index = int(row is not None)
        self.slot = slot
        other = ""
        if row:
            words = row[3].split()
            other = words[-2] if len(words) >= 3 and words[-1][:2].isalpha() and words[-1][2:4].isdigit() else words[-1]
            other = other.strip("<>")
        self.pick_parity()
        try:
            self.messages = self.request("generate", state, other=other,
                                         report=max(-50, min(49, int(row[0]))) if row else 0)["messages"]
        except (ValueError, OSError) as error:
            self.notice = str(error)

    def pick_parity(self):
        if self.slot:
            self.parity = "even" if (int(self.slot[-2:]) // self.period) % 2 else "odd"

    def request(self, action, state, **extra):
        payload = dict(action=action, period=self.period, parity=self.parity,
                       fixture=action=="simulate", auto=self.auto, retry=self.retry, callFirst=self.call_first, logAuto=self.log_auto, maxAttempts=self.max_attempts, watchdog=self.watchdog, hz=state.get("hz"),
                       text=self.messages[self.index] if self.messages else "", **extra)
        req = urllib.request.Request(BASE + "/msk-tx", json.dumps(payload).encode(),
                                     {"Content-Type": "application/json", "Origin": BASE})
        try:
            with urllib.request.urlopen(req, timeout=6) as result:
                if action == "wav":
                    save_ft8_export("msk144-tx.wav", result.read())
                    return {"message": "WAV salvato in Downloads/msk144-tx.wav"}
                return json.load(result)
        except urllib.error.HTTPError as error:
            response = json.load(error)
            raise ValueError(response.get("error", response.get("message", str(error)))) from error

    def tap(self, x, y, state):
        if inside(MENU_CLOSE, x, y):
            return False
        action = None
        if self.settings:
            if inside((16, 51, 226, 98), x, y):
                self.call_first = not self.call_first
            elif inside((235, 51, 464, 98), x, y):
                self.log_auto = not self.log_auto
            elif inside((16, 106, 226, 143), x, y):
                self.max_attempts = self.max_attempts % 20 + 1
            elif inside((235, 106, 464, 143), x, y):
                self.watchdog = self.watchdog % 1800 + 60
            elif inside((16, 254, 464, 300), x, y):
                self.settings = False
            return True
        if inside((235, 254, 464, 300), x, y) and not self.confirm:
            self.settings = True
            return True
        if inside((16, 51, 464, 98), x, y) and self.messages:
            self.index = (self.index + 1) % len(self.messages)
            self.confirm = False
        elif inside((16, 106, 117, 143), x, y):
            self.period = 30 if self.period == 15 else 15
            self.pick_parity()
        elif inside((124, 106, 231, 143), x, y):
            self.parity = "odd" if self.parity == "even" else "even"
        elif inside((238, 106, 344, 143), x, y):
            self.auto = not self.auto
        elif inside((351, 106, 464, 143), x, y):
            self.retry = not self.retry
        elif inside((16, 207, 117, 246), x, y) and self.messages:
            action = "wav"
        elif inside((124, 207, 231, 246), x, y) and self.messages:
            action = "simulate"
        elif inside((238, 207, 344, 246), x, y):
            action = "disarm" if state.get("mskTxArmed") else "arm"
        elif inside((351, 207, 464, 246), x, y):
            action = "stop"
            self.confirm = False
        elif inside((16, 254, 226, 300), x, y) and self.messages and state.get("mskTxArmed") and not state.get("ft8TxBusy"):
            self.confirm = True
        elif inside((235, 254, 464, 300), x, y) and self.confirm:
            action = "send"
            self.confirm = False
        if action:
            try:
                self.notice = self.request(action, state).get("message", "")
            except (ValueError, OSError) as error:
                self.notice = str(error)
        return True

    def draw(self, state):
        image = Image.new("RGB", SIZE, PALETTE[0])
        out = ImageDraw.Draw(image)
        page_header(out, "MSK144 TX")
        button(out, MENU_CLOSE, "Indietro")
        if self.settings:
            button(out, (16, 51, 226, 98), "Call First", pressed=self.call_first)
            button(out, (235, 51, 464, 98), "Log auto", pressed=self.log_auto)
            button(out, (16, 106, 226, 143), f"Retry {self.max_attempts}")
            button(out, (235, 106, 464, 143), f"Watchdog {self.watchdog} s")
            for i, row in enumerate(state.get("mskTxConversation", [])[-6:]):
                out.text((16, 148+i*16), fit_text(f"{row['utc']} {row['direction']} {row['message']}", SMALL, 448), font=SMALL, fill=PALETTE[2])
            button(out, (16, 254, 464, 300), "Indietro")
            return image
        text = self.messages[self.index] if self.messages else "Configura nominativo e locator"
        button(out, (16, 51, 464, 98), text, "Tocca per cambiare messaggio")
        button(out, (16, 106, 117, 143), f"T/R {self.period} s")
        button(out, (124, 106, 231, 143), ("00/30" if self.parity == "even" else "15/45")
               if self.period == 15 else ("UTC :00" if self.parity == "even" else "UTC :30"))
        button(out, (238, 106, 344, 143), "Avanza QSO", pressed=self.auto)
        button(out, (351, 106, 464, 143), f"Ripeti ×{self.max_attempts}", pressed=self.retry)
        status = state.get("mskTxStatus") or "Pronto"
        slot = state.get("mskTxNextSlot")
        detail = " · ".join(filter(None, (state.get("mskTxMessage"), f"{slot} UTC" if slot else "",
                                            f"{state['mskTxAttempts']}/{state.get('mskTxMaxAttempts', self.max_attempts)}" if state.get("mskTxAttempts") else "")))
        out.text((16, 151), fit_text(status, SMALL, 448), font=SMALL, fill=PALETTE[2])
        out.text((16, 168), fit_text(detail, SMALL, 448), font=SMALL, fill=PALETTE[3])
        out.text((16, 185), fit_text(self.notice, SMALL, 448), font=SMALL, fill=PALETTE[4])
        button(out, (16, 207, 117, 246), "Salva WAV")
        button(out, (124, 207, 231, 246), "Simula QSO")
        armed = state.get("mskTxArmed")
        button(out, (238, 207, 344, 246), "Disabilita RF" if armed else "Abilita RF", pressed=bool(armed))
        button(out, (351, 207, 464, 246), "Annulla TX")
        running = state.get("mskTxBusy") and not state.get("mskTxSimulation")
        button(out, (16, 254, 226, 300), ("ON AIR" if state.get("transmitting") else "TX WAIT")
               if running else "Avvia TX", pressed=bool(running))
        if self.confirm:
            button(out, (235, 254, 464, 300), "Conferma TX", pressed=True)
        else:
            button(out, (235, 254, 464, 300), "Impostazioni TX")
        return image


MINILOG_OPEN = (374, 254, 465, 272)
MINILOG_GLOBAL = (206, 1, 287, 19)
MINILOG_QRZ = (156, 11, 216, 42)
MINILOG_PREV = (16, 271, 131, 309)
MINILOG_NEXT = (349, 271, 464, 309)
MINILOG_SEARCH = (280, 11, 365, 42)
MINILOG_EQSL = (220, 11, 276, 42)
UPDATES_OPEN = (291, 1, 329, 19)


class MiniLogScreen:
    def __init__(self, updates_only=False):
        self.data = {"page": 1, "pages": 1, "count": 0, "rows": []}
        self.error = ""
        self.call = ""
        self.search = None
        self.updates_open = updates_only
        self.updates_only = updates_only
        self.updates_data = {}
        self.updates_at = 0
        self.qrz_open=False;self.qrz_edit=False;self.qrz_key="";self.qrz_lower=False;self.qrz_data={};self.qrz_confirm=False;self.qrz_at=0
        self.eqsl_open=False;self.eqsl_data={};self.eqsl_edit=None;self.eqsl_value="";self.eqsl_form={};self.eqsl_lower=False;self.eqsl_at=0;self.inbox_open=False;self.inbox_rows=[];self.inbox_index=0;self.inbox_image=None;self.inbox_note="";self.inbox_filters=["","",""];self.inbox_field=None;self.inbox_options=[];self.inbox_option_page=0
        if updates_only:
            self.updates_request()
        else:
            self.load(1)

    def updates_request(self, action=None):
        self.updates_at = time.monotonic()
        try:
            self.updates_data = post("/updates.json", {"action": action}) if action else json.loads(fetch("/updates.json")[0])
        except (OSError, ValueError):
            self.updates_data["connected"] = False
            self.updates_data["message"] = "Server non disponibile / Server unavailable"

    def updates_tap(self, x, y):
        if inside(MENU_CLOSE, x, y):
            if self.updates_only:
                return False
            self.updates_open = False
        elif not self.updates_data.get("busy"):
            if inside((16, 110, 233, 151), x, y):
                self.updates_request("check")
            elif self.updates_data.get("available") and inside((240, 110, 464, 151), x, y):
                self.updates_request("download")
            elif self.updates_data.get("staged") and inside((16, 231, 464, 271), x, y):
                self.updates_request("authorize")
        return True

    def updates_draw(self):
        if time.monotonic() - self.updates_at > 2:
            self.updates_request()
        d = self.updates_data
        image = Image.new("RGB", SIZE, PALETTE[0])
        out = ImageDraw.Draw(image)
        page_header(out, "Aggiornamenti / Updates")
        button(out, MENU_CLOSE, "Indietro")
        out.text((16, 55), f"Installed: {d.get('current', '—')}   GitHub: {d.get('latest') or '—'}", font=CONTROL_FONT, fill=PALETTE[3])
        out.text((16, 82), fit_text(d.get("message", ""), SMALL, 448), font=SMALL, fill=PALETTE[2])
        button(out, (16, 110, 233, 151), "Check / Verifica", pressed=bool(d.get("busy")))
        button(out, (240, 110, 464, 151), "Download / Scarica", pressed=bool(d.get("staged")))
        color, label = (("#523d1b", "GitHub · Verifica in corso / Checking") if d.get("busy") and not (d.get("authorizing") or d.get("authorizationRequested")) else
                        ("#174d3c", "GitHub connesso / Connected") if d.get("connected") else
                        ("#852c3b", "GitHub non connesso / Disconnected"))
        out.rounded_rectangle((16, 162, 464, 190), radius=5, fill=color)
        out.text((240, 176), label, font=CONTROL_FONT, fill=PALETTE[3], anchor="mm")
        if not (d.get("configured") or d.get("connected")):
            out.text((16, 199), "Private repository: configure read-only token", font=SMALL, fill=PALETTE[3])
            out.text((16, 218), "python3 ~/ic7300_updates.py configure", font=SMALL, fill=PALETTE[3])
        if d.get("staged"):
            button(out, (16, 231, 464, 271), "Installa aggiornamento / Install update", pressed=not d.get("busy"))
            out.text((16, 282), "Autorizzazione amministratore sul Raspberry", font=SMALL, fill=PALETTE[3])
        else:
            out.text((16, 241), "Install and rollback via local administrator.", font=SMALL, fill=PALETTE[3])
        return image

    def load(self, number):
        try:
            query = urlencode({"page": number, "call": self.call})
            self.data = json.loads(fetch("/mini-log.json?" + query)[0])
            self.error = ""
        except (OSError, ValueError):
            self.error = "Mini-log non disponibile"

    def eqsl_action(self, action=None, **kw):
        self.eqsl_at=time.monotonic()
        try:
            self.eqsl_data=post("/eqsl",dict(action=action,**kw),timeout=40) if action else json.loads(fetch("/eqsl")[0])
        except (OSError,ValueError):
            self.eqsl_data["message"]="Operazione eQSL non riuscita"

    def inbox_load(self,sync=False):
        try:
            d=post("/eqsl-inbox",{"action":"sync"},timeout=45) if sync else json.loads(fetch("/eqsl-inbox")[0])
            self.inbox_rows=d.get("rows",[]);self.inbox_note=d.get("message","");self.inbox_index=0
            self.load(self.data.get("page",1))
        except (OSError,ValueError):self.inbox_note="Inbox non disponibile"

    def inbox_value(self,row,index):
        return (row.get("QSO_DATE","")[:4],row.get("BAND","").upper(),row.get("MODE","").upper())[index]

    def inbox_filtered(self):
        return [r for r in self.inbox_rows if all(not value or self.inbox_value(r,i)==value for i,value in enumerate(self.inbox_filters))]

    def inbox_tap(self,x,y):
        x,y=int(x),int(y)
        if inside(MENU_CLOSE,x,y):
            if self.inbox_image is not None:self.inbox_image=None
            elif self.inbox_field is not None:self.inbox_field=None
            else:self.inbox_open=False
        elif self.inbox_image is not None:return True
        elif self.inbox_field is not None:
            if inside((14,271,140,308),x,y):self.inbox_option_page=max(0,self.inbox_option_page-1)
            elif inside((340,271,465,308),x,y):self.inbox_option_page=min((len(self.inbox_options)-1)//12,self.inbox_option_page+1)
            elif 59<=y<251 and 14<=x<466:
                index=self.inbox_option_page*12+((y-59)//48)*3+(x-14)//151
                if index<len(self.inbox_options):
                    self.inbox_filters[self.inbox_field]=self.inbox_options[index];self.inbox_field=None;self.inbox_index=0
        elif inside((14,49,139,82),x,y):self.inbox_load(True)
        elif 49<=y<82 and 145<=x<466:
            self.inbox_field=min(2,(x-145)//107);self.inbox_options=[""]+sorted({self.inbox_value(r,self.inbox_field) for r in self.inbox_rows},reverse=True);self.inbox_option_page=0
        elif inside((14,271,140,308),x,y):self.inbox_index=max(0,self.inbox_index-4)
        elif inside((340,271,465,308),x,y):self.inbox_index=min(max(0,(len(self.inbox_filtered())-1)//4*4),self.inbox_index+4)
        elif 92<=y<260:
            index=self.inbox_index+(y-92)//42
            rows=self.inbox_filtered()
            if index<len(rows):
                try:
                    row=rows[index]
                    with urllib.request.urlopen(BASE+"/eqsl-card/"+row["id"],timeout=45) as reply:
                        with Image.open(io.BytesIO(reply.read())) as im:self.inbox_image=im.convert("RGB")
                except (OSError,ValueError):self.inbox_note="Cartolina non disponibile"
        return True

    def inbox_draw(self):
        image=Image.new("RGB",SIZE,PALETTE[0]);out=ImageDraw.Draw(image)
        page_header(out,"Rullino eQSL");button(out,MENU_CLOSE,"Indietro")
        if self.inbox_image is not None:
            card=self.inbox_image.copy();card.thumbnail((456,258));image.paste(card,((480-card.width)//2,48+(258-card.height)//2));return image
        if self.inbox_field is not None:
            for i,value in enumerate(self.inbox_options[self.inbox_option_page*12:self.inbox_option_page*12+12]):
                x=14+(i%3)*151;y=59+(i//3)*48
                button(out,(x,y,x+146,y+43),value or "Tutti",pressed=value==self.inbox_filters[self.inbox_field])
            button(out,(14,271,140,308),"Precedente");button(out,(340,271,465,308),"Avanti");return image
        button(out,(14,49,139,82),"Sincronizza")
        for i,label in enumerate(("Anno","Banda","Modo")):
            x=145+i*107;button(out,(x,49,x+103,82),self.inbox_filters[i] or label,pressed=bool(self.inbox_filters[i]))
        rows=self.inbox_filtered()
        for i,row in enumerate(rows[self.inbox_index:self.inbox_index+4]):
            y=92+i*42
            out.rounded_rectangle((14,y,465,y+39),radius=5,fill=CARD)
            out.text((22,y+9),row.get("CALL",""),font=CONTROL_FONT,fill=PALETTE[2])
            out.text((22,y+25),f"{row.get('QSO_DATE','')} · {row.get('TIME_ON','')} UTC · {row.get('BAND','')} · {row.get('MODE','')}",font=SMALL,fill=PALETTE[3])
        button(out,(14,271,140,308),"Precedente");button(out,(340,271,465,308),"Avanti")
        out.text((240,290),f"{len(rows)}/{len(self.inbox_rows)} QSL",font=SMALL,fill=PALETTE[3],anchor="mm")
        return image

    def eqsl_tap(self,x,y):
        if self.inbox_open:return self.inbox_tap(x,y)
        if not self.eqsl_edit and inside((15,244,465,284),x,y):
            self.inbox_open=True;self.inbox_load();return True
        if self.eqsl_edit:
            action=next((name for name,rect in LOCATOR_ACTIONS.items() if inside(rect,x,y)),None)
            if action=="Salva":
                self.eqsl_form[self.eqsl_edit]=self.eqsl_value
                self.eqsl_edit=None;self.eqsl_value=""
            elif action=="Annulla" or inside(MENU_CLOSE,x,y):self.eqsl_edit=None;self.eqsl_value=""
            elif action=="Cancella":self.eqsl_value=""
            elif action=="⌫":self.eqsl_value=self.eqsl_value[:-1]
            elif inside((365,50,465,76),x,y):self.eqsl_lower=not self.eqsl_lower
            else:
                char=next((c for rect,c in locator_keys(True) if inside(rect,x,y)),"")
                self.eqsl_value=(self.eqsl_value+(char.lower() if self.eqsl_lower else char))[:80]
            return True
        if inside(MENU_CLOSE,x,y):self.eqsl_open=False;self.eqsl_form={}
        elif inside((15,95,160,133),x,y):self.eqsl_edit="call";self.eqsl_value=self.eqsl_form.get("call",self.eqsl_data.get("call",""))
        elif inside((166,95,310,133),x,y):self.eqsl_edit="password";self.eqsl_value=""
        elif inside((316,95,465,133),x,y):self.eqsl_edit="qth";self.eqsl_value=self.eqsl_form.get("qth",self.eqsl_data.get("qth",""))
        elif inside((15,142,234,184),x,y):
            self.eqsl_action("save",call=self.eqsl_form.get("call",self.eqsl_data.get("call","")),password=self.eqsl_form.get("password",""),qth=self.eqsl_form.get("qth",self.eqsl_data.get("qth","")))
            self.eqsl_form={}
        elif inside((240,142,465,184),x,y):self.eqsl_action("verify")
        elif inside((15,193,234,235),x,y):self.eqsl_action("auto",enabled=not self.eqsl_data.get("auto"))
        elif inside((240,193,465,235),x,y):self.eqsl_action("simulate")
        return True

    def eqsl_draw(self):
        if self.inbox_open:return self.inbox_draw()
        image=Image.new("RGB",SIZE,PALETTE[0]);out=ImageDraw.Draw(image)
        page_header(out,"eQSL");button(out,MENU_CLOSE,"Indietro")
        if self.eqsl_edit:
            value="•"*len(self.eqsl_value) if self.eqsl_edit=="password" else self.eqsl_value
            out.text((16,62),fit_text(value,SMALL,335),font=SMALL,fill=PALETTE[3],anchor="lm")
            button(out,(365,50,465,76),"abc" if self.eqsl_lower else "ABC",pressed=self.eqsl_lower)
            for rect,char in locator_keys(True):button(out,rect,char.lower() if self.eqsl_lower else char)
            for label,rect in LOCATOR_ACTIONS.items():button(out,rect,label)
            return image
        if time.monotonic()-self.eqsl_at>3:self.eqsl_action()
        d=self.eqsl_data
        out.rounded_rectangle((15,47,145,69),radius=4,fill="#174d3c" if d.get("verified") else "#852c3b")
        out.text((80,58),"Connesso" if d.get("verified") else "Non connesso",font=SMALL,fill=PALETTE[3],anchor="mm")
        out.text((153,53),fit_text(d.get("message",""),SMALL,310),font=SMALL,fill=PALETTE[2])
        out.text((16,73),f"{d.get('call','')} · {d.get('sent',0)} inviate · {d.get('ag',0)} AG",font=SMALL,fill=PALETTE[3])
        button(out,(15,95,160,133),"Username eQSL")
        button(out,(166,95,310,133),"Password")
        button(out,(316,95,465,133),"QTH nickname")
        button(out,(15,142,234,184),"Salva account")
        button(out,(240,142,465,184),"Verifica account",pressed=bool(d.get("verified")))
        button(out,(15,193,234,235),"Auto eQSL ON" if d.get("auto") else "Auto eQSL OFF",pressed=bool(d.get("auto")))
        button(out,(240,193,465,235),"Simula",pressed=bool(d.get("simulation")))
        button(out,(15,244,465,284),"Rullino eQSL")
        return image

    def qrz_status(self):
        try:
            self.qrz_data=json.loads(fetch("/qrz-log")[0])
        except (OSError,ValueError):
            self.qrz_data={"message":"QRZ non disponibile"}
        self.qrz_at=time.monotonic()

    def qrz_action(self,action,**kw):
        try:
            self.qrz_data=post("/qrz-log",dict(action=action,**kw))
        except (OSError,ValueError) as error:
            self.qrz_data["message"]=str(error)
        self.qrz_at=time.monotonic()

    def qrz_tap(self,x,y):
        if self.qrz_edit:
            action=next((name for name,rect in LOCATOR_ACTIONS.items() if inside(rect,x,y)),None)
            if action=="Salva":
                self.qrz_action("qrz-key",key=self.qrz_key)
                self.qrz_key="";self.qrz_edit=False
            elif action=="Annulla" or inside(MENU_CLOSE,x,y):self.qrz_key="";self.qrz_edit=False
            elif action=="Cancella":self.qrz_key=""
            elif action=="⌫":self.qrz_key=self.qrz_key[:-1]
            elif inside((365,50,465,76),x,y):self.qrz_lower=not self.qrz_lower
            else:
                char=next((c for rect,c in locator_keys(True) if inside(rect,x,y)),"")
                if char=="/":char="-"
                self.qrz_key=(self.qrz_key+(char.lower() if self.qrz_lower else char))[:80]
            return True
        if inside(MENU_CLOSE,x,y):
            self.qrz_open=False;self.qrz_confirm=False
        elif inside((16,114,224,153),x,y) and not self.qrz_data.get("busy"):
            self.qrz_edit=True;self.qrz_key=""
        elif inside((240,114,464,153),x,y) and self.qrz_data.get("configured") and not self.qrz_data.get("busy"):
            self.qrz_action("qrz-verify")
        elif inside((16,170,464,210),x,y) and self.qrz_data.get("verified") and not self.qrz_data.get("busy"):
            if self.qrz_confirm:self.qrz_action("qrz-upload",confirmed=True);self.qrz_confirm=False
            else:self.qrz_confirm=True
        return True

    def qrz_draw(self):
        image=Image.new("RGB",SIZE,PALETTE[0]);out=ImageDraw.Draw(image)
        page_header(out,"QRZ Logbook");button(out,MENU_CLOSE,"Indietro")
        if self.qrz_edit:
            out.text((16,62),"Chiave API: "+"•"*min(len(self.qrz_key),24),font=SMALL,fill=PALETTE[3],anchor="lm")
            button(out,(365,50,465,76),"abc" if self.qrz_lower else "ABC",pressed=self.qrz_lower)
            for rect,char in locator_keys(True):
                button(out,rect,"-" if char=="/" else char.lower() if self.qrz_lower else char)
            for label,rect in LOCATOR_ACTIONS.items():button(out,rect,label)
            return image
        if time.monotonic()-self.qrz_at>2:self.qrz_status()
        d=self.qrz_data
        badge="QRZ connesso · chiave accettata" if d.get("verified") else ("Chiave salvata · accesso non convalidato" if d.get("checked") else "Chiave salvata · da verificare") if d.get("configured") else "Chiave non configurata"
        out.rounded_rectangle((14,54,466,96),radius=6,fill="#174d3c" if d.get("verified") else "#533c1d" if d.get("checked") else CARD)
        out.text((24,75),badge,font=CONTROL_FONT,fill=PALETTE[3],anchor="lm")
        button(out,(16,114,224,153),"Chiave API")
        button(out,(240,114,464,153),"Verifica QRZ",pressed=bool(d.get("verified")))
        button(out,(16,170,464,210),"Conferma caricamento" if self.qrz_confirm else "Carica log QRZ",pressed=self.qrz_confirm)
        out.text((16,228),fit_text(d.get("message",""),SMALL,448),font=SMALL,fill=PALETTE[3])
        out.text((16,251),f"{d.get('count',0)} QSO nel Mini-log · tutti i modi",font=SMALL,fill=PALETTE[4])
        return image

    def tap(self, x, y):
        if self.updates_open:return self.updates_tap(x,y)
        if self.eqsl_open:return self.eqsl_tap(x,y)
        if inside(MINILOG_EQSL,x,y) and not self.qrz_open and self.search is None:
            self.eqsl_open=True;self.eqsl_action();return True
        if self.qrz_open:return self.qrz_tap(x,y)
        if self.search is not None:
            action = next((name for name, rect in LOCATOR_ACTIONS.items() if inside(rect, x, y)), None)
            if action == "Salva":
                self.call, self.search = self.search, None
                self.load(1)
            elif action == "Annulla":
                self.search = None
            elif action == "Cancella":
                self.search = ""
            elif action == "⌫":
                self.search = self.search[:-1]
            elif len(self.search) < 11:
                self.search += next((char for rect, char in locator_keys(True) if inside(rect, x, y)), "")
            return True
        if inside(MENU_CLOSE, x, y):
            return False
        if inside(MINILOG_QRZ,x,y):
            self.qrz_open=True;self.qrz_status();return True
        if inside(MINILOG_SEARCH, x, y):
            self.search = self.call
            return True
        index = self.data["page"]
        if inside(MINILOG_PREV, x, y) and index > 1:
            self.load(index-1)
        elif inside(MINILOG_NEXT, x, y) and index < self.data["pages"]:
            self.load(index+1)
        return True

    def draw(self):
        if self.updates_open:return self.updates_draw()
        if self.eqsl_open:return self.eqsl_draw()
        if self.qrz_open:return self.qrz_draw()
        if self.search is not None:
            image = locator_screen(self.search, "", True)
            out = ImageDraw.Draw(image)
            page_header(out, "Cerca nel Mini-log")
            button(out, LOCATOR_ACTIONS["Salva"], "Cerca")
            return image
        image = Image.new("RGB", SIZE, PALETTE[0])
        out = ImageDraw.Draw(image)
        page_header(out, "Mini-log",width=140)
        button(out, MINILOG_QRZ, "QRZ")
        button(out, MINILOG_EQSL, "eQSL")
        button(out, MINILOG_SEARCH, "Cerca")
        button(out, MENU_CLOSE, "Indietro")
        out.text((16, 52), self.error or f"{self.data['count']} QSO · {self.call or 'Tutti'} · dB TX/RX",
                 font=SMALL, fill=PALETTE[4])
        for index, row in enumerate(self.data["rows"]):
            date, utc, call, band, mhz, mode, grid, sent, received, *geo = row
            country, flag, km = (geo+[None,None,None])[:3]
            eqsl_status=geo[3] if len(geo)>3 else ""
            y = 72+index*47
            out.rounded_rectangle((14,y,466,y+43), radius=4, fill=CARD)
            out.text((22,y+3), f"{call} · {band} · {mode} · {eqsl_status}", font=CONTROL_FONT, fill=PALETTE[2])
            out.text((22,y+17), f"{date}  {utc}  {grid}  {sent}/{received}", font=SMALL, fill=PALETTE[3])
            if flag:
                image.paste(globe_flag(flag, (22, 13)), (22,y+29))
            out.text((50,y+29), fit_text(country or "—", SMALL, 295), font=SMALL, fill=PALETTE[3])
            out.text((455,y+29), f"{km:,} km".replace(",", ".") if km is not None else "—",
                     anchor="ra", font=SMALL, fill=PALETTE[3])
        if not self.data["rows"] and not self.error:
            out.text((16, 88), "Nessun QSO nel registro", font=CONTROL_FONT, fill=PALETTE[3])
        out.text((240, 289), f"{self.data['page']} / {self.data['pages']}", anchor="mm",
                 font=CONTROL_FONT, fill=PALETTE[3])
        if self.data["page"] > 1:
            button(out, MINILOG_PREV, "Precedente")
        if self.data["page"] < self.data["pages"]:
            button(out, MINILOG_NEXT, "Avanti")
        return image


def ft8_preview_messages(state, cq_only):
    preview = state.get("ft8Preview")
    if state.get("digitalMode") != "FT8" or not preview:
        return []
    return [message for message in preview[1] if not cq_only or message.startswith("CQ ")]


def ft8_clock_text(state):
    clock = state.get("ft8SystemUtc") or state.get("utc", "")[11:19] or "—"
    slot = state.get("ft8CaptureSlot") or "—"
    offset = state.get("ft8ClockOffset")
    return (f"Sistema {clock} UTC · Slot {slot}"
            + (f" · Scarto RX {offset:+d} s" if offset is not None else ""))


def ft8_clock_reading(headers):
    try:
        now = parsedate_to_datetime(headers["Date"])
        slot = headers["X-FT8-Slot"] or ""
        elapsed = float(headers["X-FT8-Elapsed"])
        start = dt.datetime.fromisoformat(f"{now.date()}T{slot}+00:00")
        delta = ((now-start).total_seconds() - elapsed + 43200) % 86400 - 43200
        return now.strftime("%H:%M:%S"), slot, round(delta)
    except (AttributeError, KeyError, TypeError, ValueError):
        return "", "", None


def sstv_status(state):
    if not state.get("sstvLines"):
        mode = state.get("sstvRxMode", "Auto")
        return "Ricerca sincronismo · " + ("Auto · VIS/Sync" if mode == "Auto" else mode)
    phase = "Ricezione terminata" if state.get("sstvFinished") else "Sincronizzato"
    if state.get("sstvImmediate") and not state.get("sstvSynced"):
        phase = "Decodifica senza sync"
    if state.get("sstvRecovering"):
        phase = "Ricerca sync di riga"
    partial = " · Parziale" if state.get("sstvPartial") else ""
    return f"{phase} · {state['sstvMode']}{partial} · {state['sstvLines']}/{state['sstvTotal']}"


def skimmer_selection(state, revision, pick, error):
    """Preserve a pending local pick until a marker or Auto is committed on either display."""
    if not state.get("cwSkimmer") or state.get("mode") not in ("CW", "CWR"):
        return None, 0, ""
    current = state.get("cwSkimmerRevision", 0)
    if current != revision:
        pick = (state.get("cwSkimmerChannel") or 1) if any(state.get("cwSkimmerTones", [])) else 0
        error = ""
    return current, pick, error


def skimmer_hint(state, pick):
    if not pick:
        return ""
    tones = state.get("cwSkimmerTones", [])
    hz = tones[pick - 1] if pick <= len(tones) else None
    if hz:
        hz = next((row["hz"] for row in state.get("cwSkimmerRows", []) if row["channel"] == pick), hz)
    return f"CW{pick} · {hz} Hz" if hz else f"CW{pick}: tocca il picco"


def draw(state, waterfall, signal, elapsed, waterfall_visible=True, cq_only=False):
    background, panel, mint, white, muted = PALETTE
    image = Image.new("RGB", SIZE, background)
    out = ImageDraw.Draw(image)
    digital = state.get("digitalMode")
    mode = "SSTV" if state.get("sstv") else digital or state.get("mode") or "—"
    hz = state.get("rfHz") or state.get("hz")
    width = state.get("filterHz")
    utc = state.get("utc", "")[11:19]
    out.text((16, 10), "IC-7300", font=CONTROL_FONT, fill=white, anchor="lm")
    button(out,DISPLAY_OFF,"OFF")
    button(out,RADIO_TOOLS_OPEN,"VFO/MEM")
    button(out,MINILOG_GLOBAL,"Mini-log")
    button(out,UPDATES_OPEN,"↑",pressed=bool(state.get("updateAvailable")))
    out.text((464, 10), utc + " UTC" if utc else "— UTC", font=SMALL, fill=muted, anchor="rm")
    mode_label = (state.get("marineRx") or {}).get("mode") or ("RTTY-R" if mode == "RTTYR" else mode)
    button(out, MODE_BUTTON, mode_label, pressed=True)
    button(out, FILTER_BUTTON, f"FIL{state.get('filter') or '—'}" + (f" · {width} Hz" if width else ""))
    button(out, BAND_BUTTON, "Banda")
    button(out, WIFI_BUTTON, "Wi-Fi")
    button(out, DX_BUTTON, "DX Cluster")
    out.rounded_rectangle((12, 47, 467, 126), radius=8, fill=CARD, outline=BORDER)
    if hz:
        color = TX_RED if state.get("transmitting") else mint
        for left, right, character, place in digit_cells(hz):
            x = (left + right) / 2
            out.text((x, VFO_DIGIT_Y), character, font=LARGE,
                     fill=color, anchor="mm")
            if place:
                for top, bottom, symbol in ((*VFO_UP, "▲"), (*VFO_DOWN, "▼")):
                    out.rounded_rectangle((left+1, top, right-1, bottom-1), radius=3,
                                          fill=ACTIVE if place == 100 else panel)
                    out.text((x, (top+bottom)/2), symbol, font=SMALL, fill=mint, anchor="mm")
        if VFO_X + len(format_vfo(hz)) * VFO_CELL_WIDTH < 408:
            out.text((451, 72), "TX" if state.get("transmitting") else "RX",
                     font=CONTROL_FONT, fill=color, anchor="ra")
            out.text((451, 91), "MHz", font=SMALL, fill=muted, anchor="ra")
    else:
        out.text((VFO_X, VFO_DIGIT_Y), "—", font=LARGE, fill=mint, anchor="lm")
    out.rectangle((16, 129, 463, 164), fill=panel)
    for x in (16, 128, 240, 352, 463):
        out.line((x, 129, x, 164), fill=BORDER)
    out.line((16, 163, 463, 163), fill=BORDER)
    if signal is not None:
        out.line([(16 + x, 162 - 30 * value) for x, value in enumerate(signal)], fill=mint, width=1)
    compact = digital and not waterfall_visible
    offset = WATERFALL_SPACE if compact else 0
    if not compact:
        image.paste(waterfall.resize((448,27)) if mode == "SSTV" else waterfall, (16, 165))
    if state.get("ft8"):
        auto=state.get("ft8Automation") or {}
        for value,color in ((auto.get("rxTone") or auto.get("lastRxTone") or state.get("ft8RxTone"),"#4cf19a"),(state.get("ft8TxTone") or (auto.get("settings") or {}).get("tone"),"#ff4d5e")):
            if value and 0<value<=3000:
                x=16+447*value/3000
                out.line((x,129,x,164 if compact else 216),fill=color,width=2)
    for x, y, label in (() if compact else ((16, 193, "0 Hz"), (220, 193, "1500"), (410, 193, "3000 Hz")) if mode == "SSTV" else ((16, 217, "0 Hz"), (220, 217, "1500"), (410, 217, "3000 Hz"))):
        out.text((x, y), label, font=SMALL, fill=muted)
    out.rounded_rectangle((12, 209 if mode == "SSTV" else 234-offset, 467, 313), radius=7, fill=panel, outline=BORDER)
    if mode == "SSTV":
        out.text((20,227),"SSTV RX",font=CONTROL_FONT,fill=mint)
        immediate = state.get("sstvImmediate", False) and not state.get("sstvFinished")
        out.text((20,253), fit_text(sstv_status(state), SMALL, 300), font=SMALL, fill=muted)
        button(out, SSTV_GALLERY, "Rullino")
        button(out, SSTV_SYNC, "Wait Sync", pressed=not immediate)
        button(out, SSTV_START, "Parti subito", pressed=immediate)
        if state.get("sstvImage") is not None:
            picture = state["sstvImage"].copy()
            picture.thumbnail((146,96),Image.Resampling.LANCZOS)
            image.paste(picture,(456-picture.width,213))
    elif digital == "RPR":
        button(out, WATERFALL_TOGGLE, "▼" if compact else "▲")
        out.text((20,241-offset),"RPR RX",font=SMALL,fill=mint)
        out.text((20,261-offset),fit_text(ic7300_aprs.RPR_STATUS,SMALL,440),font=SMALL,fill=muted)
    elif digital == "APRS":
        button(out, WATERFALL_TOGGLE, "▼" if compact else "▲")
        out.text((20,241-offset),"APRS RX · 300 baud",font=SMALL,fill=mint)
        rows = state.get("aprsRows", [])
        if not rows:
            out.text((20,261-offset),fit_text(state.get("aprsStatus") or "Attesa pacchetti",SMALL,440),
                     font=SMALL,fill=muted)
        for index, row in enumerate(reversed(rows[-(3+offset//14):])):
            y = 258-offset+index*14
            out.text((20,y),row["utc"],font=SMALL,fill=muted)
            out.text((84,y),fit_text(row["call"],SMALL,85),font=SMALL,fill=mint)
            value = row["position"] if row["position"] != "—" else row["message"]
            out.text((174,y),fit_text(value,SMALL,289),font=SMALL,fill=white)
    elif digital == "JS8":
        button(out, WATERFALL_TOGGLE, "▼" if compact else "▲")
        out.text((20,241-offset),"JS8Call RX",font=SMALL,fill=mint)
        l,t,r,b = JS8_CQ_BUTTON
        button(out,(l,t-offset,r,b-offset),"Solo CQ",pressed=bool(state.get("js8CqOnly")))
        l,t,r,b = JS8_SPEED_BUTTON
        speed = state.get("js8Speed", "Normal")
        period = ic7300_js8.SPEEDS[speed][1]
        button(out, (l,t-offset,r,b-offset), f"{speed} · {period} s" if period else speed)
        l,t,r,b = JS8_CHAT_BUTTON
        button(out, (l,t-offset,r,b-offset), "Chat")
        columns = (20, 84, 175, 205, 250)
        for x,label in zip(columns,("UTC","Nominativo","dB","Hz","Messaggio")):
            out.text((x,256-offset),label,font=SMALL,fill=muted)
        for i,row in enumerate(reversed(ic7300_js8.visible_rows(state)[-(3+offset//14):])):
            for x,width,key in zip(columns,(62,89,29,43,207),("utc","call","db","tone","message")):
                value = row[key]
                if key == "message" and speed == "MULTI":
                    value = f"{row['speed']} · {value}"
                out.text((x,271-offset+i*13),fit_text(str(value),SMALL,width),font=SMALL,fill=white)
    elif digital:
        button(out, WATERFALL_TOGGLE, "▼" if compact else "▲")
        out.rectangle((16, 237-offset, 463, 239-offset), fill=background)
        period = SLOT_SECONDS[digital]
        out.rectangle((16, 237-offset, 16 + int(447 * min(period, elapsed) / period), 239-offset), fill="#329bff")
        rows = ft8_rows(state, cq_only)
        total = len(state.get("messages", []))
        wspr = digital == "WSPR"
        count = f"{len(rows)}/{total} CQ" if cq_only and not wspr else f"{total} {tr('beacon ricevuti' if wspr else 'messaggi')}"
        status = (f"WSPR · {total}" if wspr else
                  f"{digital} RX · {count}" if state.get("slot") else f"{digital} RX · attesa slot")
        out.text((20, 244-offset), status, font=SMALL, fill=mint)
        left, top, right, bottom = FT8_PREVIEW_CQ
        if not wspr:
            out.rounded_rectangle((left, top-offset, right, bottom-offset), radius=4,
                                  fill=ACTIVE if cq_only else CARD, outline=ACTIVE_BORDER if cq_only else BORDER)
            out.text(((left+right)//2, (top+bottom)//2-offset), tr("Solo CQ"), font=SMALL, fill=white, anchor="mm")
        else:
            l, t, r, b = WSPR_PROFILE_BUTTON
            button(out, (l,t-offset,r,b-offset), state.get("wsprProfile","Fast"))
            out.text((205,244-offset),f"{min(120, int(elapsed))}/120 s",font=SMALL,fill=muted)
        if state.get("ft8"):
            button(out,(344,241-offset,373,258-offset),"Auto")
            out.text((294, 249-offset), "Globo", font=SMALL, fill=mint, anchor="mm")
            out.text((332, 249-offset), "Lista", font=SMALL, fill=mint, anchor="mm")
        elif total:
            out.text((348, 244-offset), tr("Lista ›"), font=SMALL, fill=mint, anchor="ra")
        if digital == "MSK144":
            button(out, (365, 237-offset, 422, 256-offset), "TX")
        out.text((458, 244-offset), "Locator", font=SMALL, fill=mint, anchor="ra")
        table_top = 258-offset
        visible_rows = 3 + offset // 14
        if digital == "FT8":
            out.text((16, table_top), fit_text(ft8_clock_text(state), SMALL, 354), font=SMALL,
                     fill=mint if state.get("ntp") else muted)
            left, top, right, bottom = MINILOG_OPEN
            button(out, (left, top-offset, right, bottom-offset), "Mini-log")
            table_top += 13
            visible_rows -= 1
        cols = (16, 72, 98, 131, 202, 350, 428) if wspr else (16, 72, 98, 131, 167, 316, 428)
        preview = ft8_preview_messages(state, cq_only)
        if preview:
            out.text((16,table_top),fit_text("FT8 rapido · "+preview[0],SMALL,446),font=SMALL,fill=mint)
            table_top += 13
            visible_rows -= 1
        draw_ft8_table(image, rows[:visible_rows], state.get("slot") or "—", table_top, 14, TABLE_FONT, cols, wspr, state.get("ft8WorkedToday") if state.get("ft8") else None)
    elif mode in RTTY_MODES:
        upper = MARK_HZ + state.get("rttyShift", 170)
        reversed_tones = (mode == "RTTYR") != (state.get("rttyShift") == 450)
        tones = (upper, MARK_HZ) if reversed_tones else (MARK_HZ, upper)
        afc_offset = state.get("rttyOffsetHz", 0) if state.get("rttyAfc") else 0
        for label, hz, color in zip(("M", "S"), tones, ("#ffd077", "#5cd8ff")):
            if hz+afc_offset > 3000:
                continue
            marker = 16 + round(448 * (hz+afc_offset) / 3000)
            out.line((marker, 130, marker, 215), fill=color, width=2)
            out.text((marker+3,132), label, font=SMALL, fill=color)
        baud = state.get("rttyBaud")
        status = f"{baud:g}/{state['rttyShift']}" if baud else "…"
        out.text((20, 242), f"RTTY RX · {status}", font=SMALL, fill=mint)
        button(out, RTTY_PROFILE_BUTTON, state.get("rttyProfile", "AUTO"))
        button(out, RTTY_AFC_BUTTON, "AFC", pressed=state.get("rttyAfc", False))
        if state.get("rttyPresetHz"):
            button(out, RTTY_PRESET_BUTTON, display_mhz(state["rttyPresetHz"])+" MHz")
        status = state.get("rttyCenterNotice") or tr("Tocca tra le due tracce RTTY")
        if state.get("rfHz") is None:
            out.text((20,259), status, font=SMALL, fill=muted)
        if state.get("rttyAfc"):
            out.text((458,265), f"AFC {afc_offset:+d} Hz", font=SMALL, fill=mint, anchor="rm")
        message = state.get("rttyText", "").strip()
        if not message:
            message = tr("In attesa di un segnale RTTY")
        for index, line in enumerate(textwrap.wrap(message, 60)[-2:]):
            out.text((20, 276 + index*15), line, font=SMALL, fill=white)
    elif mode in ("CW", "CWR"):
        pitch = state.get("cwPitchHz", 600)
        decoder_pitch = (state.get("cwAfcDecodeHz") if state.get("cwAfc") else None) or pitch
        if state.get("cwSkimmer"):
            for index, row in enumerate(state.get("cwSkimmerRows", [])[:4]):
                marker = 16 + round(447 * row['hz'] / 3000)
                channel = row.get('channel', index+1)
                color = CW_SKIMMER_COLORS[channel-1]
                out.line((marker, 130, marker, 215), fill=color, width=2)
                out.text((marker+3, 131), f'CW{channel}', font=SMALL, fill=color)
        else:
            marker = 16 + round(447 * decoder_pitch / 3000)
            out.line((marker, 130, marker, 215), fill="#ffd077", width=2)
        speed = state.get("cwWpm")
        heading = (state.get("cwAfcStatus") if state.get("cwAfc") else state.get("cwCenterNotice")) or f"Tocca il picco → {pitch} Hz"
        if state.get('cwSkimmer'):
            heading = state.get("cwSkimmerHint", "")
        out.text((20, 242), fit_text(heading, SMALL, 244), font=SMALL, fill="#ffd077")
        if state.get("cwSkimmer"):
            pick = state.get('cwSkimmerPick', 0)
            button(out, CW_AUTO_BUTTON, 'CW1', pressed=pick==1)
            button(out, CW_PITCH_BUTTON, 'CW2', pressed=pick==2)
            button(out, CW_SIDE_BUTTON, 'Auto', pressed=not pick and not any(state.get('cwSkimmerTones', [])))
        else:
            button(out, CW_AUTO_BUTTON, "AFC ON" if state.get("cwAfc") else "AFC OFF",pressed=bool(state.get("cwAfc")))
            button(out, CW_PITCH_BUTTON, f"Tono {pitch} Hz")
            button(out, CW_SIDE_BUTTON, "CW" if mode == "CWR" else "CW-R")
        button(out, CW_SKIMMER_BUTTON, "Skimmer", pressed=bool(state.get("cwSkimmer")))
        button(out, CW_CLEAR_BUTTON, "CLR")
        ai = bool(state.get("cwAi"))
        ai_label = {"preparing": "AI CW …", "error": "AI CW ERR"}.get(
            state.get("cwAiStatus"), "AI CW ON" if ai else "AI CW OFF")
        button(out, CW_AI_BUTTON, ai_label, pressed=ai)
        if state.get("cwSkimmer"):
            rows = state.get("cwSkimmerRows", []) + state.get("cwSkimmerHeld", [])
            skimmer_font = ImageFont.truetype(FONT, 10)
            for index, row in enumerate(rows[:4]):
                channel = row.get('channel', index+1)
                names = ' '.join(row.get('calls', [])[-2:])
                info = tr("Storico locale") if row.get("held") else f"{row['hz']} Hz {row['wpm'] or '—'} WPM"
                label = f"CW{channel} {info} {names or row.get('call') or row['text'][-28:]}"
                out.text((20, 273 + index * 10), fit_text(label, skimmer_font, 350), font=skimmer_font, fill=CW_SKIMMER_COLORS[channel-1])
            if not rows:
                out.text((20, 279), "CW Skimmer · RX…", font=SMALL, fill=muted)
            return image
        out.text((18, 258), fit_text(f"{'CW-R' if mode == 'CWR' else 'CW'} · {speed or '—'} WPM", SMALL, 78), font=SMALL, fill=mint)
        calls = " ".join(state.get("cwRecognizedCalls", []))
        if calls:
            out.text((20, 276), fit_text(calls, SMALL, 440), font=SMALL, fill=mint)
        message = state.get("cwText", "")[-60 if calls else -120:]
        for index in range(0, len(message), 60):
            out.text((20, (291 if calls else 276) + index // 60 * 15), message[index:index + 60], font=SMALL, fill=white)
    else:
        out.text((20, 245), state.get("radio", "")[:59], font=SMALL, fill=muted)
    return image


def main(framebuffer=None, display_transform=None, presenter=None):
    waterfall = Image.new("RGB", (448, 51), PALETTE[0])
    plot_gain = None
    if presenter is not None:
        try:
            plot_gain = max(PLOT_LEVEL_MIN, min(PLOT_LEVEL_MAX, int(HDMI_PLOT_LEVEL.read_text())))
        except (OSError, ValueError):
            plot_gain = -20
    state, sequence, signal = {}, None, None
    skimmer_revision, skimmer_pick, skimmer_error = None, 0, ""
    next_state = 0.0
    elapsed = 0.0
    last_step = -float("inf")
    menu = None
    menu_status = ""
    frequency_entry = ""
    ft8_page = None
    ft8_snapshot = None
    globe_view = None
    globe_pick = None
    globe_slot = None
    globe_drag_from = None
    globe_links = False
    last_globe_frame = None
    ft8_notice = ""
    reply = None
    reply_message = FT8_TX_LOCATOR_MESSAGE
    reply_confirm = False
    reply_status = ""
    reply_auto = True
    reply_auto_log = True
    reply_setup = False
    ft8_cq_only = False
    waterfall_visible = True
    cw_center_notice = ""
    cw_pcm = None
    cw_pcm_at = 0.0
    rtty_center_notice = ""
    sstv_seq = None
    sstv_image = None
    sstv_gallery = None
    msk_screen = None
    radio_tools_screen = None
    marine_screen = None
    marine_revision = None
    marine_follow = False
    page = None
    ft8_auto_screen = None
    display_off = False
    mini_log = None
    update_process = None
    locator_edit = None
    editing_callsign = False
    js8_chat = None
    js8_touch_rows = []
    locator_status = ""
    wifi = None
    dx_screen = None
    try:
        touch = Touch()
    except (OSError, ValueError):
        touch = None
    points = []
    transform = display_transform
    if framebuffer is None:
        try:
            transform = np.asarray(json.loads(CALIBRATION.read_text()), dtype=float)
            if transform.shape != (3, 2) or not np.isfinite(transform).all():
                transform = None
        except (OSError, ValueError):
            transform = None
        fb_nodes = Path("/sys/class/graphics").glob("fb[0-9]*/name")
        fb = next(("/dev/" + p.parent.name for p in fb_nodes if p.read_text().strip() == "fb_ili9486"), None)
        if fb is None:
            raise OSError("Framebuffer del Kuman non disponibile")
        surface = open(fb, "r+b", buffering=0)
        boot_until = time.monotonic() + 9
    else:
        if transform is None:
            raise ValueError("Calibrazione HDMI non disponibile.")
        surface = nullcontext(framebuffer)
        boot_until = 0
    with surface as framebuffer:
        while True:
            now = time.monotonic()
            try:
                if now >= next_state:
                    state = json.loads(fetch("/state")[0])
                    # Mirror a new RX session when the dashboard is idle. Leave
                    # editors and explicit local screen selections alone.
                    if marine_revision != state.get("marineRevision"):
                        marine_revision = state.get("marineRevision")
                        if (state.get("marineRx") and page=="main" and marine_screen is None
                                and not (presenter and (presenter.qrz_settings or presenter.qrz_open
                                                        or presenter.full_panel or presenter.tuner_open))):
                            from ic7300_marine_touch import MarineScreen
                            marine_screen = MarineScreen(fetch,post,presenter is not None,current_language())
                            marine_follow = True
                        elif not state.get("marineRx") and marine_follow:
                            marine_screen = None
                            marine_follow = False
                    if update_process is None and state.get("controllerVersion", VERSION) != VERSION:
                        result = web_job()
                        if result.get("phase") == "done" and result.get("version") == "v" + state["controllerVersion"]:
                            os.execv(sys.executable, [sys.executable, str(Path.home() / "ic7300-display.py")])
                    if update_process is not None and update_process.poll() is not None:
                        if update_process.returncode == 0:
                            # Reload the native display with the updated application files.
                            os.execv(sys.executable, [sys.executable, str(Path.home() / "ic7300-display.py")])
                        update_process = None
                        post("/updates.json", {"action": "finish"})
                    if update_process is None and state.get("updateAuthorizationRequested"):
                        if post("/updates.json", {"action": "claim"}).get("claimed"):
                            try:
                                update_process = subprocess.Popen(["/usr/bin/pkexec", "/usr/local/sbin/ic7300-authorize-update"],
                                                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            except OSError:
                                post("/updates.json", {"action": "finish"})
                    standby = bool(state.get("controllerStandby"))
                    if standby != display_off:
                        display_off = standby
                        if presenter is not None:
                            set_touch_display(not standby)
                    if state.get("sstvSeq") != sstv_seq or not state.get("sstv"):
                        sstv_image = None
                        if state.get("sstv") and state.get("sstvLines"):
                            png, _ = fetch("/sstv.png")
                            if png:
                                with Image.open(io.BytesIO(png)) as picture:
                                    sstv_image = picture.convert("RGB")
                        sstv_seq = state.get("sstvSeq")
                    if (ft8_snapshot is not None and ft8_snapshot.get("digitalMode") in ("FT8","FT4","MSK144","WSPR")
                            and (ft8_snapshot.get("hz"), ft8_snapshot.get("rfHz")) ==
                                (state.get("hz"), state.get("rfHz"))):
                        ft8_snapshot["ft8WorkedToday"] = state.get("ft8WorkedToday")
                        ft8_snapshot["ft8AG"] = state.get("ft8AG",[])
                    next_state = now + .8
                    if ft8_page is not None and state.get("digitalMode") != ft8_snapshot.get("digitalMode"):
                        ft8_page = None
                    if not state.get("ft8"):
                        globe_view = None
                        globe_drag_from = None
                        reply = None
                        reply_confirm = False
                    if reply is not None and reply_auto:
                        transition = advance_ft8_reply(reply, state)
                        if transition is not None:
                            selection, reply_status = transition
                            if selection is not None:
                                reply_message = selection
                            reply_confirm = False
                            print(f"Avanza QSO FT8 · {reply_status} · {reply['messages'][reply_message]}", flush=True)
                    if reply and reply_auto_log and reply["stage"] == "done" and not reply.get("logged"):
                        if now >= reply.get("log_retry", 0):
                            reply["log_retry"] = now + 10
                            try:
                                saved = save_touch_qso(reply, state, auto=True)
                                if saved:
                                    reply["logged"], reply_status = True, saved
                            except (OSError, ValueError):
                                reply_status = "Log automatico in attesa"
                skimmer_revision, skimmer_pick, skimmer_error = skimmer_selection(
                    state, skimmer_revision, skimmer_pick, skimmer_error)
                if touch is not None:
                    track_swipe = transform is not None and ft8_page is not None and locator_edit is None and reply is None
                    for contact in touch.taps(gestures=track_swipe):
                        if track_swipe:
                            start_x, start_y, raw_x, raw_y = contact
                            held = 0
                        else:
                            raw_x, raw_y, held = contact
                        if transform is None:
                            points.append((raw_x, raw_y))
                            if len(points) == len(TARGETS):
                                try:
                                    transform = calibrate(points)
                                    CALIBRATION.parent.mkdir(parents=True, exist_ok=True)
                                    CALIBRATION.write_text(json.dumps(transform.tolist()))
                                    print("Touch calibrato", flush=True)
                                    boot_until = time.monotonic() + 9
                                except ValueError:
                                    points.clear()
                        else:
                            x, y = np.array([raw_x, raw_y, 1]) @ transform
                            if display_off:
                                try:
                                    post("/controller-power", {"on": True})
                                    display_off = False
                                    if presenter is not None:
                                        set_touch_display(True)
                                    next_state = 0
                                except (OSError, ValueError):
                                    pass
                                continue
                            if marine_screen is not None:
                                start = np.array([*touch.origin,1]) @ transform if touch.origin else None
                                if not marine_screen.tap(x,y,start):
                                    marine_screen = None
                                    marine_follow = False
                                next_state = 0
                                continue
                            if presenter is not None:
                                # Touch retains the first sample until the next press. Keep the
                                # normal tap duration for long presses and the FT8 gesture path.
                                if not track_swipe and rbn_gesture(presenter,touch,transform,release=True):
                                    continue
                                if not track_swipe and presenter.cw_layout and touch.origin is not None:
                                    start = np.array([*touch.origin, 1]) @ transform
                                    if presenter.cw_swipe(start, (x, y), state):
                                        continue
                                if state.get("digitalMode") == "JS8":
                                    peer = presenter.js8_peer_at(x, y)
                                    if peer:
                                        js8_chat = JS8ChatScreen(peer)
                                        last_step = time.monotonic()
                                        continue
                                if presenter.handle_overlay(x, y, state):
                                    next_state = 0
                                    continue
                                x, y = presenter.point(x, y)
                                if presenter.main_active and inside(UPDATES_OPEN,x,y):
                                    mini_log=MiniLogScreen(updates_only=True)
                                    next_state=0
                                    last_step=time.monotonic()
                                    continue
                                if presenter.main_active and inside(MINILOG_GLOBAL,x,y):
                                    mini_log=MiniLogScreen()
                                    next_state=0
                                    last_step=time.monotonic()
                                    continue
                                if inside(HDMI_PLOT_LEVEL_TARGET, x, y):
                                    selected = max(PLOT_LEVEL_MIN, min(PLOT_LEVEL_MAX, PLOT_LEVEL_MIN + round(x)))
                                    if selected != plot_gain:
                                        plot_gain = selected
                                        try:
                                            HDMI_PLOT_LEVEL.parent.mkdir(parents=True, exist_ok=True)
                                            temporary = HDMI_PLOT_LEVEL.with_suffix(".tmp")
                                            temporary.write_text(f"{selected}\n")
                                            temporary.replace(HDMI_PLOT_LEVEL)
                                        except OSError as error:
                                            print(f"Salvataggio livello grafico: {error}", flush=True)
                                        print(f"HDMI · Livello grafico {selected:+d} dB", flush=True)
                                    continue
                            if inside(DISPLAY_OFF, x, y):
                                try:
                                    post("/controller-power", {"on": False})
                                    display_off = True
                                    if presenter is not None:
                                        set_touch_display(False)
                                    next_state = 0
                                except (OSError, ValueError) as error:
                                    print(f"Standby: {error}", flush=True)
                                continue
                            if radio_tools_screen is not None:
                                if not radio_tools_screen.tap(x,y,state):radio_tools_screen=None
                                next_state=0
                                continue
                            if inside(RADIO_TOOLS_OPEN,x,y):
                                radio_tools_screen=RadioToolsScreen()
                                continue
                            if ft8_auto_screen is not None:
                                if not ft8_auto_screen.tap(x,y,state):
                                    ft8_auto_screen = None
                                next_state = 0
                                continue
                            if now < boot_until:
                                language = next((code for code, rect in LANGUAGE_BUTTONS.items() if inside(rect,x,y)), None)
                                if language:
                                    save_language(language)
                                    boot_until = 0
                                elif inside(BOOT_OPEN, x, y):
                                    boot_until = 0
                                elif inside(BOOT_CALIBRATE, x, y):
                                    points.clear()
                                    transform = None
                                    boot_until = 0
                                continue
                            value = state.get("rfHz") or state.get("hz")
                            if globe_view is None and time.monotonic() - last_step < .35:
                                continue
                            if js8_chat is not None:
                                last_step = time.monotonic()
                                if not js8_chat.tap(x, y, state):
                                    js8_chat = None
                                next_state = 0
                                continue
                            if sstv_gallery is not None:
                                last_step = time.monotonic()
                                if not sstv_gallery.tap(x, y):
                                    sstv_gallery = None
                                continue
                            if wifi is not None:
                                last_step = time.monotonic()
                                if not wifi.tap(x, y):
                                    wifi = None
                                continue
                            if dx_screen is not None:
                                last_step = time.monotonic()
                                if not dx_screen.tap(x, y):
                                    dx_screen = None
                                    next_state = 0
                                continue
                            if locator_edit is not None:
                                last_step = time.monotonic()
                                locator_status = ""
                                action = next((name for name, rect in LOCATOR_ACTIONS.items()
                                               if inside(rect, x, y)), None)
                                if action == "Annulla":
                                    locator_edit = None
                                elif action == "Cancella":
                                    locator_edit = ""
                                elif action == "⌫":
                                    locator_edit = locator_edit[:-1]
                                elif action == "Salva":
                                    try:
                                        key = "callsign" if editing_callsign else "locator"
                                        path = "/ft8-callsign" if editing_callsign else "/locator"
                                        result = post(path, {key: locator_edit})
                                        state = json.loads(fetch("/state")[0])
                                        if ft8_page is not None:
                                            ft8_snapshot = {**ft8_snapshot, key: state.get(key)}
                                        ft8_notice = ""
                                        locator_edit = None
                                        print(f"Kuman: {result.get('message') or 'Nominativo salvato'}", flush=True)
                                    except urllib.error.HTTPError as error:
                                        locator_status = json.load(error).get("message", "Locator non salvato")
                                    except OSError:
                                        locator_status = "Server non raggiungibile"
                                elif len(locator_edit) < (11 if editing_callsign else 6):
                                    locator_edit += next((char for rect, char in locator_keys(editing_callsign)
                                                          if inside(rect, x, y)), "")
                                continue
                            if mini_log is not None:
                                if not mini_log.tap(x, y):
                                    mini_log = None
                                continue
                            if msk_screen is not None:
                                if not msk_screen.tap(x, y, state):
                                    msk_screen = None
                                next_state = 0
                                continue
                            if reply is not None:
                                last_step = time.monotonic()
                                try:
                                    if reply.get("chat"):
                                        if inside(MENU_CLOSE, x, y):
                                            reply["chat"] = False
                                        elif inside(CHAT_OLDER, x, y) and (reply["chat_page"]+1)*6 < len(ft8_chat_rows(reply, state)):
                                            reply["chat_page"] += 1
                                        elif inside(CHAT_NEWER, x, y) and reply["chat_page"]:
                                            reply["chat_page"] -= 1
                                        elif inside(FT8_TX_STOP, x, y) and state.get("ft8TxBusy"):
                                            reply_status = ft8_tx_request(reply, reply_message, "stop")
                                        continue
                                    if reply_setup:
                                        if inside(MENU_CLOSE, x, y):
                                            reply_setup = False
                                        elif inside(FT8_SETUP_FOLLOW, x, y):
                                            if not reply["follow_tone"]:
                                                reply_status = adjust_ft8_tone(reply, state, reply["cq_tone"])
                                            reply["follow_tone"] = not reply["follow_tone"]
                                        elif inside(FT8_SETUP_TONE_HINT, x, y):
                                            suggestion = reply.pop("tone_suggestion", None)
                                            if suggestion:
                                                if (suggestion["hz"] != (state.get("rfHz") or state.get("hz")) or
                                                        suggestion["parity"] != reply["parity"] or
                                                        time.monotonic() > suggestion["expires"]):
                                                    raise ValueError("Chiedi un nuovo suggerimento.")
                                                reply_status = adjust_ft8_tone(reply, state, suggestion["tone"])
                                                reply["follow_tone"] = False
                                            else:
                                                result = json.loads(fetch(f"/ft8-tone-suggest?parity={reply['parity']}")[0])
                                                reply_status = result["message"]
                                                if result.get("tone"):
                                                    reply["tone_suggestion"] = dict(result, expires=time.monotonic()+30)
                                        elif inside(FT8_SETUP_SLOT, x, y):
                                            reply.pop("tone_suggestion", None)
                                            reply["parity"] = "even" if reply["parity"] == "odd" else "odd"
                                        elif inside(FT8_SETUP_DOWN, x, y) or inside(FT8_SETUP_UP, x, y):
                                            reply["follow_tone"] = False
                                            delta = -10 if inside(FT8_SETUP_DOWN, x, y) else 10
                                            tone = state.get("ft8TxTone") if state.get("ft8TxBusy") else None
                                            limits = state.get("ft8TxToneLimits")
                                            if not limits:
                                                raise ValueError("Banda TX USB-D in attesa di lettura CI-V.")
                                            low, high = limits
                                            candidate = max(low, min(high, (tone or reply["tone"]) + delta))
                                            reply_status = adjust_ft8_tone(reply, state, candidate)
                                            state["ft8TxTone"] = reply["tone"]
                                        elif inside(FT8_SETUP_AUTOLOG, x, y):
                                            reply_auto_log = not reply_auto_log
                                        elif inside(FT8_SETUP_LOG, x, y):
                                            reply_status = save_touch_qso(reply, state)
                                        elif inside(FT8_SETUP_EXPORT, x, y):
                                            raw,_ = fetch("/ft8-log.adi")
                                            save_ft8_export("ft8-log.adi",raw)
                                            reply_status = "Log salvato in Downloads/ft8-log.adi"
                                        elif inside(FT8_SETUP_AUTO_TX, x, y):
                                            reply["auto_tx"] = not reply.get("auto_tx",False)
                                        elif inside(FT8_SETUP_REPEAT, x, y):
                                            reply["repeat"] = not reply.get("repeat",False)
                                        elif inside(FT8_SETUP_TX_ENABLE, x, y):
                                            enabled = not state.get("ft8TxEnabled")
                                            reply_status = ft8_tx_request(reply, reply_message, "enable" if enabled else "disable")
                                            state["ft8TxEnabled"] = enabled
                                            next_state = 0
                                        continue
                                    if inside(MENU_CLOSE, x, y):
                                        reply = None
                                        reply_confirm = False
                                    elif inside(FT8_TX_CHAT, x, y):
                                        reply.update(chat=True, chat_page=0)
                                        reply_confirm = False
                                    elif inside(FT8_TX_SETUP, x, y):
                                        reply_setup = True
                                        reply_confirm = False
                                    elif inside(FT8_TX_AUTO, x, y):
                                        reply_auto = not reply_auto
                                        reply_confirm = False
                                        reply_status = "Avanzamento attivo" if reply_auto else "Avanzamento disattivato"
                                    elif 16 <= x < 465 and FT8_TX_MESSAGE_TOP <= y < FT8_TX_MESSAGE_TOP + len(reply["messages"])*FT8_TX_MESSAGE_STEP:
                                        reply_message = int((y-FT8_TX_MESSAGE_TOP)//FT8_TX_MESSAGE_STEP)
                                        reply_confirm = False
                                        reply_status = ""
                                    elif inside(FT8_TX_SIMULATE, x, y) and reply_message is not None:
                                        reply_confirm = False
                                        reply_status = ft8_tx_request(reply, reply_message, "wav")
                                    elif inside(FT8_TX_STOP, x, y):
                                        if state.get("ft8TxBusy"):
                                            reply_status = ft8_tx_request(reply, reply_message, "stop")
                                        reply_confirm = False
                                    elif inside(FT8_TX_SEND, x, y) and reply_message is not None and not state.get("ft8TxBusy"):
                                        if not state.get("ft8TxEnabled"):
                                            reply_setup = True
                                            reply_confirm = False
                                            reply_status = "TX RF spento"
                                            continue
                                        if not state.get("ft8") or state.get("hz") != reply["hz"] or state.get("rfHz") is not None:
                                            raise ValueError("Il VFO o il modo è cambiato. Seleziona un nuovo CQ.")
                                        if reply_confirm:
                                            action = reply_confirm
                                            reply_confirm = False
                                            print(f"{time.strftime('%H:%M:%S', time.gmtime())} UTC · "
                                                  f"Conferma TX · invio richiesta {'di prova' if action == 'check-send' else 'RF'}", flush=True)
                                            reply_status = ft8_tx_request(reply, reply_message, action)
                                            print(f"Kuman FT8 · {reply_status}", flush=True)
                                            next_state = 0
                                        else:
                                            reply_confirm = "send"
                                            print(f"{time.strftime('%H:%M:%S', time.gmtime())} UTC · "
                                                  "Avvia TX · aperta conferma · nessuna richiesta inviata", flush=True)
                                except urllib.error.HTTPError as error:
                                    reply_status = json.load(error).get("message", "Operazione FT8 non riuscita.")
                                except (OSError, ValueError) as error:
                                    reply_confirm = False
                                    reply_status = str(error)
                                continue
                            if globe_view is not None:
                                sx, sy = np.array([start_x, start_y, 1]) @ transform
                                if presenter is not None:
                                    sx, sy = presenter.point(sx, sy)
                                dragged = globe_drag_view(globe_drag_from or globe_view, (sx, sy), (x, y))
                                if dragged is not None or globe_drag_from is not None:
                                    globe_view = dragged or globe_view
                                    globe_drag_from = None
                                    continue
                                if inside(GLOBE_CLOSE, x, y):
                                    globe_view = None
                                elif inside(GLOBE_CQ_ONLY, x, y):
                                    ft8_cq_only = not ft8_cq_only
                                    ft8_page = 0
                                    globe_pick = None
                                elif inside(GLOBE_LINKS, x, y):
                                    globe_links = not globe_links
                                    if globe_links:
                                        globe_view = ic7300_globe.points(state, ft8_cq_only)[0] or globe_view
                                elif inside(GLOBE_CENTER, x, y):
                                    globe_view = ic7300_globe.points(state, ft8_cq_only)[0] or (20, 0)
                                else:
                                    turn = next((delta for area, delta, _ in GLOBE_TURNS if inside(area, x, y)), None)
                                    if turn:
                                        lat, lon = globe_view
                                        globe_view = (max(-90, min(90, lat+turn[0])), (lon+turn[1]+180)%360-180)
                                    else:
                                        _, visible = globe_screen(state.get("locator"), state.get("slot"),
                                                                   json.dumps(state["messages"]), ft8_cq_only,
                                                                   globe_view, globe_pick, globe_links)
                                        nearby = []
                                        for spot in visible:
                                            sx, sy = globe_xy(spot["x"], spot["y"])
                                            distance = (sx-x)**2 + (sy-y)**2
                                            if distance <= 18**2:
                                                nearby.append((distance, spot["index"]))
                                        choices = [index for _, index in sorted(nearby)]
                                        if choices:
                                            globe_pick = choices[(choices.index(globe_pick)+1)%len(choices)] if globe_pick in choices else choices[0]
                                continue
                            if ft8_page is not None:
                                last_step = time.monotonic()
                                if track_swipe:
                                    left, top = np.array([start_x, start_y, 1]) @ transform
                                    if presenter is not None:
                                        left, top = presenter.point(left, top)
                                    dx, dy = x-left, y-top
                                    if max(abs(dx), abs(dy)) >= FT8_SWIPE_MIN:
                                        target = ft8_swipe_page(ft8_page, len(ft8_rows(ft8_snapshot, ft8_cq_only)),
                                                                (left, top), (x, y))
                                        if target != ft8_page:
                                            ft8_page = target
                                            log_ft8_page(ft8_snapshot, ft8_page, ft8_cq_only)
                                        continue
                                if inside(MENU_CLOSE, x, y):
                                    ft8_page = None
                                elif state.get("ft8") and inside(FT8_GLOBE, x, y):
                                    globe_view = ic7300_globe.points(state, ft8_cq_only)[0] or (20, 0)
                                    globe_pick = None
                                elif state.get("digitalMode") != "WSPR" and inside(CALLSIGN_BUTTON, x, y):
                                    editing_callsign = True
                                    locator_status = ""
                                    locator_edit = state.get("callsign") or ""
                                elif inside(LOCATOR_BUTTON, x, y):
                                    editing_callsign = False
                                    locator_edit = state.get("locator") or ""
                                elif state.get("digitalMode") != "WSPR" and inside(FT8_CQ_ONLY, x, y):
                                    ft8_cq_only = not ft8_cq_only
                                    ft8_page = 0
                                    log_ft8_page(ft8_snapshot, ft8_page, ft8_cq_only)
                                elif inside(FT8_PREVIOUS, x, y):
                                    ft8_page = max(0, ft8_page - 1)
                                    log_ft8_page(ft8_snapshot, ft8_page, ft8_cq_only)
                                elif inside(FT8_NEXT, x, y) and (ft8_page+1)*FT8_PAGE_ROWS < len(ft8_rows(ft8_snapshot, ft8_cq_only)):
                                    ft8_page += 1
                                    log_ft8_page(ft8_snapshot, ft8_page, ft8_cq_only)
                                elif state.get("digitalMode") == "MSK144" and inside(FT8_LIST_BODY, x, y) and y >= FT8_LIST_FIRST_ROW:
                                    rows = ft8_rows(ft8_snapshot, ft8_cq_only)
                                    index = ft8_page * FT8_PAGE_ROWS + int((y-FT8_LIST_FIRST_ROW)//FT8_LIST_ROW_HEIGHT)
                                    if index < len(rows) and rows[index][3].startswith("CQ "):
                                        msk_screen = MSKTxScreen(state, rows[index], ft8_snapshot.get("slot"))
                                elif state.get("ft8") and inside(FT8_LIST_BODY, x, y) and y >= FT8_LIST_FIRST_ROW:
                                    rows = ft8_rows(ft8_snapshot, ft8_cq_only)
                                    index = ft8_page * FT8_PAGE_ROWS + int((y-FT8_LIST_FIRST_ROW)//FT8_LIST_ROW_HEIGHT)
                                    if index < min(len(rows), (ft8_page+1)*FT8_PAGE_ROWS):
                                        try:
                                            reply = ft8_reply(ft8_snapshot, rows[index])
                                            if reply is not None:
                                                reply_message, reply_confirm = reply["selection"], False
                                                reply_status = "73 ricevuto · QSO concluso" if reply_message is None else ""
                                                reply_setup = False
                                                if reply_message is not None:
                                                    print(f"Risposta FT8 preparata · {reply['messages'][reply_message]} · {reply['tone']} Hz", flush=True)
                                                try:
                                                    live_state = json.loads(fetch("/state")[0])
                                                    reply_status = start_directed_ft8(reply, live_state) or reply_status
                                                except urllib.error.HTTPError as error:
                                                    reply_status = json.load(error).get("message", "Prenotazione FT8 non riuscita.")
                                                except (OSError, ValueError) as error:
                                                    reply_status = str(error)
                                                next_state = 0
                                        except ValueError as error:
                                            ft8_notice = str(error)
                                continue
                            if menu:
                                if menu in ("GENE", "F-INP"):
                                    if inside(MENU_CLOSE, x, y):
                                        menu, menu_status = "Banda", ""
                                        continue
                                    key = next((key for rect, key in frequency_keys() if inside(rect, x, y)), "")
                                    if not key:
                                        continue
                                    menu_status = ""
                                    if key == "⌫":
                                        frequency_entry = frequency_entry[:-1]
                                    elif key == "Cancella":
                                        frequency_entry = ""
                                    elif key == "OK":
                                        try:
                                            hz = frequency_hz(frequency_entry)
                                            result = post("/tune", {"hz": hz})
                                            print(f"Kuman {menu}: {result['message']}", flush=True)
                                            menu = None
                                            next_state = 0
                                        except ValueError as error:
                                            menu_status = str(error)
                                        except OSError:
                                            menu_status = "Sintonia non confermata"
                                    elif len(frequency_entry) < 9 and (key != "." or "." not in frequency_entry):
                                        frequency_entry += key
                                    last_step = time.monotonic()
                                    continue
                                if inside(MENU_CLOSE, x, y):
                                    menu = None
                                    last_step = time.monotonic()
                                else:
                                    for rect, (caption, path, payload) in menu_grid(menu, band_mode(state)):
                                        if not inside(rect, x, y):
                                            continue
                                        last_step = time.monotonic()
                                        if menu == "Modo" and path is None:
                                            from ic7300_marine_touch import MarineScreen
                                            marine_screen = MarineScreen(fetch, post, presenter is not None,
                                                                         current_language(), entry_mode=payload["mode"])
                                            marine_follow = False
                                            menu = None
                                            menu_status = ""
                                        elif path is None:
                                            menu = caption
                                            frequency_entry = ""
                                            menu_status = ""
                                        else:
                                            try:
                                                result = post(path, payload)
                                                print(f"Kuman {caption}: {result['message']}", flush=True)
                                                menu = None
                                                next_state = 0
                                            except OSError as error:
                                                menu_status = f"Comando non completato: {error}"
                                        break
                                continue
                            if state.get("mode") in RTTY_MODES and inside(RTTY_PROFILE_BUTTON, x, y):
                                profiles = ("AUTO", *RTTY_PROFILES)
                                active_profile = state.get("rttyProfile", "AUTO")
                                last_step = time.monotonic()
                                try:
                                    post("/rtty-profile", {"profile": profiles[(profiles.index(active_profile)+1) % len(profiles)]})
                                    next_state = 0
                                except OSError:
                                    rtty_center_notice = tr("Comando non completato")
                                continue
                            if state.get("mode") in RTTY_MODES and inside(RTTY_AFC_BUTTON, x, y):
                                last_step = time.monotonic()
                                try:
                                    post("/rtty-afc", {"enabled": not state.get("rttyAfc")})
                                    next_state = 0
                                except OSError:
                                    rtty_center_notice = tr("Comando non completato")
                                continue
                            if state.get("rttyPresetHz") and inside(RTTY_PRESET_BUTTON, x, y):
                                if not state.get("transmitting") and not state.get("ft8TxBusy"):
                                    last_step = time.monotonic()
                                    post("/tune", {"hz": state["rttyPresetHz"], "digital": state["mode"]})
                                    next_state = 0
                                continue
                            if state.get("mode") in RTTY_MODES and inside(RTTY_PLOT, x, y):
                                last_step = time.monotonic()
                                rtty_center_notice = center_rtty(state, x)
                                next_state = 0
                                continue
                            if state.get("mode") in ("CW", "CWR"):
                                if inside(CW_AI_BUTTON, x, y):
                                    try:
                                        toggle_cw_ai(state)
                                        next_state = 0
                                        cw_center_notice = skimmer_error = ""
                                    except (OSError, ValueError):
                                        cw_center_notice = skimmer_error = tr("Comando non completato")
                                    continue
                                if inside(CW_CLEAR_BUTTON, x, y):
                                    try:
                                        post("/cw-clear", {})
                                        next_state = 0
                                        cw_center_notice = skimmer_error = ""
                                    except (OSError, ValueError):
                                        cw_center_notice = skimmer_error = tr("Comando non completato")
                                    continue
                                if inside(CW_SKIMMER_BUTTON, x, y):
                                    try:post("/cw-skimmer", {"enabled": not bool(state.get("cwSkimmer"))});next_state=0
                                    except (OSError,ValueError):cw_center_notice="Skimmer non disponibile"
                                    continue
                                if state.get('cwSkimmer'):
                                    if inside(CW_AUTO_BUTTON,x,y) or inside(CW_PITCH_BUTTON,x,y):
                                        skimmer_pick = 1 if inside(CW_AUTO_BUTTON,x,y) else 2
                                        skimmer_error = ""
                                        continue
                                    if inside(CW_SIDE_BUTTON,x,y):
                                        try:
                                            post("/cw-skimmer-tone", {"channel": 0})
                                            skimmer_pick, skimmer_error, next_state = 0, "", 0
                                        except (OSError, ValueError):
                                            skimmer_error = "Skimmer Auto non disponibile"
                                        continue
                                    if inside(CW_SPECTRUM,x,y):
                                        left, _, right, _ = CW_SPECTRUM
                                        tone = round((x-left)*3000/(right-left));channel=skimmer_pick or 1
                                        try:
                                            post("/cw-skimmer-tone", {"channel": channel, "hz": tone})
                                            skimmer_pick, skimmer_error, next_state = channel, "", 0
                                        except urllib.error.HTTPError as error:
                                            try:skimmer_error=json.load(error).get('message','Tono CW non valido')
                                            except (ValueError,OSError):skimmer_error='Tono CW non valido'
                                        except (OSError,ValueError):skimmer_error='Puntamento CW non riuscito'
                                        continue
                                if inside(CW_SIDE_BUTTON, x, y):
                                    if state.get("transmitting") or state.get("ft8TxBusy") or state.get("mskTxBusy"):
                                        cw_center_notice = "Cambio CW disponibile solo in RX"
                                    else:
                                        try:
                                            target = "CW" if state["mode"] == "CWR" else "CWR"
                                            result = post("/mode", {"mode": target})
                                            cw_center_notice = result.get("message", "").replace("CWR", "CW-R")
                                            next_state = 0
                                        except (OSError, ValueError):
                                            cw_center_notice = "Cambio modo CW non riuscito"
                                    continue
                                if inside(CW_PITCH_BUTTON, x, y):
                                    menu, menu_status = "Tono CW", ""
                                    cw_center_notice = ""
                                    continue
                                if inside(CW_AUTO_BUTTON, x, y):
                                    try:post("/cw-afc",{"enabled":not bool(state.get("cwAfc"))});next_state=0
                                    except (OSError,ValueError):cw_center_notice="AFC non disponibile"
                                    continue
                                if state.get("hz") and inside(CW_SPECTRUM, x, y):
                                    left, _, right, _ = CW_SPECTRUM
                                    tone = round((x-left)*3000/(right-left))
                                    cw_center_notice, tuned = center_cw(state, tone)
                                    if tuned:
                                        cw_pcm = None
                                        next_state = 0
                                    continue
                            if state.get("digitalMode") and inside(WATERFALL_TOGGLE, x, y):
                                waterfall_visible = not waterfall_visible
                                last_step = time.monotonic()
                                continue
                            offset = WATERFALL_SPACE if not waterfall_visible else 0
                            if state.get("ft8") and inside(FT8_AUTO_OPEN,x,y+offset):
                                ft8_auto_screen=FT8AutoScreen(state)
                                continue
                            if state.get("digitalMode") == "MSK144" and inside(MSK_TX_OPEN, x, y + offset):
                                msk_screen = MSKTxScreen(state)
                                continue
                            if inside(UPDATES_OPEN,x,y):
                                mini_log=MiniLogScreen(updates_only=True)
                                continue
                            if inside(MINILOG_GLOBAL,x,y) or (state.get("ft8") and inside(MINILOG_OPEN, x, y + offset)):
                                mini_log = MiniLogScreen()
                                continue
                            if state.get("ft8") and inside(FT8_PREVIEW_GLOBE, x, y + offset):
                                ft8_page = 0
                                ft8_snapshot = state
                                ft8_notice = ""
                                globe_view = ic7300_globe.points(state, ft8_cq_only)[0] or (20, 0)
                                globe_pick = None
                                last_step = time.monotonic()
                                continue
                            if state.get("digitalMode") in ("FT8", "FT4", "MSK144") and inside(FT8_PREVIEW_CQ, x, y + offset):
                                ft8_cq_only = not ft8_cq_only
                                last_step = time.monotonic()
                                continue
                            if state.get("digitalMode") == "JS8":
                                if inside(JS8_CQ_BUTTON, x, y + offset):
                                    try:
                                        post("/js8-cq", {"enabled": not bool(state.get("js8CqOnly"))})
                                        next_state = 0
                                    except OSError as error:
                                        print(f"Solo CQ JS8: {error}", flush=True)
                                    continue
                                if inside(JS8_CHAT_BUTTON, x, y + offset):
                                    js8_chat = JS8ChatScreen()
                                    continue
                                if presenter is None and 16 <= x < 463:
                                    index = int((y + offset - 269) // 13)
                                    if 0 <= index < len(js8_touch_rows) and js8_touch_rows[index] != "—":
                                        js8_chat = JS8ChatScreen(js8_touch_rows[index])
                                        continue
                            if state.get("digitalMode") == "JS8" and inside(JS8_SPEED_BUTTON, x, y + offset):
                                menu, menu_status = "Velocità JS8Call", ""
                                continue
                            if state.get("digitalMode") == "WSPR" and inside(WSPR_PROFILE_BUTTON, x, y + offset):
                                menu, menu_status = "Profilo WSPR", ""
                                continue
                            if state.get("digitalMode") and inside(LOCATOR_PREVIEW, x, y + offset):
                                editing_callsign = False
                                locator_edit = state.get("locator") or ""
                                last_step = time.monotonic()
                                continue
                            left, top, right, bottom = FT8_PREVIEW
                            if state.get("digitalMode") and (state.get("ft8") or state.get("messages")) and inside((left, top-offset, right, bottom), x, y):
                                ft8_page = 0
                                ft8_snapshot = state
                                ft8_notice = ""
                                last_step = time.monotonic()
                                log_ft8_page(ft8_snapshot, ft8_page, ft8_cq_only)
                                continue
                            if state.get("sstv") and inside(SSTV_GALLERY, x, y):
                                sstv_gallery = SSTVGallery()
                                last_step = time.monotonic()
                                continue
                            if state.get("sstv") and (inside(SSTV_SYNC, x, y) or inside(SSTV_START, x, y)):
                                immediate = inside(SSTV_START, x, y)
                                if immediate:
                                    post("/sstv-sync", {"mode": state.get("sstvRxMode", "Auto"), "immediate": True})
                                    last_step = time.monotonic()
                                    continue
                                menu = "Wait Sync"
                                menu_status = ""
                                last_step = time.monotonic()
                                continue
                            if inside(WIFI_BUTTON, x, y):
                                wifi = WifiScreen()
                                last_step = time.monotonic()
                                continue
                            if inside(DX_BUTTON, x, y):
                                dx_screen = DXScreen()
                                last_step = time.monotonic()
                                continue
                            menu = header_menu(value, x, y, held)
                            if menu:
                                last_step = time.monotonic()
                                menu_status = ""
                                print(f"Menu {menu} · touch {x:.0f},{y:.0f} · {held:.2f} s", flush=True)
                                continue
                            delta = digit_step(value, x, y) if value else None
                            if delta and time.monotonic() - last_step >= .55:
                                last_step = time.monotonic()
                                result = step_vfo(delta, state)
                                state.update(hz=result["hz"], rfHz=result.get("rfHz"))
                                next_state = 0
                                print(f"VFO {state['hz']} Hz · passo {delta:+d} Hz · touch {x:.0f},{y:.0f}", flush=True)
                    if marine_screen is None and touch.pressed and not track_swipe and not display_off:
                        rbn_gesture(presenter,touch,transform)
                    if globe_view is not None and touch.pressed and touch.origin and transform is not None:
                        sx, sy = np.array([*touch.origin, 1]) @ transform
                        x, y = np.array([touch.x, touch.y, 1]) @ transform
                        if presenter is not None:
                            sx, sy = presenter.point(sx, sy)
                            x, y = presenter.point(x, y)
                        dragged = globe_drag_view(globe_drag_from or globe_view, (sx, sy), (x, y))
                        if dragged is not None:
                            globe_drag_from = globe_drag_from or globe_view
                            globe_view = dragged
                if marine_screen is None and globe_view is None and dx_screen is None:
                    pcm, headers = fetch("/spectrum-pcm")
                    current = headers.get("X-PCM-Sequence")
                    elapsed = float(headers.get("X-FT8-Elapsed", "0"))
                    if state.get("digitalMode") == "FT8":
                        clock, slot, offset = ft8_clock_reading(headers)
                        state.update(ft8SystemUtc=clock, ft8CaptureSlot=slot, ft8ClockOffset=offset,
                                     ft8Preview=json.loads(headers.get("X-FT8-Preview", "[]")))
                    if len(pcm) == 4096 and current != sequence:
                        held = state.get("cwAfc") and not state.get("cwSkimmer") and state.get("cwAfcDecodeHz")
                        signal = update_waterfall(pcm, waterfall, cw=state.get("mode") in ("CW", "CWR"),
                                                  gain=plot_gain, pitch=held or state.get("cwPitchHz", 600),
                                                  held=bool(held))
                        sequence = current
                        cw_pcm, cw_pcm_at = pcm, time.monotonic()
            except (OSError, ValueError):
                state = {"radio": "Server IC-7300 in attesa"}
            if touch is not None and transform is None:
                page = "calibration"
                image = calibration_screen(len(points))
            elif now < boot_until:
                page = "language"
                image = boot_language_screen()
            elif marine_screen is not None:
                page = "marine"
                image = marine_screen.draw()
            elif wifi is not None:
                page = "wifi"
                image = wifi.draw()
            elif dx_screen is not None:
                page = "dx-cluster"
                dx_screen.refresh()
                image = dx_screen.draw()
            elif js8_chat is not None:
                page = "js8-chat"
                image = js8_chat.draw(state)
            elif sstv_gallery is not None:
                page = "sstv-gallery"
                image = sstv_gallery.draw()
            elif locator_edit is not None:
                page = "callsign" if editing_callsign else "locator"
                image = locator_screen(locator_edit, locator_status, editing_callsign)
            elif mini_log is not None:
                page = "aggiornamenti" if mini_log.updates_open else "mini-log"
                image = mini_log.draw()
            elif radio_tools_screen is not None:
                page="radio-tools"
                image=radio_tools_screen.draw(state)
            elif ft8_auto_screen is not None:
                page="ft8-auto"
                image=ft8_auto_screen.draw(state)
            elif msk_screen is not None:
                page = "msk-tx"
                image = msk_screen.draw(state)
            elif reply is not None and reply.get("chat"):
                page = "ft8-chat"
                image = ft8_chat_screen(reply, state)
            elif reply is not None:
                page = "reply-setup" if reply_setup else "reply"
                image = (ft8_setup_screen(reply, reply_auto_log, reply_status, state.get("ft8TxEnabled", False)) if reply_setup else
                         ft8_tx_screen(reply, state, reply_message, reply_confirm, reply_status, reply_auto))
            elif menu in ("GENE", "F-INP"):
                page = menu
                image = frequency_screen(menu, frequency_entry, menu_status)
            elif menu:
                page = menu
                image = menu_screen(menu, band_mode(state), menu_status, (state.get("marineRx") or {}).get("mode"))
            elif globe_view is not None:
                page = "globe"
                if globe_slot != state.get("slot"):
                    globe_slot, globe_pick = state.get("slot"), None
                image, _ = globe_screen(state.get("locator"), globe_slot, json.dumps(state["messages"]),
                                         ft8_cq_only, globe_view, globe_pick, globe_links)
            elif ft8_page is not None:
                page = "ft8"
                image = ft8_screen(ft8_snapshot, ft8_page, ft8_cq_only, ft8_notice)
            else:
                page = "main"
                count = 3 if waterfall_visible else 3 + WATERFALL_SPACE//14
                js8_touch_rows = [r["call"] for r in reversed(ic7300_js8.visible_rows(state)[-count:])]
                state.update(cwCenterNotice=cw_center_notice, cwSkimmerPick=skimmer_pick,
                             cwSkimmerHint=skimmer_error or skimmer_hint(state, skimmer_pick),
                             rttyCenterNotice=rtty_center_notice, sstvImage=sstv_image)
                image = None if presenter is not None else draw(
                    state, waterfall, signal, elapsed, waterfall_visible, ft8_cq_only)
            if page == "globe" and image is last_globe_frame:
                time.sleep(.035)
                continue
            last_globe_frame = image if page == "globe" else None
            if presenter is not None and page != "marine":
                state["plotLevel"] = plot_gain
                image = presenter.render(page, image, state, waterfall, signal, elapsed, waterfall_visible,
                                         ft8_cq_only, ft8_snapshot, ft8_page, ft8_notice, menu_status,
                                         reply=reply, reply_message=reply_message, reply_confirm=reply_confirm,
                                         reply_status=reply_status, reply_auto=reply_auto, wifi=wifi,
                                         editor=locator_edit, editor_status=locator_status, frequency=frequency_entry)
            if display_off:
                image = Image.new("RGB",image.size,"black")
            rgb = np.asarray(image, dtype=np.uint16)
            pixels = ((rgb[:, :, 0] >> 3) << 11) | ((rgb[:, :, 1] >> 2) << 5) | (rgb[:, :, 2] >> 3)
            framebuffer.seek(0, os.SEEK_SET)
            framebuffer.write(pixels.astype("<u2").tobytes())
            if presenter is not None and page == "main":
                time.sleep(max(.01, .065 - (time.monotonic() - now)))
            else:
                dragging = presenter and presenter.rbn and presenter.rbn.drag_origin is not None
                time.sleep(.035 if page == "globe" or dragging else .17)


if __name__ == "__main__":
    main()
