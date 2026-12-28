"""Integration checks against the local import, not a synthetic timetable."""

import time
import unittest
from datetime import date
from pathlib import Path

if not Path("data/ready").exists():
    raise unittest.SkipTest("Local routing indexes required")

from berlin_travel_map import api


class Routing(unittest.TestCase):
    def test_reverse_replay(self):
        flags = api.services(api.default())
        dest = api.snap(13.413, 52.521)
        origin = api.snap(13.332, 52.507)
        deadline = 8 * 3600 + 1800
        costs, parents = api.router.solve(dest, deadline, True, 63, flags, True)
        duration = int(costs[origin])
        self.assertLess(duration, 7201)
        assert parents is not None
        legs = api.journey(origin, deadline, True, costs, parents)
        assert legs is not None
        self.assertTrue(any("line" in leg for leg in legs))
        for cell in api.cells[::17]:
            route = api.journey(int(cell), deadline, True, costs, parents)
            if route and sum("line" in leg for leg in route) >= 2:
                total = sum(
                    leg["arr"] - leg["dep"]
                    if "line" in leg
                    else (leg["wait"] if "wait" in leg else leg["walk"])
                    for leg in route
                )
                self.assertEqual(total, costs[cell])
                break
        else:
            self.fail("No transfer itinerary found")
        for delta in (0, 1):
            start = deadline - duration + delta
            result, _ = api.router.solve(origin, start, False, 63, flags)
            self.assertEqual(start + int(result[dest]) <= deadline, delta == 0)
        walk, _ = api.router.solve(dest, deadline, True, 0, flags)
        self.assertGreater(walk[origin], duration)

    def test_surface(self):
        args: tuple[float, float, date, int, bool, int] = (
            13.413,
            52.521,
            api.default(),
            510,
            True,
            63,
        )
        before = time.perf_counter()
        cells = api.surface(*args)
        print(len(cells), "points;", time.perf_counter() - before, "seconds")
        self.assertTrue(cells)
        _, _, mean, i = cells[len(cells) // 2]
        samples = api.surface(*args, int(i))
        self.assertEqual(round(sum(s["seconds"] for s in samples) / 3), mean)


if __name__ == "__main__":
    unittest.main()
