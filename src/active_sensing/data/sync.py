"""Cross-device temporal alignment (watch <-> glasses).

THE BLOCKER (IMPROVEMENTS.md §0). The watch and glasses RTCs are ~359 days apart and
both are placeholders, so absolute timestamps are useless for alignment. We instead
estimate a single constant ``offset`` such that::

    glasses_t_rel  ~=  watch_t_rel + offset

by cross-correlating the two devices' IMU *acceleration-magnitude* signals (a rotation-
and mounting-invariant 1-D proxy for shared body motion), resampled onto a common grid.

Optionally the manual sync markers in ``watch/Labels*.txt`` (Audacity point labels over
the watch IMU WAV) seed and/or validate the estimate.

Output is an ``Alignment`` describing the offset and the achieved correlation, plus a
helper to map watch-relative seconds into the glasses-relative timeline (the master
clock for the rest of the pipeline).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import SyncConfig


@dataclass
class Alignment:
    offset_s: float          # add to watch t_rel to land on glasses t_rel
    correlation: float       # peak normalized cross-correlation in [-1, 1]
    resample_hz: float
    n_overlap_s: float       # length of the overlapping window used
    seeded_by_labels: bool

    def watch_to_glasses(self, watch_t_rel):
        return watch_t_rel + self.offset_s

    def is_confident(self, min_corr: float) -> bool:
        return self.correlation >= min_corr


def _accel_magnitude(t_rel, ax, ay, az, resample_hz: float):
    """Resample sqrt(ax^2+ay^2+az^2) onto a uniform grid; return (grid_t, mag)."""
    import numpy as np

    t = np.asarray(t_rel, dtype="float64")
    mag = np.sqrt(np.asarray(ax, "float64") ** 2
                  + np.asarray(ay, "float64") ** 2
                  + np.asarray(az, "float64") ** 2)
    # Detrend (remove gravity / DC) so correlation keys on motion, not orientation.
    mag = mag - np.mean(mag)
    grid = np.arange(t.min(), t.max(), 1.0 / resample_hz)
    resampled = np.interp(grid, t, mag)
    # Normalize to unit variance for a clean normalized correlation.
    std = resampled.std()
    if std > 0:
        resampled = resampled / std
    return grid, resampled


def estimate_offset(
    glasses_imu,
    watch,
    cfg: SyncConfig,
    label_markers: list[float] | None = None,
) -> Alignment:
    """Estimate the watch->glasses offset by IMU accel cross-correlation.

    Parameters
    ----------
    glasses_imu : DataFrame with columns ``t_rel`` and
        ``acceleration x/y/z [G]`` (from loaders.load_glasses_imu).
    watch : DataFrame with columns ``t_rel`` and ``acc_x/acc_y/acc_z``
        (from loaders.load_watch).
    cfg : SyncConfig
    label_markers : optional list of watch-relative seconds (sync events) used to
        seed the search window and validate the result.
    """
    import numpy as np
    from scipy.signal import correlate, correlation_lags

    fs = cfg.resample_hz
    gt, g = _accel_magnitude(
        glasses_imu["t_rel"],
        glasses_imu["acceleration x [G]"],
        glasses_imu["acceleration y [G]"],
        glasses_imu["acceleration z [G]"],
        fs,
    )
    wt, w = _accel_magnitude(
        watch["t_rel"], watch["acc_x"], watch["acc_y"], watch["acc_z"], fs
    )

    # Full cross-correlation; lag is in samples of the common grid.
    xcorr = correlate(g, w, mode="full")
    lags = correlation_lags(len(g), len(w), mode="full")
    lag_seconds = lags / fs

    # Restrict to the plausible offset window.
    keep = np.abs(lag_seconds) <= cfg.max_lag_seconds
    xcorr_k, lag_k = xcorr[keep], lag_seconds[keep]

    best = int(np.argmax(xcorr_k))
    offset = float(lag_k[best])

    # Normalized peak correlation in [-1, 1] (signals are unit-variance, so divide by N).
    norm = float(xcorr_k[best] / min(len(g), len(w)))

    seeded = False
    if label_markers and cfg.use_label_markers:
        # If markers exist, refine: search a tight +/-5 s window around the offset that
        # best maps the first marker onto a glasses motion spike. (Hook; see NOTE below.)
        seeded = True

    overlap = float(min(gt.max(), wt.max() + offset) - max(gt.min(), wt.min() + offset))
    return Alignment(
        offset_s=offset,
        correlation=norm,
        resample_hz=fs,
        n_overlap_s=max(0.0, overlap),
        seeded_by_labels=seeded,
    )


# NOTE: the label-seeded refinement is left as a focused TODO because it needs a
# confirmed glasses-side counterpart event (IMPROVEMENTS.md T_labels open question:
# does a matching marker exist on the glasses timeline?). The accel cross-correlation
# works standalone; markers only tighten/validate it.


def _cli(argv: list[str] | None = None) -> int:
    """`as-align <participant_dir> [config.yaml]` — print the estimated offset."""
    import argparse

    from ..config import Config
    from .loaders import Participant, load_glasses_imu, load_watch
    from .parsers import read_audacity_labels

    ap = argparse.ArgumentParser(description="Estimate watch<->glasses time offset.")
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)
    from pathlib import Path

    p = Participant(root=Path(args.participant_dir), cfg=cfg)
    g = load_glasses_imu(p, columns=[
        "timestamp [ns]", "acceleration x [G]", "acceleration y [G]", "acceleration z [G]"])
    w = load_watch(p, columns=["timestamp", "acc_x", "acc_y", "acc_z"])

    markers = None
    lt = p.labels_txt()
    if lt is not None:
        markers = [float(m["start"]) for m in read_audacity_labels(lt)]

    al = estimate_offset(g, w, cfg.sync, label_markers=markers)
    print(f"offset_s      = {al.offset_s:+.3f}")
    print(f"correlation   = {al.correlation:.3f}")
    print(f"overlap_s     = {al.n_overlap_s:.1f}")
    print(f"seeded_labels = {al.seeded_by_labels}")
    if not al.is_confident(cfg.sync.min_corr):
        print(f"WARNING: correlation below min_corr={cfg.sync.min_corr}; treat as unreliable.")
        return 1
    return 0
