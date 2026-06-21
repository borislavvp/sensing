"""Full Active Sensing model: encoders -> adapters -> CfC core -> context + gain heads.

Assembles the pieces into one module and defines the two forward paths:

  * ``forward_full``  — all available modalities fused (training the context model with
    modality dropout; computing ground-truth gains).
  * ``forward_imu_only`` — IMU-only path used at inference to predict gains and decide
    activation before paying any sensor cost.

The closed perception-sensing loop (initial.md §4) is driven at *simulation/inference*
time by active_sensing.policy + active_sensing.eval.simulate, which call these paths.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import Config
from ..encoders import build_imu_encoder, build_audio_encoder, build_vision_encoder
from .adapters import build_adapter
from .gain_head import build_gain_head
from .lnn_core import build_lnn_core


@dataclass
class ModelDims:
    imu_in_channels: int = 6
    vision_in_dim: int = 384
    audio_in_dim: int = 64
    n_contexts: int = 20


def build_model(cfg: Config, dims: ModelDims):
    """Construct the full torch.nn.Module. Vision backbone is frozen & external.

    Returns an ``ActiveSensingModel``. The frozen DINOv2/CLIP encoder is NOT inside the
    module (it runs in Phase 0 to cache frame embeddings); ``dims.vision_in_dim`` is its
    output width. The audio/IMU encoders ARE trained jointly with the core.
    """
    import torch
    import torch.nn as nn

    lnn_input = cfg.encoders.imu_embed_dim  # adapters project everything to this width

    class ActiveSensingModel(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.imu_encoder = build_imu_encoder(cfg.encoders, dims.imu_in_channels)
            self.audio_encoder = build_audio_encoder(cfg.encoders)
            # Adapters map each modality embedding into the shared LNN input space,
            # FiLM-conditioned on the previous state (state_dim = lnn hidden).
            sd = cfg.lnn.hidden_size
            self.adapt_imu = build_adapter(cfg.encoders.imu_embed_dim, lnn_input, sd)
            self.adapt_vision = build_adapter(dims.vision_in_dim, lnn_input, sd)
            self.adapt_audio = build_adapter(cfg.encoders.audio_embed_dim, lnn_input, sd)
            self.core = build_lnn_core(cfg.lnn, lnn_input, dims.n_contexts)
            self.gain_heads = nn.ModuleDict(
                {m: build_gain_head(cfg.gain, sd) for m in cfg.gain.modalities}
            )

        def fuse(self, imu_emb, vision_emb=None, audio_emb=None, state=None):
            """Combine available modality embeddings into one LNN input vector."""
            x = self.adapt_imu(imu_emb, state)
            if vision_emb is not None:
                x = x + self.adapt_vision(vision_emb, state)
            if audio_emb is not None:
                x = x + self.adapt_audio(audio_emb, state)
            return x

        def forward_full(self, imu_win, timespans, frame_emb=None, audio_feat=None):
            """Sequence forward with whatever modalities are present (per step)."""
            # imu_win: [B, T, C, W]; encode each timestep's window.
            B, T = imu_win.shape[:2]
            imu_flat = imu_win.reshape(B * T, *imu_win.shape[2:])
            imu_emb = self.imu_encoder(imu_flat).reshape(B, T, -1)
            aud_emb = None
            if audio_feat is not None:
                af = audio_feat.reshape(B * T, *audio_feat.shape[2:])
                aud_emb = self.audio_encoder(af).reshape(B, T, -1)
            x = self.fuse(imu_emb, frame_emb, aud_emb, state=None)
            return self.core(x, timespans=timespans)

        def predicted_gains(self, h_seq):
            """Map IMU-only states -> {modality: predicted gain} (inference path)."""
            return {m: head(h_seq) for m, head in self.gain_heads.items()}

    return ActiveSensingModel()
