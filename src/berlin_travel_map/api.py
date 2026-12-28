import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from itertools import islice
from pathlib import Path
from threading import Lock
from typing import TypedDict
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from numpy.typing import NDArray
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from .routing import Router

app = FastAPI()


@app.get("/api/basemap")
def basemap():
    return FileResponse(
        "data/berlin.geojson.gz",
        media_type="application/geo+json",
        headers={"Content-Encoding": "gzip", "Cache-Control": "no-cache"},
    )


scale = np.array([67700, 111200])
coords = np.load("data/coords.npy")
n = len(coords)
edges = np.fromfile("data/edges", np.int32).reshape(-1, 3)


def main_component(edges: NDArray[np.int32]):
    a, b, _ = edges.T
    g = csr_matrix((np.ones(len(a), dtype="b"), (a, b)), shape=(n, n))
    _, labels = connected_components(g, directed=False)
    return np.where(labels == np.bincount(labels).argmax())[0]


nodes = main_component(edges)
tree = cKDTree(coords[nodes] * scale)
stops, calendar, exceptions = json.loads(Path("data/schedule.json").read_text())
lines = json.loads(Path("data/lines.json").read_text())
events = np.memmap("data/events", dtype=np.int32, mode="r").reshape(-1, 8)
dist, near = tree.query(np.array([s[1:] for s in stops]) * scale)
indices = np.where(dist <= 250)[0]
connector = (30 + np.ceil(dist / 1.35)).astype(np.int32)
stop_nodes = np.full(len(stops), -1, np.int32)
stop_nodes[indices] = nodes[near[indices]]
router = Router(n, edges, stop_nodes, connector, events)
del edges
addresses: dict[str, list[float]] = json.loads(Path("data/addresses.json").read_text())
addresses.update({name: [x, y] for name, x, y in stops if name.endswith("(Berlin)")})
lock = Lock()


def snap(x: float, y: float):
    d, i = tree.query(np.array([x, y]) * scale)
    if not d <= 300:
        raise HTTPException(422, "Choose a point near a Berlin walking street.")
    return int(nodes[i])


def grid():
    points = np.mgrid[13.08:13.78:0.008, 52.33:52.69:0.005].reshape(2, -1).T
    d, i = tree.query(points * scale)
    return nodes[i[d < 210]]


cells = grid()


@lru_cache(32)
def services(day: date):
    key = day.strftime("%Y%m%d")
    weekday = day.strftime("%A").lower()
    flags = np.zeros(int(events[:, 4].max()) + 1, np.uint8)
    for r in calendar:
        if r["start_date"] <= key <= r["end_date"]:
            flags[int(r["service_id"])] = int(r[weekday])
    for r in exceptions:
        if r["date"] == key:
            flags[int(r["service_id"])] = r["exception_type"] == "1"
    if not flags.any():
        raise HTTPException(
            422, "No service for this date. Refresh VBB data or change date."
        )
    return flags


@app.get("/api/default")
def default():
    today = datetime.now(ZoneInfo("Europe/Berlin")).date()
    return today + timedelta(days=(2 - today.weekday()) % 7)


@app.get("/api/search")
def search(q: str = Query(min_length=3)):
    words = q.casefold().split()
    return list(
        islice(
            (
                [k, *v]
                for k, v in addresses.items()
                if all(
                    (
                        w in k.replace(",", " ").split()
                        if w.isdecimal()
                        else w in k.casefold()
                    )
                    for w in words
                )
            ),
            7,
        )
    )


class Ride(TypedDict):
    line: str
    start: str
    end: str
    dep: int
    arr: int


class Walk(TypedDict):
    walk: int


class Wait(TypedDict):
    wait: int


Leg = Ride | Walk | Wait


class Sample(TypedDict):
    time: int
    seconds: int
    legs: list[Leg] | None


def journey(
    target: int,
    t: int,
    reverse: bool,
    costs: NDArray[np.int32],
    parents: NDArray[np.int32],
):
    if costs[target] > 7200:
        return None
    legs: list[Leg] = []
    walk = 0

    def flush():
        nonlocal walk
        if walk:
            legs.append({"walk": walk})
        walk = 0

    while True:
        prev, i, j = map(int, parents[target])
        if prev < 0:
            break
        if i < 0:
            walk += int(costs[target] - costs[prev])
        else:
            flush()
            a, b = events[i], events[j]
            if reverse:
                a, b = b, a
            legs.append(
                {
                    "line": lines[a[3]],
                    "start": stops[a[0]][0],
                    "end": stops[b[0]][0],
                    "dep": int(a[2]),
                    "arr": int(b[1]),
                }
            )
            walk = int(connector[events[i, 0]])
            wait = (
                abs(int(events[i, 1 if reverse else 2]) - t) - int(costs[prev]) - walk
            )
            if wait:
                legs.append({"wait": wait})
        target = prev
    flush()
    return legs if reverse else legs[::-1]


@app.get("/api/map")
def surface(
    x: float,
    y: float,
    day: date,
    minute: int = Query(510, ge=15, le=1424),
    reverse: bool = True,
    modes: int = Query(63, ge=0, le=63),
    point: int | None = None,
):
    source = snap(x, y)
    if point is not None and not 0 <= point < len(cells):
        raise HTTPException(422, "Invalid cell")
    with lock:
        flags = services(day)
        samples: list[Sample] = []
        surfaces: list[NDArray[np.int32]] = []
        for offset in (-15, 0, 15):
            t = (minute + offset) * 60
            costs, parents = router.solve(
                source, t, reverse, modes, flags, point is not None
            )
            if point is not None:
                assert parents is not None
                v = int(cells[point])
                samples.append(
                    {
                        "time": t,
                        "seconds": int(costs[v]),
                        "legs": journey(v, t, reverse, costs, parents),
                    }
                )
            else:
                surfaces.append(costs[cells])
        if point is not None:
            return samples
        valid = np.where(np.max(surfaces, axis=0) <= 7200)[0]
        return np.column_stack(
            (coords[cells[valid]], np.mean(surfaces, axis=0)[valid].round(), valid)
        ).tolist()


app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
