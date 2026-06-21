"""Evaluation metrics (initial.md §7.2).

Pure-numpy where possible so metrics are testable without torch. Covers:
  * context accuracy (top-1 / top-3)
  * temporal fragmentation
  * sensing efficiency (duty cycle)
  * attention-event coverage
  * privacy exposure (delegated to eval.privacy)
"""
from __future__ import annotations


def top_k_accuracy(logits_or_probs, targets, k: int = 1) -> float:
    """Top-k accuracy. ``targets`` may contain -1 (ignored)."""
    import numpy as np

    p = np.asarray(logits_or_probs)
    y = np.asarray(targets)
    valid = y >= 0
    if valid.sum() == 0:
        return float("nan")
    topk = np.argsort(-p[valid], axis=-1)[:, :k]
    hit = (topk == y[valid][:, None]).any(axis=-1)
    return float(hit.mean())


def fragmentation_score(predictions) -> float:
    """Fraction of adjacent timesteps where the predicted context changes.

    Lower = more temporally consistent (initial.md §7.2). Note (IMPROVEMENTS.md §4):
    this rewards smoothness, so report it ALONGSIDE accuracy, never alone.
    """
    import numpy as np

    pred = np.asarray(predictions)
    if pred.size < 2:
        return 0.0
    return float((pred[1:] != pred[:-1]).mean())


def duty_cycle(active_mask) -> float:
    """Fraction of timesteps a modality was ACTIVE (sensing efficiency)."""
    import numpy as np

    m = np.asarray(active_mask, dtype=bool)
    return float(m.mean()) if m.size else 0.0


def attention_event_coverage(event_times, active_intervals, tol: float = 0.0) -> float:
    """Fraction of attention events that fall inside an ACTIVE camera interval.

    Parameters
    ----------
    event_times : list[float] — times of user photo/video/query events (seconds).
    active_intervals : list[(start, end)] — camera-active windows (seconds).
    tol : float — slack added to each interval edge.
    """
    if not event_times:
        return float("nan")
    covered = 0
    for t in event_times:
        if any(s - tol <= t <= e + tol for s, e in active_intervals):
            covered += 1
    return covered / len(event_times)


def mask_to_intervals(times, active_mask):
    """Convert a per-timestep boolean mask to a list of (start, end) active intervals."""
    import numpy as np

    times = np.asarray(times)
    m = np.asarray(active_mask, dtype=bool)
    intervals = []
    start = None
    for i, on in enumerate(m):
        if on and start is None:
            start = times[i]
        elif not on and start is not None:
            intervals.append((float(start), float(times[i - 1])))
            start = None
    if start is not None:
        intervals.append((float(start), float(times[-1])))
    return intervals
