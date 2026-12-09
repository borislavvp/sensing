"""Small, dependency-light primitives for IMU/visual transition analysis."""
from __future__ import annotations

import numpy as np


def imu_change_score(window_features: np.ndarray) -> np.ndarray:
    """Robustly score adjacent-window changes in channel means and standard deviations.

    ``window_features`` has shape (windows, channels * 2), with channel means followed
    by channel standard deviations. The returned score at i describes the transition
    from window i to window i+1.
    """
    x = np.asarray(window_features, dtype=np.float64)
    if x.ndim != 2 or x.shape[1] == 0:
        raise ValueError("window_features must be a non-empty 2D array")
    if len(x) < 2:
        return np.empty(0, dtype=np.float64)
    delta = np.diff(x, axis=0)
    center = np.median(delta, axis=0)
    scale = 1.4826 * np.median(np.abs(delta - center), axis=0)
    fallback = np.std(delta, axis=0)
    scale = np.where(scale > 1e-12, scale, np.where(fallback > 1e-12, fallback, 1.0))
    z = (delta - center) / scale
    return np.sqrt(np.mean(z * z, axis=1))


def visual_change_score(embeddings: np.ndarray) -> np.ndarray:
    """Cosine distance between each adjacent pair of visual embeddings."""
    x = np.asarray(embeddings, dtype=np.float64)
    if x.ndim != 2 or x.shape[1] == 0:
        raise ValueError("embeddings must be a non-empty 2D array")
    if len(x) < 2:
        return np.empty(0, dtype=np.float64)
    norms = np.linalg.norm(x, axis=1)
    denom = norms[:-1] * norms[1:]
    cosine = np.divide(np.sum(x[:-1] * x[1:], axis=1), denom,
                       out=np.zeros(len(x) - 1), where=denom > 1e-12)
    return np.clip(1.0 - cosine, 0.0, 2.0)


def select_peak_indices(scores: np.ndarray, percentile: float = 99.5,
                        min_separation_bins: int = 15) -> np.ndarray:
    """Select sparse, prominent local peaks for an event-only timeline.

    Peaks must reach the requested whole-recording percentile. When peaks cluster,
    retain the higher peak and suppress others inside the minimum separation.
    """
    x = np.asarray(scores, dtype=np.float64)
    if x.ndim != 1:
        raise ValueError("scores must be one-dimensional")
    if not 0 < percentile <= 100:
        raise ValueError("percentile must be in (0, 100]")
    if min_separation_bins < 0:
        raise ValueError("min_separation_bins must be non-negative")
    finite = np.isfinite(x)
    if not finite.any():
        return np.empty(0, dtype=np.int64)
    threshold = float(np.percentile(x[finite], percentile))
    left = np.r_[-np.inf, x[:-1]]
    right = np.r_[x[1:], -np.inf]
    candidates = np.flatnonzero(finite & (x >= threshold) & (x >= left) & (x >= right)
                                & ((x > left) | (x > right)))
    selected: list[int] = []
    for ix in candidates[np.argsort(x[candidates], kind="stable")[::-1]]:
        if all(abs(int(ix) - kept) >= min_separation_bins for kept in selected):
            selected.append(int(ix))
    return np.asarray(sorted(selected), dtype=np.int64)


def context_shift_score(embeddings: np.ndarray, window_frames: int = 12) -> np.ndarray:
    """Score sustained scene changes by contrasting equal windows before and after each time.

    A one-frame glance or hand movement is diluted by the surrounding window. ``window_frames``
    is the number of sampled frames on each side, not the full comparison width.
    """
    x = np.asarray(embeddings, dtype=np.float64)
    if x.ndim != 2 or x.shape[1] == 0:
        raise ValueError("embeddings must be a non-empty 2D array")
    if window_frames < 1:
        raise ValueError("window_frames must be positive")
    if len(x) < 2 * window_frames:
        raise ValueError("not enough embeddings for the requested comparison windows")
    x_norm = np.linalg.norm(x, axis=1, keepdims=True)
    x = np.divide(x, x_norm, out=np.zeros_like(x), where=x_norm > 1e-12)
    prefix = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, axis=0)])
    scores = np.full(len(x), np.nan, dtype=np.float64)
    w = window_frames
    for i in range(w, len(x) - w + 1):
        left = (prefix[i] - prefix[i-w]) / w
        right = (prefix[i+w] - prefix[i]) / w
        denom = np.linalg.norm(left) * np.linalg.norm(right)
        cosine = float(np.dot(left, right) / denom) if denom > 1e-12 else 0.0
        scores[i] = np.clip(1.0 - cosine, 0.0, 2.0)
    return scores


def top_fraction_mask(scores: np.ndarray, fraction: float) -> np.ndarray:
    """Select exactly ceil(fraction * N) highest finite scores, stable on ties."""
    x = np.asarray(scores, dtype=np.float64)
    if not 0 < fraction <= 1:
        raise ValueError("fraction must be in (0, 1]")
    finite = np.isfinite(x)
    indices = np.flatnonzero(finite)
    n = int(np.ceil(len(indices) * fraction))
    chosen = indices[np.argsort(x[indices], kind="stable")[-n:]] if n else indices[:0]
    mask = np.zeros(len(x), dtype=bool)
    mask[chosen] = True
    return mask


def event_capture(events: np.ndarray, triggers: np.ndarray, tolerance_bins: int = 1) -> dict:
    """One-to-one event matching within +/- tolerance_bins; return precision/recall/F1."""
    if tolerance_bins < 0:
        raise ValueError("tolerance_bins must be non-negative")
    event_ix = np.flatnonzero(np.asarray(events, dtype=bool))
    trigger_ix = np.flatnonzero(np.asarray(triggers, dtype=bool))
    # Match each trigger to the nearest still-unmatched event within tolerance.
    unmatched = set(event_ix.tolist())
    hits = 0
    for trigger in trigger_ix:
        candidates = [e for e in unmatched if abs(e - trigger) <= tolerance_bins]
        if candidates:
            best = min(candidates, key=lambda e: (abs(e - trigger), e))
            unmatched.remove(best)
            hits += 1
    precision = hits / len(trigger_ix) if len(trigger_ix) else 0.0
    recall = hits / len(event_ix) if len(event_ix) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"events": len(event_ix), "triggers": len(trigger_ix), "hits": hits,
            "precision": precision, "recall": recall, "f1": f1}


def make_trigger_baselines(n_bins: int, budget: float, seed: int, random_repeats: int = 100):
    """Return fixed-budget top-score, periodic, and repeated random trigger masks."""
    if n_bins < 1:
        raise ValueError("n_bins must be positive")
    if not 0 < budget <= 1:
        raise ValueError("budget must be in (0, 1]")
    if random_repeats < 1:
        raise ValueError("random_repeats must be positive")
    k = max(1, int(np.ceil(n_bins * budget)))
    periodic = np.zeros(n_bins, dtype=bool)
    periodic[np.linspace(0, n_bins - 1, k, dtype=int)] = True
    rng = np.random.default_rng(seed)
    random_masks = []
    for _ in range(random_repeats):
        mask = np.zeros(n_bins, dtype=bool)
        mask[rng.choice(n_bins, size=k, replace=False)] = True
        random_masks.append(mask)
    return periodic, random_masks
