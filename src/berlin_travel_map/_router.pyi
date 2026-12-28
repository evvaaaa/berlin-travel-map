import numpy as np
from numpy.typing import NDArray

def route(
    source: int,
    time: int,
    reverse: bool,
    modes: int,
    active: NDArray[np.uint8],
    streets: int,
    offsets: NDArray[np.int32],
    edges: NDArray[np.int32],
    call_offsets: NDArray[np.int32],
    calls: NDArray[np.int32],
    events: NDArray[np.int32],
    connector: NDArray[np.int32],
    trace: bool,
) -> tuple[NDArray[np.int32], NDArray[np.int32] | None]: ...
