# cython: language_level=3, wraparound=False, boundscheck=True
"""Time-dependent Dijkstra with one queue bucket per elapsed second."""

import numpy as np

DEF HORIZON = 7200

cdef inline int relax(int v, int cost, int u, int board, int exit_index,
                      int[::1] dist, int[:,::1] parents, int[::1] head,
                      int[::1] prev, int[::1] nxt) except -1 nogil:
    cdef int old
    old = dist[v]
    if cost < 0 or cost >= old:
        return 0
    # One intrusive list per second. Unlink before decreasing a queued key.
    if old <= HORIZON:
        if prev[v] < 0:
            head[old] = nxt[v]
        else:
            nxt[prev[v]] = nxt[v]
        if nxt[v] >= 0:
            prev[nxt[v]] = prev[v]
    dist[v] = cost
    prev[v] = -1
    nxt[v] = head[cost]
    if head[cost] >= 0:
        prev[head[cost]] = v
    head[cost] = v
    if len(parents):
        parents[v, 0] = u
        parents[v, 1] = board
        parents[v, 2] = exit_index
    return 0


def route(int source, int time, bint reverse, int modes,
          const unsigned char[::1] active, int streets,
          const int[::1] offsets, const int[:,::1] edges,
          const int[::1] call_offsets, const int[::1] calls,
          const int[:,::1] events, const int[::1] connector, bint trace):
    """Find all costs, optionally recording predecessor and transit event indices."""
    cdef int size = len(offsets) - 1
    costs = np.full(size, HORIZON + 1, np.int32)
    paths = np.empty((size if trace else 0, 3), np.int32)
    cdef int[::1] dist = costs
    cdef int[:,::1] parents = paths
    cdef int[::1] head = np.full(HORIZON + 1, -1, np.int32)
    cdef int[::1] prev = np.empty(size, np.int32)
    cdef int[::1] nxt = np.empty(size, np.int32)
    cdef unsigned char[::1] scanned = np.zeros(len(events), np.uint8)
    cdef int d, u, k, i, j, wait, cost
    cdef int direction = -1 if reverse else 1
    # Event columns: stop, arrival, departure, trip, service, mode, pickup, drop.
    cdef int enter = 1 if reverse else 2
    cdef int leave = 2 if reverse else 1
    cdef int pickup = 7 if reverse else 6
    cdef int drop = 6 if reverse else 7
    with nogil:
        relax(source, 0, -1, -1, -1, dist, parents, head, prev, nxt)
        for d in range(HORIZON + 1):
            while head[d] >= 0:
                u = head[d]
                head[d] = nxt[u]
                if head[d] >= 0:
                    prev[head[d]] = -1
                for k in range(offsets[u], offsets[u + 1]):
                    relax(
                        edges[k, 0],
                        d + edges[k, 1],
                        u,
                        -1,
                        -1,
                        dist,
                        parents,
                        head,
                        prev,
                        nxt,
                    )
                if u >= streets:
                    continue
                for k in range(call_offsets[u], call_offsets[u + 1]):
                    i = calls[k]
                    if not (
                        events[i, 5] & modes and active[events[i, 4]] and events[i, pickup]
                    ):
                        continue
                    wait = direction * (events[i, enter] - time)
                    if wait > HORIZON or wait < d + connector[events[i, 0]]:
                        continue
                    j = i + direction
                    while 0 <= j < len(events) and events[j, 3] == events[i, 3]:
                        if scanned[j]:
                            break
                        scanned[j] = 1
                        cost = direction * (events[j, leave] - time)
                        if cost > HORIZON:
                            break
                        if events[j, drop]:
                            relax(
                                streets + events[j, 0],
                                cost,
                                u,
                                i,
                                j,
                                dist,
                                parents,
                                head,
                                prev,
                                nxt,
                            )
                        j += direction
    return costs, paths if trace else None
