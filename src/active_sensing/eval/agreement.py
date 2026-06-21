"""Agreement analysis (initial.md §7.4): do gain spikes align with human attention?

Two human-attention signals:
  * Sparse capture events (photo/video/query) — ABSENT in p1's export (IMPROVEMENTS.md
    T_attn); supported here for when interaction logs arrive.
  * Gaze fixations / dwell — the available proxy (IMPROVEMENTS.md T5). Defensible as a
    correlate of information-seeking, not ground truth.

Reports correlation between predicted gain(t) and the attention signal, plus event-locked
analysis (does gain rise *before* a capture / long fixation?).
"""
from __future__ import annotations


def gain_attention_correlation(predicted_gain, attention_signal) -> dict[str, float]:
    """Pearson + Spearman correlation between predicted gain and an attention signal."""
    import numpy as np
    from scipy.stats import pearsonr, spearmanr

    g = np.asarray(predicted_gain, dtype="float64")
    a = np.asarray(attention_signal, dtype="float64")
    n = min(len(g), len(a))
    g, a = g[:n], a[:n]
    return {
        "pearson": float(pearsonr(g, a)[0]),
        "spearman": float(spearmanr(g, a)[0]),
    }


def fixation_dwell_signal(fixations_df, grid_times, *, dwell_col: str = "duration [ms]"):
    """Build a per-timestep gaze-dwell signal on the master grid from fixations.

    For each grid time, sum the dwell (ms) of fixations overlapping a small window. A
    cheap, interpretable "how engaged were the eyes here" curve to correlate with gain.
    """
    import numpy as np

    grid = np.asarray(grid_times, dtype="float64")
    sig = np.zeros_like(grid)
    starts = fixations_df["start_t_rel"].to_numpy()
    ends = fixations_df["end_t_rel"].to_numpy()
    dwell = fixations_df[dwell_col].to_numpy()
    for s, e, d in zip(starts, ends, dwell):
        sel = (grid >= s) & (grid <= e)
        sig[sel] += d
    return sig


def event_locked_gain(predicted_gain, grid_times, event_times,
                      window: float = 5.0):
    """Average gain in a +/- window around each event (lead/lag analysis).

    Returns (offsets, mean_gain) where offsets are seconds relative to the event; a peak
    at negative offset means gain rises *before* the human acts.
    """
    import numpy as np

    grid = np.asarray(grid_times, dtype="float64")
    g = np.asarray(predicted_gain, dtype="float64")
    dt = float(np.median(np.diff(grid))) if len(grid) > 1 else 0.5
    n = int(window / dt)
    offsets = np.arange(-n, n + 1) * dt
    acc = np.zeros(2 * n + 1)
    cnt = 0
    for et in event_times:
        idx = int(np.argmin(np.abs(grid - et)))
        lo, hi = idx - n, idx + n + 1
        if lo >= 0 and hi <= len(g):
            acc += g[lo:hi]
            cnt += 1
    return offsets, (acc / cnt if cnt else acc)
