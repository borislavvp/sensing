"""Privacy exposure scoring (initial.md §7.2, operationalized via IMPROVEMENTS.md T_privacy).

There is no standard named "privacy exposure" scalar in the literature, so we define one
from the Hoyle et al. frame-sensitivity factors (lifelogger privacy study):

    sensitivity(frame) = weighted combination of:
        - presence / number of people
        - sensitive objects (screens, documents, cards)
        - sensitive location (bathroom, bedroom, ...)  [from context cluster]
        - time-of-day / activity priors

Primary reported metric: the fraction of CAMERA-ACTIVE time whose frames are "sensitive".
A good policy should keep this low (camera dormant in private contexts).

Detectors below are pluggable; the default uses context-cluster -> sensitivity mapping,
which needs no per-frame vision call (works directly on cached labels).
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PrivacyConfig:
    # Context clusters known to be privacy-sensitive (filled after cluster labeling).
    sensitive_clusters: set[int] = field(default_factory=set)
    # Optional per-factor weights for a richer per-frame scorer.
    weights: dict[str, float] = field(
        default_factory=lambda: {"people": 0.4, "objects": 0.3, "location": 0.3}
    )
    threshold: float = 0.5     # frame is "sensitive" if score >= threshold


def frame_sensitivity(people: int, has_sensitive_object: bool,
                      sensitive_location: bool, cfg: PrivacyConfig) -> float:
    """Hoyle-factor weighted sensitivity score in [0, 1] for a single frame."""
    w = cfg.weights
    score = 0.0
    score += w["people"] * (1.0 if people > 0 else 0.0)
    score += w["objects"] * (1.0 if has_sensitive_object else 0.0)
    score += w["location"] * (1.0 if sensitive_location else 0.0)
    total = sum(w.values()) or 1.0
    return score / total


def sensitive_context_exposure(context_labels, camera_active_mask,
                               cfg: PrivacyConfig) -> float:
    """Fraction of camera-active timesteps whose context is privacy-sensitive.

    This is the headline privacy metric. Uses the cluster->sensitivity mapping in
    ``cfg.sensitive_clusters`` (cheap; no vision call needed).
    """
    import numpy as np

    labels = np.asarray(context_labels)
    active = np.asarray(camera_active_mask, dtype=bool)
    if active.sum() == 0:
        return 0.0
    sensitive = np.isin(labels, list(cfg.sensitive_clusters))
    return float((sensitive & active).sum() / active.sum())
