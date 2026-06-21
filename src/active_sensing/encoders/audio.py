"""Audio encoder: short spectrogram window -> audio embedding e_audio(t).

A small CNN over a log-mel spectrogram (initial.md §5.2). Swap in a pretrained backbone
(e.g. VGGish/PANNs) later if IMU+audio proves worthwhile in the ablations (A2).
"""
from __future__ import annotations

from ..config import EncoderConfig


def build_audio_encoder(cfg: EncoderConfig, n_mels: int = 64):
    """Return a torch.nn.Module: log-mel [B, 1, n_mels, T] -> [B, embed_dim]."""
    import torch.nn as nn

    c = cfg.audio_embed_dim

    class AudioEncoder(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv2d(1, 16, 3, padding=1), nn.BatchNorm2d(16), nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(16, 32, 3, padding=1), nn.BatchNorm2d(32), nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(32, c, 3, padding=1), nn.BatchNorm2d(c), nn.ReLU(),
                nn.AdaptiveAvgPool2d(1),
            )

        def forward(self, x):  # x: [B, 1, n_mels, T]
            return self.net(x).flatten(1)  # [B, c]

    return AudioEncoder()


def waveform_to_logmel(wav, sample_rate: int, n_mels: int = 64):
    """Convert a 1-D waveform to a log-mel spectrogram tensor [1, n_mels, T]."""
    import librosa
    import numpy as np
    import torch

    mel = librosa.feature.melspectrogram(y=np.asarray(wav), sr=sample_rate, n_mels=n_mels)
    logmel = librosa.power_to_db(mel)
    return torch.from_numpy(logmel).float().unsqueeze(0)
