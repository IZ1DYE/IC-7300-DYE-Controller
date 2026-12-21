"""ADIF 3.1.8 export for the FT8 log."""
import datetime as dt
import re

CALLSIGN = re.compile(r"(?=.{1,11}$)(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]+(?:/[A-Z0-9]+)?")
GRID = re.compile(r"[A-R]{2}[0-9]{2}(?:[A-X]{2}(?:[0-9]{2})?)?")
HEADER = b"IC-7300 1.42DYE FT8 Log\r\n<ADIF_VER:5>3.1.8 <PROGRAMID:10>IC7300-DYE <EOH>\r\n"
# ADIF band edges in kHz for the panel's bands, including the transverter RF bands.
BANDS = (
    ("160m", 1800, 2000), ("80m", 3500, 4000), ("60m", 5060, 5450),
    ("40m", 7000, 7300), ("30m", 10100, 10150), ("20m", 14000, 14350),
    ("17m", 18068, 18168), ("15m", 21000, 21450), ("12m", 24890, 24990),
    ("10m", 28000, 29700), ("8m", 40000, 45000), ("6m", 50000, 54000),
    ("4m", 70000, 71000), ("2m", 144000, 148000), ("70cm", 420000, 450000),
    ("23cm", 1240000, 1300000), ("13cm", 2300000, 2450000),
    ("6cm", 5650000, 5925000), ("3cm", 10000000, 10500000),
    ("1.25cm", 24000000, 24250000),
)


def band_for_hz(hz):
    if type(hz) is int:
        return next((name for name, low, high in BANDS if low * 1000 <= hz <= high * 1000), None)
    return None


def field(name, value):
    return f"<{name}:{len(value.encode('ascii'))}>{value}"


def text(data, key):
    value = data.get(key, "")
    if not isinstance(value, str):
        raise ValueError(f"Campo {key} non valido.")
    return value.strip().upper()


def qso_record(data, station, locator, mode="FT8"):
    call = text(data, "call")
    if not CALLSIGN.fullmatch(call) or not CALLSIGN.fullmatch(station) or call == station:
        raise ValueError("Controlla i due nominativi prima di salvare il QSO.")
    start = text(data, "start")
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2})?", start):
        raise ValueError("Inserisci data e ora d’inizio UTC.")
    try:
        utc = dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise ValueError("Data o ora UTC non valida.") from None
    hz = data.get("hz")
    if type(hz) is not int or not 30_000 <= hz <= 24_250_000_000:
        raise ValueError("Frequenza QSO non valida.")
    fields = {
        "QSO_DATE": utc.strftime("%Y%m%d"), "TIME_ON": utc.strftime("%H%M%S"),
        "CALL": call, "STATION_CALLSIGN": station, "MODE": mode,
        "FREQ": f"{hz // 1_000_000}.{hz % 1_000_000:06d}".rstrip("0").rstrip("."),
    }
    band = band_for_hz(hz)
    if band:
        fields["BAND"] = band
    grid = text(data, "grid")
    if grid:
        if not GRID.fullmatch(grid):
            raise ValueError("Locator del corrispondente non valido.")
        fields["GRIDSQUARE"] = grid
    if locator and GRID.fullmatch(locator):
        fields["MY_GRIDSQUARE"] = locator
    for key, name in (("sent", "RST_SENT"), ("received", "RST_RCVD")):
        report = text(data, key)
        if report:
            if not re.fullmatch(r"[+-]?[0-9]{1,2}", report) or not -50 <= int(report) <= 49:
                raise ValueError("I rapporti FT8 devono essere compresi fra -50 e +49 dB.")
            fields[name] = f"{int(report):+03d}"
    return (" ".join(field(name, value) for name, value in fields.items()) + " <EOR>\r\n").encode("ascii")
