"""IMU encoder: window of inertial samples -> motion embedding e_imu(t).

A small 1D-CNN over a (channels x time) window. Channels are the 6 IMU axes
(accel xyz, gyro xyz); optionally extended with watch IMU when present. Lightweight by
design — this is the always-on path that must run on a phone (initial.md §5.2, §9).
"""
from __future__ import annotations

from ..config import EncoderConfig


def build_imu_encoder(cfg: EncoderConfig, in_channels: int = 6):
    """Return a torch.nn.Module: FloatTensor[B, C, T] -> FloatTensor[B, embed_dim]."""
    import torch.nn as nn

    c = cfg.imu_embed_dim

    class IMUEncoder(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv1d(in_channels, 32, kernel_size=5, padding=2),
                nn.BatchNorm1d(32), nn.ReLU(),
                nn.Conv1d(32, 64, kernel_size=5, padding=2),
                nn.BatchNorm1d(64), nn.ReLU(),
                nn.Conv1d(64, c, kernel_size=3, padding=1),
                nn.BatchNorm1d(c), nn.ReLU(),
                nn.AdaptiveAvgPool1d(1),  # global temporal pooling
            )

        def forward(self, x):  # x: [B, C, T]
            return self.net(x).squeeze(-1)  # [B, c]

    return IMUEncoder()
