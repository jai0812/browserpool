"""Checks that reject malformed traces before they reach the engine."""

from typing import Any

import numpy as np
from numpy.typing import NDArray

from browserpool.schemas import NEVER, Trace


class InvalidTraceError(ValueError):
    """The trace breaks the schema."""


def validate(trace: Trace) -> None:
    """Raise InvalidTraceError on a bad trace; otherwise make its arrays read-only."""
    size = len(trace)
    columns: dict[str, NDArray[Any]] = {
        "arrival_us": trace.arrival_us,
        "dwell_us": trace.dwell_us,
        "deadline_us": trace.deadline_us,
        "cancel_us": trace.cancel_us,
        "timeout_us": trace.timeout_us,
        "profile": trace.profile,
        "tenant": trace.tenant,
    }
    for name, column in columns.items():
        expected = np.int8 if name in ("profile", "tenant") else np.int64
        if column.shape != (size,) or column.dtype != expected:
            raise InvalidTraceError(f"{name} must be a {expected.__name__} column of {size} rows")

    offset = trace.start.utcoffset()
    problems = {
        "start must be in UTC": offset is None or offset.total_seconds() != 0,
        "horizon must be positive": trace.horizon_us <= 0,
        "arrivals must be sorted": bool(np.any(np.diff(trace.arrival_us) < 0)),
        "arrivals must fall in [0, horizon)": bool(
            np.any((trace.arrival_us < 0) | (trace.arrival_us >= trace.horizon_us))
        ),
        "dwell must not be negative": bool(np.any(trace.dwell_us < 0)),
        "deadline must not be negative": bool(np.any(trace.deadline_us < 0)),
        "timeout must be positive": bool(np.any(trace.timeout_us <= 0)),
        "cancellation must be positive or absent": bool(
            np.any((trace.cancel_us <= 0) & (trace.cancel_us != NEVER))
        ),
        "profile must be known": _out_of_range(trace.profile, len(trace.profiles)),
        "tenant must be known": _out_of_range(trace.tenant, len(trace.tenants)),
    }
    for message, failed in problems.items():
        if failed:
            raise InvalidTraceError(message)
    for column in columns.values():
        column.flags.writeable = False


def _out_of_range(codes: np.ndarray[tuple[int], np.dtype[np.int8]], size: int) -> bool:
    return bool(np.any((codes < 0) | (codes >= size)))
