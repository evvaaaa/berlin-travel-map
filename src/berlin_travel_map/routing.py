"""Build compact street and timetable indexes once per process."""

import numpy as np
from numpy.typing import NDArray

from ._router import route

IntArray = NDArray[np.int32]


def _group(rows: IntArray, size: int) -> tuple[IntArray, IntArray]:
    """Return offsets and a permutation grouping entries by vertex."""
    counts = np.bincount(rows, minlength=size)
    offsets = np.empty(size + 1, np.int32)
    offsets[0] = 0
    np.cumsum(counts, out=offsets[1:])
    return offsets, np.argsort(rows, kind="stable").astype(np.int32)


class Router:
    def __init__(
        self,
        streets: int,
        edges: IntArray,
        stop_nodes: IntArray,
        connector: IntArray,
        events: IntArray,
    ):
        self.streets = streets
        self.events = events
        self.connector = connector
        if len(stop_nodes) != len(connector):
            raise ValueError("Each stop needs a connector duration")
        if np.any(edges[:, :2] >= streets) or np.any(edges < 0):
            raise ValueError("Invalid walking edge")
        if np.any(stop_nodes >= streets) or np.any(connector < 0):
            raise ValueError("Invalid stop connector")
        if np.any(events[:, 0] < 0) or np.any(events[:, 0] >= len(stop_nodes)):
            raise ValueError("Invalid timetable stop")

        # Walk both ways on streets. After riding, exit via a one-way
        # platform connector. Boarding pays the other connector in route().
        linked = np.flatnonzero(stop_nodes >= 0).astype(np.int32)
        links = np.column_stack(
            (streets + linked, stop_nodes[linked], connector[linked])
        )
        directed = np.vstack((edges, edges[:, [1, 0, 2]], links))
        self.offsets, order = _group(directed[:, 0], streets + len(stop_nodes))
        self.edges = np.ascontiguousarray(directed[order, 1:])
        del directed, order

        origins = stop_nodes[events[:, 0]]
        valid = np.flatnonzero(origins >= 0).astype(np.int32)
        self.call_offsets, order = _group(origins[valid], streets)
        self.calls = valid[order]

    def solve(
        self,
        source: int,
        t: int,
        reverse: bool,
        modes: int,
        flags: NDArray[np.uint8],
        trace: bool = False,
    ) -> tuple[IntArray, IntArray | None]:
        if not 0 <= source < self.streets:
            raise ValueError("Invalid source vertex")
        return route(
            source,
            t,
            reverse,
            modes,
            flags,
            self.streets,
            self.offsets,
            self.edges,
            self.call_offsets,
            self.calls,
            self.events,
            self.connector,
            trace,
        )
