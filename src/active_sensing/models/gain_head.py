"""Contrastive information-gain heads + cost-aware activation criterion.

The core contribution (initial.md §5.4), refined per IMPROVEMENTS.md §2.

Ground-truth gain for modality m at time t is the drop in context cross-entropy from
adding modality m to the IMU-only prediction::

    gain_m(t) = CE(pred_imu_only(t), y_t) - CE(pred_imu_plus_m(t), y_t)

This is an estimator of the conditional mutual information I(context ; obs_m | history).
A gain head learns to PREDICT this quantity from the IMU-only state h(t), so at inference
(phone, IMU only) we can decide whether to activate sensor m before paying its cost.

Cost-aware criterion (the key change from a bare threshold): activate when

    predicted_gain_m(t) - lambda_m * cost_m  >  theta

so sensing is justified against energy/privacy cost, not maximized blindly (C-DAC; see
IMPROVEMENTS.md §2).
"""
from __future__ import annotations

from ..config import GainConfig


def build_gain_head(cfg: GainConfig, state_dim: int):
    """Return a torch.nn.Module mapping IMU-only state h(t) -> scalar predicted gain.

    forward(h) : FloatTensor[..., state_dim] -> FloatTensor[...]  (predicted gain)
    """
    import torch.nn as nn

    class GainHead(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.Linear(state_dim, cfg.hidden_size), nn.ReLU(),
                nn.Linear(cfg.hidden_size, 1),
            )

        def forward(self, h):
            return self.net(h).squeeze(-1)

    return GainHead()


def true_gain(ce_imu_only, ce_imu_plus_m):
    """Ground-truth gain = CE(A) - CE(B), elementwise. Tensors or arrays."""
    return ce_imu_only - ce_imu_plus_m


def cost_adjusted_gain(predicted_gain, modality: str, cfg: GainConfig):
    """predicted_gain - lambda_m * cost_m (the quantity compared against theta)."""
    lam = cfg.lambda_cost.get(modality, 0.0)
    cost = cfg.cost.get(modality, 0.0)
    return predicted_gain - lam * cost
