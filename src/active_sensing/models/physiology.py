"""Physiology-aware gating (Pillar B, STRATEGY.md).

The watch/ring provides PPG (green/red/IR), accelerometer and temperature at ~25 Hz. Heart-rate
/ pulse-amplitude variation is a cheap, always-on, privacy-preserving proxy for *arousal* — a
signal that "something salient may be happening". We use it as a PRIOR that nudges the predicted
information gain upward when arousal is high, so the camera is more willing to activate around
salient moments and stays dormant during calm, predictable stretches.

Important caveat (from the stress/arousal literature): arousal is ambiguous — exercise raises HR
just like salience does. So arousal must be disambiguated by motion/context, which is exactly
what the multimodal LNN already does. Therefore physiology enters as a soft prior, never a hard
trigger.

  predicted_gain'_m = predicted_gain_m + beta * arousal(t)

Two ways arousal biases the predicted information gain (``GainConfig.physio_mode``):
  * "precision" (default) precision-weighting (active inference's view of attention):
        predicted_gain'_m = predicted_gain_m * (1 + beta * arousal)
    arousal amplifies the *expected* value of sensing in proportion to how informative it
    already looks, and does nothing when there is nothing to gain (gain ~ 0) the principled
    co-headline form alongside expected free energy (Pillar A).
  * "add" the simple additive bias, kept as an ablation/baseline.

``PPGArousalEncoder`` turns a window of ring physiology into a bounded arousal scalar in [0, 1].
It is deliberately tiny (phone/edge budget).
"""
from __future__ import annotations

import torch
import torch.nn as nn

from ..config import GainConfig


class PPGArousalEncoder(nn.Module):
    """Window of ring physiology -> arousal scalar in [0, 1].

    Input: (B, C_phys, W) where channels are e.g. [green, red, ir, acc_x, acc_y, acc_z, temp].
    A small 1D-CNN + global pool + sigmoid. Motion channels are included so the encoder can learn
    to discount motion-induced HR (the exercise-vs-salience confound).
    """

    def __init__(self, in_channels: int = 7, hidden: int = 16) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(in_channels, hidden, kernel_size=5, padding=2),
            nn.BatchNorm1d(hidden), nn.ReLU(),
            nn.Conv1d(hidden, hidden, kernel_size=3, padding=1),
            nn.BatchNorm1d(hidden), nn.ReLU(),
            nn.AdaptiveAvgPool1d(1),
        )
        self.head = nn.Linear(hidden, 1)

    def forward(self, phys_window: torch.Tensor) -> torch.Tensor:
        z = self.net(phys_window).squeeze(-1)       # (B, hidden)
        return torch.sigmoid(self.head(z)).squeeze(-1)  # (B,) in [0,1]


def apply_physiology_prior(predicted_gain: torch.Tensor, arousal: torch.Tensor,
                          cfg: GainConfig) -> torch.Tensor:
    """Bias predicted gain by arousal per ``cfg.physio_mode``. No-op when beta == 0."""
    if getattr(cfg, "physio_mode", "precision") == "add":
        return predicted_gain + cfg.physio_beta * arousal
    # precision-weighting: scale the expected value of sensing by an arousal-driven precision.
    return predicted_gain * (1.0 + cfg.physio_beta * arousal)
