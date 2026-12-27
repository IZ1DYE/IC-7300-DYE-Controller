"""Orthographic FT8 spot map shared by the web and the touch panel."""
import math
import runpy
from functools import lru_cache
from pathlib import Path

_geo = runpy.run_path(str(Path(__file__).with_name("FT8-geografia.py")))
COLORS = dict(sea="#79c5e8", land="#d7b583", coast="#795c3f", grid="#4688ab", rim="#bdeaff")

# Simplified coastlines for the offline display, ordered as longitude/latitude.
COAST = (
    ((-168,66),(-157,71),(-130,70),(-115,74),(-97,73),(-83,70),(-67,78),(-61,65),
     (-78,56),(-64,59),(-54,50),(-66,44),(-74,40),(-81,25),(-90,29),(-97,25),
     (-97,20),(-88,21),(-86,15),(-80,8),(-84,9),(-96,16),(-106,23),(-115,32),
     (-124,41),(-125,49),(-137,58),(-151,60),(-166,55),(-168,66)),
    ((-81,9),(-72,12),(-61,9),(-50,2),(-35,-6),(-39,-17),(-43,-23),(-53,-34),
     (-64,-41),(-68,-55),(-75,-51),(-75,-36),(-71,-18),(-81,-6),(-81,9)),
    ((-73,78),(-59,83),(-27,83),(-18,77),(-22,70),(-42,60),(-55,67),(-73,78)),
    ((-10,36),(-9,43),(-2,48),(3,51),(8,55),(15,56),(20,60),(20,65),(14,68),
     (26,71),(42,68),(59,70),(70,74),(98,77),(123,73),(148,72),(164,67),(178,66),
     (190,65),(164,59),(153,51),(142,53),(135,43),(129,42),(121,30),(109,22),
     (106,10),(101,6),(104,2),(100,1),(96,16),(91,22),(82,17),(78,8),(73,16),
     (69,23),(59,25),(57,18),(43,12),(34,29),(30,31),(35,36),(27,41),(15,39),
     (12,45),(8,43),(3,43),(-1,37),(-10,36)),
    ((-17,15),(-16,22),(-9,31),(-5,36),(10,37),(31,31),(35,25),(43,12),
     (51,11),(43,-3),(40,-16),(32,-30),(19,-35),(13,-24),(9,-5),(3,5),(-8,5),(-17,15)),
    ((113,-22),(114,-34),(123,-34),(133,-32),(140,-39),(150,-37),(153,-28),
     (147,-18),(143,-11),(137,-16),(131,-12),(122,-18),(113,-22)),
    ((-6,50),(-3,58),(0,56),(1,52),(-6,50)), ((-10,52),(-10,55),(-6,55),(-6,52),(-10,52)),
    ((137,35),(142,43),(146,44),(142,37),(132,32),(137,35)),
    ((49,-13),(50,-17),(47,-25),(44,-24),(49,-13)),
    ((166,-46),(175,-40),(178,-37),(175,-41),(168,-47),(166,-46)),
    ((96,5),(106,-6),(116,-8),(120,-9)), ((130,-2),(142,-4),(151,-9),(143,-9),(130,-2)),
    ((-180,-77),(-145,-75),(-110,-73),(-75,-74),(-63,-64),(-58,-69),(-45,-76),
     (0,-72),(40,-68),(80,-67),(115,-67),(150,-71),(180,-77),(0,-90),(-180,-77)),
)


def points(state, cq_only):
    locator = state.get("locator") or ""
    origin = _geo["locator_center"](locator) if _geo["GRID"].fullmatch(locator) else None
    spots = []
    if not state.get("ft8"):
        return origin, spots
    for row in state.get("messages", ()):
        message = row[3]
        cq = message.startswith("CQ ")
        if cq_only and not cq:
            continue
        call, grid = _geo["sender_and_grid"](message)
        if grid:
            spots.append(dict(call=call, grid=grid, db=row[0], cq=cq, km=row[7], flag=row[6],
                              country=row[4], code=row[5],
                              coords=_geo["locator_center"](grid), utc=state.get("slot")))
    return origin, spots


@lru_cache(maxsize=2048)
def great_circle(origin, destination):
    def vector(coords):
        lat, lon = map(math.radians, coords)
        return math.cos(lat)*math.cos(lon), math.cos(lat)*math.sin(lon), math.sin(lat)

    a, b = vector(origin), vector(destination)
    angle = math.acos(max(-1, min(1, sum(x*y for x, y in zip(a, b)))))
    if not 1e-6 < angle < math.pi - 1e-6:
        return ()
    steps = max(4, math.ceil(angle / .065))
    path = []
    for index in range(steps+1):
        fraction = index / steps
        x, y, z = [u*math.sin((1-fraction)*angle) + v*math.sin(fraction*angle) for u, v in zip(a, b)]
        path.append((math.degrees(math.atan2(z, math.hypot(x, y))), math.degrees(math.atan2(y, x))))
    return tuple(path)


def globe(origin, spots, latitude, longitude, selection=None, show_links=False, paths=(), *, outlines=COAST):
    """Return coordinates normalized to the unit disc, with far-side clipping."""
    lat0, lon0 = map(math.radians, (latitude, longitude))
    sine, cosine = math.sin(lat0), math.cos(lat0)

    def project(lat, lon):
        lat, lon = math.radians(lat), math.radians(lon) - lon0
        lng_cos = math.cos(lat) * math.cos(lon)
        return (math.cos(lat) * math.sin(lon), -(cosine * math.sin(lat) - sine * lng_cos),
                sine * math.sin(lat) + cosine * lng_cos)

    def lines(coords):
        result = []
        for a, b in zip(coords, coords[1:]):
            ax, ay, az = project(*a)
            bx, by, bz = project(*b)
            if az < 0 and bz < 0:
                continue
            if (az < 0) != (bz < 0):
                share = az / (az - bz)
                x, y = ax + share * (bx - ax), ay + share * (by - ay)
                length = math.hypot(x, y)
                if length:
                    x, y = x / length, y / length
                if az < 0:
                    ax, ay = x, y
                else:
                    bx, by = x, y
            result.append((ax, ay, bx, by))
        return result

    def land_ring(outline):
        coords = []
        for (lon, lat), (next_lon, next_lat) in zip(outline, outline[1:]):
            delta_lon = (next_lon - lon + 180) % 360 - 180
            delta_lat = next_lat - lat
            steps = max(1, math.ceil(max(abs(delta_lon), abs(delta_lat)) / 3))
            coords.extend(project(lat + delta_lat*i/steps, lon + delta_lon*i/steps) for i in range(steps))
        if not coords or not any(z >= 0 for _, _, z in coords):
            return []
        start = next(i for i, (_, _, z) in enumerate(coords) if z >= 0)
        coords = coords[start:] + coords[:start+1]
        result = [coords[0][:2]]
        exit_angle = None
        for (ax, ay, az), (bx, by, bz) in zip(coords, coords[1:]):
            if (az < 0) != (bz < 0):
                share = az / (az - bz)
                angle = math.atan2(ay + share*(by-ay), ax + share*(bx-ax))
                if bz < 0:
                    exit_angle = angle
                elif exit_angle is not None:
                    delta = (angle-exit_angle + math.pi) % math.tau - math.pi
                    steps = max(1, math.ceil(abs(delta) / .05))
                    result.extend((math.cos(exit_angle+delta*i/steps), math.sin(exit_angle+delta*i/steps))
                                  for i in range(1, steps))
                    exit_angle = None
                result.append((math.cos(angle), math.sin(angle)))
            if bz >= 0:
                result.append((bx, by))
        return result

    grid = []
    for lat in range(-60, 61, 30):
        grid.extend(lines([(lat, lon) for lon in range(-180, 181, 5)]))
    for lon in range(-180, 180, 30):
        grid.extend(lines([(lat, lon) for lat in range(-90, 91, 5)]))

    land = [ring for outline in outlines if outline[0] == outline[-1] and (ring := land_ring(outline))]
    coast = [segment for outline in outlines for segment in lines([(lat, lon) for lon, lat in outline])]
    visible = []
    for index, spot in enumerate(spots):
        x, y, depth = project(*spot["coords"])
        if depth >= 0:
            visible.append(dict(spot, index=index, x=x, y=y))
    home = project(*origin) if origin else None
    connections = []
    if origin and show_links:
        for destination in dict.fromkeys(spot["coords"] for spot in spots):
            connections.extend(lines(great_circle(origin, destination)))
    route = []
    if origin and selection is not None and 0 <= selection < len(spots):
        route = lines(great_circle(origin, spots[selection]["coords"]))
    # The RBN map can have a different transmitter for every path.
    arcs = [lines(great_circle(a, b)) for a, b in paths]
    return dict(grid=grid, land=land, coast=coast, colors=COLORS, spots=visible, arcs=arcs,
                home=home if home and home[2] >= 0 else None, route=route,
                connections=connections, count=len(spots))
