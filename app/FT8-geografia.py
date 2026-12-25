"""Offline DXCC, flag and Maidenhead lookup for the QEMU FT8 display."""

import json
import math
import re
import struct
import unicodedata
from pathlib import Path
from zipfile import ZipFile


ALIASES = {
    'African Italy': 'it', 'Asiatic Russia': 'ru', 'European Russia': 'ru',
    'Fed. Rep. of Germany': 'de', 'Hawaii': 'us', 'Alaska': 'us',
    'Republic of Korea': 'kr', 'South Korea': 'kr', 'North Korea': 'kp',
    'England': 'gb-eng', 'Scotland': 'gb-sct', 'Wales': 'gb-wls',
    'Northern Ireland': 'gb-nir', 'Isle of Man': 'im', 'Kaliningrad': 'ru',
    'Canary Islands': 'es', 'Balearic Islands': 'es', 'Sardinia': 'it', 'Sicily': 'it',
    'Madeira Islands': 'pt', 'Azores': 'pt', 'Crete': 'gr',
    'Dodecanese': 'gr', 'European Turkey': 'tr', 'Asiatic Turkey': 'tr',
    'Czech Republic': 'cz', 'Slovak Republic': 'sk', 'Viet Nam': 'vn',
    'Bosnia-Herzegovina': 'ba', 'North Macedonia': 'mk',
    'Dem. Rep. of the Congo': 'cd', 'Republic of the Congo': 'cg',
    'Taiwan': 'tw', 'Hong Kong': 'hk', 'Macau': 'mo', 'Peoples Rep. of China': 'cn',
    'Republic of Kosovo': 'xk',
    'United States': 'us', 'New Zealand': 'nz', 'Antarctica': 'aq',
}
SHORT_NAMES = {'Fed. Rep. of Germany': 'Germany', 'European Russia': 'Russia',
               'Asiatic Russia': 'Russia', 'United States': 'USA', 'Canary Islands': 'Canaries',
               'Peoples Rep. of China': 'China', 'Republic of Korea': 'South Korea',
               'Republic of Kosovo': 'Kosovo'}
RECEIVERS = {'sdr.rogerh.co.nz': (-38.152170, 176.070663)}
GRID = re.compile(r'[A-R]{2}[0-9]{2}(?:[A-X]{2})?')
CALL = re.compile(r'(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]+(?:/[A-Z0-9]+)*')
PREFIX_ANNOTATION = re.compile(r'\([^)]*\)|\[[^]]*\]|<[^>]*>|\{[^}]*\}|~[^~]*~')
ROW = struct.Struct('<12sHH192s')


def normalized(name):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', name)
                  .encode('ascii', 'ignore').decode().lower())


def locator_center(grid):
    lon = (ord(grid[0]) - ord('A')) * 20 + int(grid[2]) * 2 - 180
    lat = (ord(grid[1]) - ord('A')) * 10 + int(grid[3]) - 90
    if len(grid) == 6:
        lon += ((ord(grid[4]) - ord('A')) + 0.5) / 12
        lat += ((ord(grid[5]) - ord('A')) + 0.5) / 24
    else:
        lon += 1
        lat += 0.5
    return lat, lon


def distance_km(origin, grid):
    lat1, lon1 = map(math.radians, origin)
    lat2, lon2 = map(math.radians, locator_center(grid))
    a = (math.sin((lat2 - lat1) / 2) ** 2 +
         math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return round(12742 * math.asin(min(1, math.sqrt(a))))


def sender_and_grid(message):
    words = message.split()
    # WSJT-X appends its AP decoding indicator after the message text.
    if words and re.fullmatch(r'a[1-8]', words[-1]):
        words.pop()
    if not words:
        return '', None
    if words[0] in ('CQ', 'QRZ', 'DE'):
        start = 2 if words[0] == 'CQ' and len(words) >= 3 and not CALL.fullmatch(words[1]) else 1
    else:
        start = 1
        if not (CALL.fullmatch(words[0].strip('<>')) or words[0] == '<...>'):
            return '', None
    if start >= len(words):
        return '', None
    call = words[start].strip('<>').upper()
    grid = words[-1].upper()
    # RR73 is a report even though it also looks like a Maidenhead square.
    return ((call, grid if len(words) > start + 1 and GRID.fullmatch(grid) and grid != 'RR73' else None)
            if CALL.fullmatch(call) else ('', None))


class Geography:
    def __init__(self, dataset, host):
        self.receiver_origin = RECEIVERS.get(host.lower().rstrip('.'))
        self.origin = self.receiver_origin
        self.exact, self.prefix = {}, {}
        self.dx_places = {}
        self.dx_rules = {}
        self.grids = {}
        self.country_names = {}
        with ZipFile(dataset) as archive:
            names = json.loads(archive.read('names.json'))
            by_name = {normalized(name): code for code, name in names.items()}
            self.flags = {Path(p).stem: archive.read(p) for p in archive.namelist()
                          if p.startswith('flags/') and p.endswith('.bin')}
            cty = archive.read('cty.dat').decode('utf-8-sig', errors='replace')
        for entry in cty.split(';'):
            header, _, rules = entry.strip().partition('\n')
            fields = header.split(':')
            if len(fields) < 9:
                continue
            name, primary = fields[0].strip(), fields[7].strip().lstrip('*')
            code = ALIASES.get(name, by_name.get(normalized(name)))
            if code:
                self.country_names.setdefault(code, names.get(code) or name)
            label = SHORT_NAMES.get(name, name)
            label = unicodedata.normalize('NFKD', label).encode('ascii', 'ignore')[:11]
            # CTY.DAT uses positive longitudes west of Greenwich.
            try:
                coords = round(float(fields[4]), 3), round(-float(fields[5]), 3)
            except ValueError:
                coords = None
            self.dx_places[primary] = (name, code, coords)
            for rule in [primary, *rules.split(',')]:
                key = PREFIX_ANNOTATION.sub('', rule).strip().upper()
                if key:
                    self.dx_rules[key] = primary
                if key.startswith('='):
                    self.exact[key[1:]] = (label, code, fields[3].strip())
                elif key:
                    self.prefix[key] = (label, code, fields[3].strip())

    def set_locator(self, locator):
        if locator and not GRID.fullmatch(locator):
            raise ValueError(f'Locator Maidenhead non valido: {locator}')
        self.origin = locator_center(locator) if locator else self.receiver_origin

    def country(self, call):
        return self.entity(call)[:2]

    def rule(self, call):
        if call in self.exact:
            return '=' + call
        parts = call.split('/')
        station = max(parts, key=len)
        operating = next((p for p in parts if p != station and p in self.prefix), station)
        # KG4 with a two-letter suffix is Guantánamo; US district 4 uses one or three.
        if operating == station and re.fullmatch(r"KG4(?:[A-Z]|[A-Z]{3})", station):
            operating = "K"
        for length in range(len(operating), 0, -1):
            entry = self.prefix.get(operating[:length])
            if entry:
                return operating[:length]
        return ''

    def entity(self, call):
        key = self.rule(call)
        return self.exact[call] if key.startswith('=') else self.prefix.get(key, (b'---', None, None))

    def dx_place(self, call):
        """Return the matching entity and its centre, never a station fix."""
        primary = self.dx_rules.get(self.rule(call), '')
        return (primary, *self.dx_places.get(primary, ('', None, None)))

    def rows(self, messages):
        senders = [sender_and_grid(message) for message in messages]
        if len(self.grids) >= 2048:
            self.grids.clear()
        for call, grid in senders:
            if grid:
                self.grids[call] = grid
        for call, grid in senders:
            label, code = self.country(call)
            flag = self.flags.get(code)
            grid = grid or self.grids.get(call)
            km = distance_km(self.origin, grid) if self.origin and grid else 65535
            yield ROW.pack(label, km, flag is not None, flag or bytes(192))
