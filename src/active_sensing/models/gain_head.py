"""Gain heads + sensing criteria — the two discussed variations.

A *gain head* predicts, from the IMU-only latent state h(t), how much activating modality m
would improve context understanding — so the phone can decide BEFORE paying the sensor cost.

Two training targets (the variations; selected by ``GainConfig.variant``):

  * "supervised"  gain_m(t) = CE(p_imu, y) - CE(p_imu+m, y)        [needs context labels]
                  = an estimator of conditional mutual information I(context; obs_m | history).

  * "surprise"    gain_m(t) = H(p_imu) - H(p_imu+m)                [LABEL-FREE, Pillar A]
                  = predictive-entropy reduction from adding m, i.e. an expected-free-energy
                    style criterion. This is the innovation lever from STRATEGY.md: it removes
                    the need to train two labeled models and ties sensing to the world model's
                    own uncertainty.

Both targets are produced by the trainer (train/gain_train.py) by running the frozen core with
and without modality m; the head architecture is shared. At inference the head maps h(t) -> a
scalar predicted gain per modality, optionally biased by a physiology (PPG-arousal) prior.

The activation criterion is cost-aware (IMPROVEMENTS.md §2):
    activate m  iff  predicted_gain_m - lambda_m * cost_m > theta.
"""
from __future__ import annotations

import torch
import torch.nn as nn

from ..config import GainConfig
from .lnn_core import ContextLNN


class GainHead(nn.Module):
    """h(t) -> scalar predicted gain for one modality."""

    def __init__(self, state_dim: int, hidden: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(state_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    def forward(self, h: torch.Tensor) -> torch.Tensor:
        return self.net(h).squeeze(-1)


def build_gain_head(cfg: GainConfig, state_dim: int) -> GainHead:
    return GainHead(state_dim, cfg.hidden_size)


# --------------------------------------------------------------------------- #
# Ground-truth gain targets (computed by the trainer; pure functions, testable).
# --------------------------------------------------------------------------- #
def cross_entropy_per_step(logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
    """Per-timestep CE without reduction. logits (B,T,K), targets (B,T) with -1 ignored."""
    import torch.nn.functional as F

    ce = F.cross_entropy(
        logits.reshape(-1, logits.shape[-1]), targets.reshape(-1),
        ignore_index=-1, reduction="none",
    )
    return ce.reshape(targets.shape)


def supervised_gain(ce_imu_only: torch.Tensor, ce_imu_plus_m: torch.Tensor) -> torch.Tensor:
    """CE_A - CE_B (needs labels)."""
    return ce_imu_only - ce_imu_plus_m


def surprise_gain(logits_imu_only: torch.Tensor, logits_imu_plus_m: torch.Tensor) -> torch.Tensor:
    """H(p_imu) - H(p_imu+m): predictive-entropy reduction (label-free, Pillar A)."""
    return ContextLNN.entropy(logits_imu_only) - ContextLNN.entropy(logits_imu_plus_m)


def gain_target(variant: str, *, logits_imu, logits_plus, ce_imu=None, ce_plus=None):
    """Dispatch to the configured target. Raises if a required input is missing."""
    if variant == "supervised":
        if ce_imu is None or ce_plus is None:
            raise ValueError("supervised gain target requires ce_imu and ce_plus (labels).")
        return supervised_gain(ce_imu, ce_plus)
    if variant == "surprise":
        return surprise_gain(logits_imu, logits_plus)
    raise ValueError(f"Unknown gain variant: {variant!r}")


# --------------------------------------------------------------------------- #
# Cost-aware activation criterion (pure; re-exported from active_sensing.criteria).
# --------------------------------------------------------------------------- #
from ..criteria import cost_adjusted_gain  # noqa: E402,F401


# Backwards-compatible alias used elsewhere.
def true_gain(ce_imu_only, ce_imu_plus_m):
    return supervised_gain(ce_imu_only, ce_imu_plus_m)
