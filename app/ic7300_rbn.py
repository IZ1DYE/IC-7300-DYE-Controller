"""Read-only CW reception reports for the web and the 10-inch display."""
import base64
import collections
from functools import lru_cache
import io
import json
import math
import os
from pathlib import Path
import re
import threading
import time

from PIL import Image, ImageDraw, ImageFont

import ic7300_globe
from ic7300_dx_cluster import CALL, RBN_BANDS, RBN_REGIONS, RBN_SPEEDS, rbn_matches_region, report_snr

LIVE = 20 * 60
HISTORY = 24 * 3600
MAX_OWN = 2048
SIGNAL = ("#8a9bad", "#ffba62", "#55ceff", "#6af1ae")


def strength(snr):
    if snr is None:
        return 0
    return 3 if snr >= 20 else 2 if snr >= 10 else 1


def identity(call):
    """Match portable suffixes as complete calls, never by substring."""
    parts = [p for p in call.split("/") if re.search("[A-Z]", p) and re.search("[0-9]", p)]
    return max(parts, key=len, default=call)


class PersonalHistory:
    """Keep only reports of our configured callsign across service restarts."""
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.rows = collections.deque(maxlen=MAX_OWN)
        self.error = False
        try:
            if self.path.stat().st_size > 2_000_000:
                raise ValueError()
            rows = json.loads(self.path.read_text("utf-8"))
            for r in rows[-MAX_OWN:]:
                if (isinstance(r, dict) and CALL.fullmatch(str(r.get("call", "")))
                        and re.fullmatch(r"[A-Z0-9/-]{3,20}", str(r.get("spotter", "")))
                        and r.get("band") in RBN_BANDS and type(r.get("hz")) is int
                        and isinstance(r.get("timestamp"), (float, int))
                        and 0 <= time.time() - r["timestamp"] <= HISTORY
                        and re.fullmatch(r"\d\d:\d\d", str(r.get("utc", "")))
                        and r.get("mode") == "CW" and r.get("source") == "rbn-official"):
                    r["snr"] = report_snr(str(r.get("comment", "")))
                    self.rows.append(r)
            # Imports and initial snapshots can arrive newest first.
            self.rows = collections.deque(sorted(self.rows, key=lambda x:x["timestamp"]), maxlen=MAX_OWN)
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError, OSError):
            self.error = True

    def append(self, row, own):
        if not own or identity(row["call"]) != identity(own):
            return
        with self.lock:
            self.rows.append(row)
            while self.rows and self.rows[0]["timestamp"] < row["timestamp"] - HISTORY:
                self.rows.popleft()
            snapshot = list(self.rows)
        try:
            self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            with open(temp, "w", encoding="utf-8", opener=lambda p, f: os.open(p, f, 0o600)) as stream:
                json.dump(snapshot, stream, separators=(",", ":"))
            temp.replace(self.path)
            self.error = False
        except OSError:
            self.error = True

    def read(self, own, now):
        with self.lock:
            return [r for r in reversed(self.rows) if own and 0 <= now-r["timestamp"] <= HISTORY
                    and identity(r["call"]) == identity(own)]


class Reports:
    def __init__(self, feed, geo, flags, history):
        self.feed, self.geo, self.flags, self.history = feed, geo, flags, history
        self.place = lru_cache(maxsize=4096)(geo.dx_place)

    def query(self, params, own, locator, member=None, now=None):
        def arg(key, default=""):
            return params.get(key, [default])[0]

        now = time.time() if now is None else now
        mine = arg("mine") == "1"
        focus, region, band, speed = arg("focus"), arg("region", "Global"), arg("band"), arg("speed")
        sort, rx = arg("sort", "utc"), arg("rx")
        direction = arg("dir", "desc")
        low = int(arg("min")) if arg("min") else None
        page = max(0, int(arg("page", "0")))
        size = min(80, max(1, int(arg("size", "40"))))
        rotation = int(arg("turn", "0")) % 360
        if ((band and band not in RBN_BANDS) or (speed and speed not in RBN_SPEEDS)
                or sort not in ("utc", "freq", "wpm", "snr", "rx") or region not in RBN_REGIONS
                or direction not in ("asc", "desc") or (focus and not CALL.fullmatch(focus))
                or (low is not None and not -100 <= low <= 100)
                or (rx and not re.fullmatch(r"[a-z0-9-]{1,14}", rx))):
            raise ValueError("Filtri RBN non validi")
        with self.feed.stream_lock:
            source = [] if mine else list(reversed(self.feed.stream_rows))
            status = self.feed.stream_status
        if mine:
            source = self.history.read(own, now)
        places, available, groups, rows = {}, set(), {}, []
        loc = ic7300_globe._geo
        origin = loc["locator_center"](locator) if locator and loc["GRID"].fullmatch(locator) else None

        def add(call, place):
            primary, name, code, coords = place
            key = code or ("dx-" + primary.lower() if primary else "")
            if key and key not in places:
                places[key] = dict(country=self.geo.country_names.get(code) or name,
                                   flag=self.flags.get(code))
            return key

        rx_calls, rx_countries = set(), set()
        paths = {}
        map_calls = {}
        for r in source:
            if not mine and not 0 <= now-r["timestamp"] <= LIVE:
                continue
            call = r["call"]
            if focus and call != focus:
                continue
            if band and r["band"] != band:
                continue
            wpm = r.get("wpm_min")
            if speed and (wpm is None or not RBN_SPEEDS[speed][0] <= wpm <= RBN_SPEEDS[speed][1]):
                continue
            if region != "Global" and not rbn_matches_region(self.geo.entity(call), region):
                continue
            if member and not member(r):
                continue
            receiver = r["spotter"]
            rp = self.place(receiver.split("-")[0])
            rk = add(receiver, rp)
            if rk:
                available.add(rk)
            db = r.get("snr")
            if (rx and rx != rk) or (low is not None and (db is None or db < low)):
                continue
            tp = self.place(call)
            tk = add(call, tp)
            entry = dict(call=call, tx=tk, spotter=receiver, rx=rk, snr=db, utc=r["utc"], hz=r["hz"],
                         day=time.strftime("%d/%m", time.gmtime(r["timestamp"])), wpm=r.get("wpm", ""),
                         source="rbn-official", band=r["band"], recent=now-r["timestamp"] <= LIVE)
            rows.append(entry)
            rx_calls.add(receiver)
            if rk:
                rx_countries.add(rk)
            if call not in groups:
                groups[call] = (entry, set(), set())
            _, receivers, countries = groups[call]
            receivers.add(receiver)
            if rk:
                countries.add(rk)
            if arg("map") == "1":
                start = origin if own and identity(call) == identity(own) and origin else tp[3]
                if start and rp[3]:
                    paths.setdefault((start, rp[3]), strength(db))
                    if mine:
                        map_calls.setdefault((start, True), set()).add(own)
                        map_calls.setdefault((rp[3], False), set()).add(receiver)

        for first, receivers, countries in groups.values():
            first.update(receivers=len(receivers), countries=len(countries))
        # The list shows the latest report for each TX. Details include repeats
        # and frequency changes rather than silently discarding them.
        items = rows if focus or mine else [v[0] for v in groups.values()]
        descending = direction == "desc"
        if sort == "utc":
            if not descending:
                items.reverse()
        else:
            def key(item):
                if sort == "rx":
                    return len(groups[item["call"]][1])
                return item["hz"] if sort == "freq" else int(item["wpm"] or 0) if sort == "wpm" else item["snr"]
            items.sort(key=lambda i: (key(i) is None, (key(i) or 0) * (-1 if descending else 1)))
        page = min(page, max(0, (len(items)-1)//size))
        shown = items[page*size:(page+1)*size]
        for item in shown:
            # Relative to this skimmer's noise floor, never an absolute S-meter reading.
            item["deltaS"] = round(item["snr"] / 6, 1) if item["snr"] is not None else None
            item.setdefault("receivers", len(groups[item["call"]][1]))
            item.setdefault("countries", len(groups[item["call"]][2]))
        data = dict(spots=shown, status=status, own=own, mine=mine, focus=focus, page=page,
                    total=len(items), calls=len(groups), reports=len(rows), receivers=len(rx_calls),
                    countries=len(rx_countries), places=places, options=sorted(available),
                    historyError=mine and self.history.error)
        if arg("map") == "1":
            view = origin if mine and origin else self.place(focus)[3] if focus else origin
            if mine and not view and own:
                view = self.place(own)[3]
            lat, lon = view or (36, 12)
            labels = []
            if 0 < len(map_calls) <= 6:
                for (pos, tx), calls in map_calls.items():
                    label = next(iter(calls)) if len(calls)==1 else f"{len(calls)} RX"
                    labels.append((pos, tx, label))
            routes = tuple((a, b, color) for (a, b), color in list(paths.items())[:240])
            # Send the geographic data once per refresh. Dragging must not depend
            # on network round trips or transfer a new PNG for each pointer move.
            view_type = arg("geometry")
            if view_type in ("touch", "web"):
                data["scene"] = dict(center=(lat, lon), paths=routes, labels=labels)
                if view_type == "web":
                    data["scene"].update(coast=ic7300_globe.COAST, colors=SIGNAL)
            else:
                data["globe"] = render_globe(round(lat), round(lon+rotation) % 360, routes, tuple(labels))
            data["routes"] = min(len(paths), 240)
            data["routeCount"] = len(paths)
        return data


@lru_cache(maxsize=5)
def render_globe(lat, lon, routes, labels=()):
    """Still image for older clients and exports."""
    image = globe_image(lat, lon, routes, labels)
    buf = io.BytesIO()
    image.resize((580,580), Image.Resampling.LANCZOS).save(buf,"PNG",compress_level=2)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def globe_image(lat, lon, routes, labels=(), *, zoom=1):
    """Render a view locally on the touch panel without PNG encoding."""
    starts = set(a for a, _, _ in routes)
    ends = {}
    for _, b, color in routes:
        ends.setdefault(b, color)
    pins = [dict(coords=p, tx=p in starts, rx=ends.get(p)) for p in sorted(starts.union(ends))]
    data = ic7300_globe.globe(None, pins, lat, lon, paths=[(a,b) for a,b,_ in routes])
    image = Image.new("RGB", (880, 880), "#0b1722")
    draw = ImageDraw.Draw(image)

    # Keep a fixed-size framebuffer and reproject paths, lettering and pins
    # instead of enlarging the finished bitmap on low-memory boards.
    radius = 425 * min(8, max(1, zoom))

    def xy(x, y):
        return round(440+radius*x), round(440+radius*y)

    def lines(segments, fill, width=1):
        for x,y,u,v in segments:
            draw.line([xy(x,y),xy(u,v)], fill, width)

    edge = round(radius) + 1
    if edge > 625:
        draw.rectangle((0,0,879,879), fill="#0c2e45")
    else:
        draw.ellipse((440-edge,440-edge,440+edge,440+edge), "#0c2e45", "#3a98c2", 4)
    for outline in data["land"]:
        if len(outline)>2:
            draw.polygon([xy(*p) for p in outline], "#20566a")
    lines(data["grid"], "#32728b", 1)
    lines(data["coast"], "#5e9bb0", 2)
    for path, (_, _, color) in zip(data["arcs"], routes):
        lines(path, SIGNAL[color], 3)
    if labels:
        positions = {p["coords"]: xy(p["x"], p["y"]) for p in data["spots"]
                     if max(abs(p["x"]), abs(p["y"])) * radius <= 439}
        place_labels(draw, positions, labels)
    for point in data["spots"]:
        x,y = xy(point["x"],point["y"])
        if point["rx"] is not None:
            draw.ellipse((x-8,y-8,x+8,y+8), SIGNAL[point["rx"]], "#071522", 3)
        if point["tx"]:
            draw.polygon([(x,y-10),(x-9,y+7),(x+9,y+7)], "#fff1bd", "#182835", 2)
    return image


@lru_cache(maxsize=1)
def _globe_font():
    # Resolve the same font as the native panel before trying system lookup.
    for name in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, 31)
        except OSError:
            pass
    return ImageFont.load_default()


def place_labels(draw, positions, labels):
    """Keep the text clear of every pin, even for very short paths."""
    font = _globe_font()
    used = [(x-16, y-16, x+16, y+16) for x,y in positions.values()]
    for pos, tx, call in labels:
        if pos not in positions:
            continue
        x,y = positions[pos]
        color = "#fff1bd" if tx else "#c4eeff"
        half = round(draw.textlength(call, font=font)/2) + 17
        side = 1 if x >= 440 else -1
        offsets = [(0,111)] if tx else []
        for sign in (side, -side):
            for dy in (-97, 97, 0, -180, 180):
                offsets.append((sign*(half+70),dy))
        for dx,dy in offsets:
            cx,cy = x+dx,y+dy
            l,t,r,b = cx-half,cy-28,cx+half,cy+28
            if min(l,t)<12 or max(r,b)>868:
                continue
            if any(l <= j+8 and r >= i-8 and t <= v+8 and b >= u-8 for i,u,j,v in used):
                continue
            draw.line((x,y,cx,cy),color,3)
            draw.rounded_rectangle((l,t,r,b),12,"#081b2a",color,2)
            draw.text((cx,cy-1),call,font=font,fill=color,anchor="mm")
            used.append((l,t,r,b))
            break
