"""Materialize real recordings into the timestep ``arrays`` dict.

This is the real-data counterpart to ``data/synthetic.py``: it turns aligned streams + cached
Phase-0 artifacts into exactly the same array schema consumed by ``ArrayTimestepDataset`` (so
training / simulation code is identical for synthetic and real data). See dataset.py docstring
for the schema.

Inputs it expects to exist (produced by the Phase-0 scripts):
  * outputs/<p>/context.npz   -> arrays (frame_t_rel, context)   [scripts/02_cluster_context]
  * outputs/<p>/frame_emb.npy -> (N_frames, Dv) embeddings       [scripts/02_cluster_context]
  * optional outputs/<p>/audio_feat.npz -> (audio_t_rel, feat)   [optional]

Everything is placed on the GLASSES timeline (the master clock); the watch streams are shifted
by the estimated ``Alignment.offset_s`` first.
"""
from __future__ import annotations

from pathlib import Path

from ..config import Config
from .loaders import Participant


# --------------------------------------------------------------------------- #
# Small resampling helpers (numpy).
# --------------------------------------------------------------------------- #
def _window_resample(times, values, centers, half_window: float, n_out: int):
    """For each center, linearly resample ``values`` over [c-half, c+half] to n_out points.

    times (N,), values (N,C), centers (T,) -> (T, C, n_out) float32.
    """
    import numpy as np

    times = np.asarray(times, dtype="float64")
    values = np.asarray(values, dtype="float64")
    C = values.shape[1]
    out = np.zeros((len(centers), C, n_out), dtype="float32")
    rel = np.linspace(-half_window, half_window, n_out)
    for i, c in enumerate(centers):
        grid = c + rel
        for ch in range(C):
            out[i, ch] = np.interp(grid, times, values[:, ch])
    return out


def _nearest_index(src_times, query_times):
    """For each query time, index of the nearest src time (both seconds, sorted)."""
    import numpy as np

    src = np.asarray(src_times, dtype="float64")
    q = np.asarray(query_times, dtype="float64")
    idx = np.searchsorted(src, q)
    idx = np.clip(idx, 1, len(src) - 1)
    left, right = src[idx - 1], src[idx]
    idx = idx - ((q - left) < (right - q))
    return np.clip(idx, 0, len(src) - 1)


# --------------------------------------------------------------------------- #
# Main entry.
# --------------------------------------------------------------------------- #
def materialize_arrays(participant: Participant, alignment, cfg: Config, *,
                       include_audio: bool = False) -> dict:
    """Build the timestep ``arrays`` dict for one real recording.

    Output keys mirror data.synthetic.generate_arrays so ArrayTimestepDataset / training /
    simulate work unchanged.
    """
    import numpy as np

    from .loaders import load_glasses_imu, load_fixations, load_watch

    cache = Path(cfg.paths.outputs_root) / participant.root.name
    ctx_path = cache / "context.npz"
    emb_path = cache / "frame_emb.npy"
    if not ctx_path.exists() or not emb_path.exists():
        raise FileNotFoundError(
            f"Missing Phase-0 caches in {cache}. Run scripts/01_extract_frames.py and "
            f"scripts/02_cluster_context.py first (or use data.synthetic for dry runs)."
        )

    # ---- master grid (glasses timeline, overlapping window) ------------ #
    overlap = float(alignment.n_overlap_s)
    grid = np.arange(0.0, overlap, 1.0 / cfg.timestep_hz)
    T = len(grid)
    timespans = np.full(T, 1.0 / cfg.timestep_hz, dtype="float32")

    # ---- glasses IMU windows (6 channels) ------------------------------ #
    gimu = load_glasses_imu(participant, columns=[
        "timestamp [ns]",
        "gyro x [deg/s]", "gyro y [deg/s]", "gyro z [deg/s]",
        "acceleration x [G]", "acceleration y [G]", "acceleration z [G]",
    ])
    g_t = gimu["t_rel"].to_numpy()
    g_vals = gimu[[
        "gyro x [deg/s]", "gyro y [deg/s]", "gyro z [deg/s]",
        "acceleration x [G]", "acceleration y [G]", "acceleration z [G]",
    ]].to_numpy()
    W = max(2, int(cfg.encoders.imu_window_seconds * cfg.encoders.imu_window_hz))
    half = cfg.encoders.imu_window_seconds / 2
    imu = _window_resample(g_t, g_vals, grid, half, W)

    # ---- context labels + frame embeddings (nearest frame) ------------- #
    ctx = np.load(ctx_path)
    fi = _nearest_index(ctx["frame_t_rel"], grid)
    context = np.asarray(ctx["context"])[fi].astype("int64")
    emb = np.load(emb_path, mmap_mode="r")
    frame_emb = np.asarray(emb[fi], dtype="float32")

    # ---- gaze dwell (attention proxy) ---------------------------------- #
    try:
        from ..eval.agreement import fixation_dwell_signal
        gaze = fixation_dwell_signal(load_fixations(participant), grid).astype("float32")
    except Exception:
        gaze = np.zeros(T, dtype="float32")

    arrays = {
        "imu": imu,
        "frame_emb": frame_emb,
        "timespans": timespans,
        "context": context,
        "gaze_dwell": gaze,
    }

    # ---- optional watch physiology window (PPG+acc+temp, 7ch) ---------- #
    try:
        watch = load_watch(participant)
        w_t = watch["t_rel"].to_numpy() + alignment.offset_s   # -> glasses timeline
        w_vals = watch[["green", "red", "ir", "acc_x", "acc_y", "acc_z", "temp0"]].to_numpy()
        arrays["phys"] = _window_resample(w_t, w_vals, grid, half, W)
    except Exception:
        pass

    # ---- optional audio features --------------------------------------- #
    if include_audio:
        af_path = cache / "audio_feat.npz"
        if af_path.exists():
            af = np.load(af_path)
            ai = _nearest_index(af["audio_t_rel"], grid)
            arrays["audio_feat"] = np.asarray(af["feat"][ai], dtype="float32")

    return arrays
