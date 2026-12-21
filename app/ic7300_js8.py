from datetime import datetime, timezone
import json
import re

CHAT_LIMIT = 120
PEER = re.compile(r"[A-Z0-9][A-Z0-9/]{1,14}")
TEXT = re.compile(r"[A-Z0-9 .,?/'!+():@&=-]{1,120}")


GRID = re.compile(r"[A-R]{2}[0-9]{2}(?:[A-X]{2}(?:[0-9]{2})?)?")
SOTA = re.compile(r"[A-Z0-9]+/[A-Z0-9]+-[0-9]{3}")


def gateway_draft(kind, locator, source, hz):
    if kind == "grid":
        return "GRID " + (locator or "")
    if kind == "cmd":
        return "CMD "
    if kind == "sota":
        frequency = f"{hz / 1e6:.3f}" if hz else "7.078"
        return f"CMD :APRS2SOTA:{source or 'CALL'} REF {frequency} DATA "
    raise ValueError("Modello JS8Call non valido")


def gateway_text(text):
    if text.startswith("GRID "):
        grid = text[5:].strip().upper()
        if not GRID.fullmatch(grid):
            raise ValueError("Locator Maidenhead non valido")
        return f"GRID {grid}"
    if not text.startswith("CMD ") or not text[4:].strip():
        raise ValueError("Inserisci GRID o un pacchetto dopo CMD")
    packet = text[4:]
    if packet.startswith(":APRS2SOTA:"):
        fields = packet[11:].split()
        if len(fields) < 4 or not PEER.fullmatch(fields[0]) or not SOTA.fullmatch(fields[1]):
            raise ValueError("Inserisci nominativo e riferimento SOTA")
        if not re.fullmatch(r"[0-9]+\.[0-9]+", fields[2]) or not float(fields[2]) > 0:
            raise ValueError("Inserisci la frequenza SOTA in MHz")
        if fields[3] not in ("AM","CW","DATA","DV","FM","PSK","RTTY","SSB","OTHER"):
            raise ValueError("Modo SOTA non valido")
    return "CMD " + packet


def load_chat(path):
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        return [r for r in rows[-CHAT_LIMIT:] if isinstance(r, dict)
                and isinstance(r.get("call"), str) and (r["call"] == "@APRSIS" or PEER.fullmatch(r["call"]))
                and r.get("direction") in ("RX", "SIM", "TX") and isinstance(r.get("message"), str)]
    except (OSError, ValueError, TypeError):
        return []


def store_chat(path, rows):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def simulation(peer, text, source, hz):
    if not isinstance(peer, str) or (peer != "@APRSIS" and not PEER.fullmatch(peer)):
        raise ValueError("Nominativo JS8Call non valido")
    if not isinstance(text, str) or not 1 <= len(text) <= 120 or not re.fullmatch(r"[ -~]+", text):
        raise ValueError("Inserisci da 1 a 120 caratteri ASCII stampabili")
    if peer == "@APRSIS":
        text = gateway_text(text)
    else:
        text = " ".join(text.upper().split())
        if not TEXT.fullmatch(text):
            raise ValueError("Testo JS8Call non valido")
    now = datetime.now(timezone.utc)
    return dict(call=peer, utc=now.strftime("%H:%M:%S"), date=now.date().isoformat(),
                direction="SIM", message=f"{peer} {text}", source=source, hz=hz)


ROW = re.compile(
    r"(?P<utc>(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d)\s+"
    r"(?P<db>[+-]?\d+)\s+[+-]?\d+(?:\.\d+)?\s+"
    r"(?P<tone>\d+)\s+(?P<mode>[ABCE])\s+\d+\s+"
    r"(?P<call>\S+)\s+\S+\s+(?P<message>.+)"
)
SPEEDS = {"Slow": ("E", 30), "Normal": ("A", 15), "Fast": ("B", 10), "Turbo": ("C", 6), "MULTI": ("MULTI", None)}
MODES = {mode: name for name, (mode, period) in SPEEDS.items() if period is not None}

PRESETS = (
    ("1.8", 1_843_500), ("3.5", 3_578_000), ("5.3", 5_363_000),
    ("7", 7_078_000), ("10", 10_130_000), ("14", 14_078_000),
    ("18", 18_104_000), ("21", 21_078_000), ("24", 24_922_000),
    ("28", 28_078_000), ("50", 50_318_000),
)


def parse_line(line):
    match = ROW.fullmatch(line.strip())
    if not match:
        return None
    row = match.groupdict()
    row["speed"] = MODES[row.pop("mode")]
    row["db"] = int(row["db"])
    row["tone"] = int(row["tone"])
    if row["call"] == "<>":
        row["call"] = "—"
    row["cq"] = bool(re.match(r"^(?:[A-Z0-9/]+:\s*)?(?:@ALLCALL\s+)?CQ(?:\s|$)", row["message"]))
    return row


def visible_rows(state):
    rows = state.get("js8Rows", [])
    return [row for row in rows if row.get("cq")] if state.get("js8CqOnly") else rows
