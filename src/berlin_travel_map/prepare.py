import csv
import io
import json
import math
import zipfile
from array import array

import numpy as np
import osmium
from osmium.osm import Node, Way


class Streets(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.ids: dict[int, int] = {}
        self.coords: list[tuple[float, float]] = []
        self.edges = array("i")
        self.addresses: dict[str, tuple[float, float]] = {}

    def address(self, obj: Node | Way, p: tuple[float, float]):
        tags = obj.tags
        street = tags.get("addr:street")
        if street and tags.get("addr:housenumber"):
            postcode = tags.get("addr:postcode", "")
            self.addresses[
                f"{street} {tags['addr:housenumber']}, {postcode} Berlin"
            ] = p

    def node(self, n: Node):
        if "addr:street" in n.tags:
            self.address(n, (n.location.lon, n.location.lat))

    def way(self, w: Way):
        t = w.tags
        if "addr:street" in t and len(w.nodes):
            self.address(w, (w.nodes[0].lon, w.nodes[0].lat))
        if t.get("highway") not in {
            "footway",
            "pedestrian",
            "path",
            "steps",
            "residential",
            "tertiary",
            "secondary",
            "primary",
            "service",
            "unclassified",
            "living_street",
            "track",
            "road",
            "cycleway",
        }:
            return
        if t.get("foot", t.get("access")) in ("private", "no", "use_sidepath") or (
            t["highway"] == "cycleway" and not t.get("foot")
        ):
            return
        prev = None
        for n in w.nodes:
            i = self.ids.setdefault(n.ref, len(self.ids))
            if i == len(self.coords):
                self.coords.append((n.lon, n.lat))
            x, y = self.coords[i]
            if prev is not None:
                a, b = self.coords[prev]
                self.edges.extend(
                    (
                        prev,
                        i,
                        max(
                            1,
                            round(math.hypot((x - a) * 67700, (y - b) * 111200) / 1.35),
                        ),
                    )
                )
            prev = i


def streets():
    s = Streets()
    s.apply_file("data/berlin.osm.pbf", locations=True, idx="flex_mem")
    np.save("data/coords", s.coords)
    s.edges.tofile(open("data/edges", "wb"))
    json.dump(s.addresses, open("data/addresses.json", "w"), ensure_ascii=False)


def timetable():
    z = zipfile.ZipFile("data/vbb.zip")

    def rows(name: str):
        return csv.DictReader(
            io.TextIOWrapper(z.open(name + ".txt"), encoding="utf-8-sig")
        )

    modes = {
        "400": 1,
        "109": 2,
        "900": 4,
        "700": 8,
        "3": 8,
        "100": 16,
        "106": 16,
        "2": 16,
        "1000": 32,
    }
    routes = {
        r["route_id"]: (modes.get(r["route_type"], 0), r["route_short_name"])
        for r in rows("routes")
    }
    trips = {
        r["trip_id"]: (int(r["service_id"]), *routes[r["route_id"]])
        for r in rows("trips")
    }
    stops = {
        r["stop_id"]: (r["stop_name"], float(r["stop_lon"]), float(r["stop_lat"]))
        for r in rows("stops")
        if r["location_type"] in ("", "0")
    }
    ids = {k: i for i, k in enumerate(stops)}
    json.dump(
        [list(stops.values()), list(rows("calendar")), list(rows("calendar_dates"))],
        open("data/schedule.json", "w"),
    )
    times: dict[str, int] = {}

    def seconds(t: str):
        if t not in times:
            h, m, s = map(int, t.split(":"))
            times[t] = 3600 * h + 60 * m + s
        return times[t]

    events = array("i")
    lines: list[str] = []
    last = None
    for trip, stop, seq, pick, drop, _, arr, dep in csv.reader(
        io.TextIOWrapper(z.open("stop_times.txt"))
    ):
        if trip == "trip_id":
            continue
        service, mode, line = trips[trip]
        if trip != last:
            assert int(seq) in (0, 1)
            lines.append(line)
            last = trip
        events.extend(
            (
                ids[stop],
                seconds(arr),
                seconds(dep),
                len(lines) - 1,
                service,
                mode,
                int(pick == "0" or not pick),
                int(drop == "0" or not drop),
            )
        )
    events.tofile(open("data/events", "wb"))
    json.dump(lines, open("data/lines.json", "w"))


if __name__ == "__main__":
    streets()
    timetable()
