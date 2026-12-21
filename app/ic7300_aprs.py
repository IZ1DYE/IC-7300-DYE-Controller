"""Receive-only HF APRS monitor for the shared USB audio."""
import datetime
import re

PRESET_HZ = 10147600
CONFIG = "ADEVICE stdin null\nAGWPORT 0\nKISSPORT 0\nFIX_BITS 0\n"
FRAME = re.compile(r"\[0(?:\.\d+)?\]\s+([A-Z0-9-]+)>([A-Z0-9-]+(?:,[A-Z0-9*-]+)*):(.*)")
POSITION = re.compile(r"(\d{2})(\d{2}\.\d{2})([NS]).(\d{3})(\d{2}\.\d{2})([EW])")

def command(rate):
    return ["stdbuf", "-oL", "direwolf", "-t", "0", "-q", "hd", "-c",
            "aprs.conf", "-r", str(rate), "-n", "1", "-B", "300", "-"]

def parse(line):
    match = FRAME.fullmatch(line.rstrip("\r\n"))
    if not match:
        return None
    call, route, message = match.groups()
    position = None
    if message[:1] in ("!", "=", "/", "@"):
        fix = POSITION.match(message, 8 if message[0] in "/@" else 1)
        if fix:
            lat, lm, ns, lon, om, ew = fix.groups()
            latitude = int(lat) + float(lm) / 60
            longitude = int(lon) + float(om) / 60
            if latitude <= 90 and longitude <= 180 and float(lm) < 60 and float(om) < 60:
                position = f"{latitude:.4f}° {ns}, {longitude:.4f}° {ew}"
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S"),
                call=call, route=route, position=position or "—", message=message)

PRESETS = {
    "APRS": (("10", PRESET_HZ),),
    "RPR": (("7", 7047300), ("10", 10147300), ("14", 14103300)),
}
RPR_STATUS = "Ascolto USB · modem RPR necessario per decodificare"
