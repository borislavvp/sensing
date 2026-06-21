"""Timestamp & unit helpers.

The dataset mixes clocks and units (see IMPROVEMENTS.md §0):

  * Glasses (Pupil Labs) export      -> nanoseconds since Unix epoch, UTC.
  * Watch/ring parsed CSV/JSON       -> milliseconds, device-local CST (UTC+8),
                                        BUT the device RTC is a placeholder, so the
                                        absolute value is NOT real wall-clock time.

Therefore: never align the two devices by absolute timestamp. Convert everything to
*seconds relative to that device's own recording start*, then apply the offset
estimated by active_sensing.data.sync.
"""
from __future__ import annotations

NS_PER_S = 1_000_000_000
MS_PER_S = 1_000
CST_UTC_OFFSET_H = 8


def ns_to_s(ns: float) -> float:
    """Nanoseconds -> seconds (float)."""
    return ns / NS_PER_S


def ms_to_s(ms: float) -> float:
    """Milliseconds -> seconds (float)."""
    return ms / MS_PER_S


def to_relative_seconds(ts, t0, *, unit: str):
    """Convert an array/scalar of timestamps to seconds since ``t0``.

    Parameters
    ----------
    ts : array-like or scalar
        Raw timestamps in ``unit``.
    t0 : same type/unit as ts
        Reference start (usually ``ts.min()``).
    unit : {"ns", "ms", "s"}
    """
    scale = {"ns": NS_PER_S, "ms": MS_PER_S, "s": 1}[unit]
    try:
        import numpy as np

        return (np.asarray(ts, dtype="float64") - float(t0)) / scale
    except Exception:
        return (ts - t0) / scale


def estimate_rate_hz(timestamps_s) -> float:
    """Estimate the mean sampling rate (Hz) from monotonically increasing seconds."""
    import numpy as np

    t = np.asarray(timestamps_s, dtype="float64")
    if t.size < 2:
        return 0.0
    span = float(t[-1] - t[0])
    return (t.size - 1) / span if span > 0 else 0.0
