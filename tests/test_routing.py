"""Exercise the packaged extension without a regional data download."""

import numpy as np
import pytest

from berlin_travel_map.routing import Router


@pytest.fixture
def router() -> Router:
    # A 200-second walk or a ride departing at 100 and arriving at 150.
    # Each platform is ten seconds from its street vertex.
    return Router(
        streets=3,
        edges=np.array([[0, 1, 200], [1, 2, 7000]], np.int32),
        stop_nodes=np.array([0, 1], np.int32),
        connector=np.array([10, 10], np.int32),
        events=np.array(
            [[0, 100, 100, 0, 0, 1, 1, 0], [1, 150, 150, 0, 0, 1, 0, 1]],
            np.int32,
        ),
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_timetable_and_trace(router: Router, reverse: bool):
    source, target, time = (1, 0, 160) if reverse else (0, 1, 90)
    active = np.ones(1, np.uint8)
    costs, parents = router.solve(source, time, reverse, 1, active, trace=True)
    assert costs[target] == 70
    assert parents is not None
    platform = parents[target, 0]
    assert parents[platform].tolist() == [source, source, target]

    # Miss the connection by one second, in either direction.
    missed = time - 1 if reverse else time + 1
    costs, _ = router.solve(source, missed, reverse, 1, active)
    assert costs[target] == 200


@pytest.mark.parametrize(("mode", "service"), [(0, 1), (1, 0)])
def test_walk_at_horizon(router: Router, mode: int, service: int):
    costs, parents = router.solve(0, 90, False, mode, np.array([service], np.uint8))
    assert costs.tolist() == [0, 200, 7200, 7201, 7201]
    assert parents is None
