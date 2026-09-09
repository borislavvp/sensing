"""Pure (torch-free) sensing criteria — safe to import on a bare environment.

Kept separate from ``models.gain_head`` (which needs torch) so the deployment-path policy
and the lightweight tests can import the activation rule without pulling in torch.
"""
from __future__ import annotations

from .config import GainConfig


def cost_adjusted_gain(predicted_gain, modality: str, cfg: GainConfig):
    """predicted_gain - lambda_m * cost_m  (the quantity compared against theta).

    Works on Python floats or array/tensor inputs (plain arithmetic), so it is usable both
    in the on-device policy loop and in vectorized evaluation.
    """
    lam = cfg.lambda_cost.get(modality, 0.0)
    cost = cfg.cost.get(modality, 0.0)
    return predicted_gain - lam * cost
