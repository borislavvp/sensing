"""Full Active Sensing model: encoders -> gated fusion -> liquid core -> sensing criterion.

Assembles the variations (STRATEGY.md) under one configurable module:
  * liquid backbone: CfC or LTC, native or ncps (cfg.lnn), with a latent-dynamics world model.
  * sensing criterion (cfg.gain.variant): "efe" expected free energy (headline, Pillar A) |
    "surprise" realized entropy drop | "supervised" labeled CE-gap.
  * optional physiology-aware gating prior (cfg.gain.use_physiology, Pillar B), additive or
    precision-weighting.
  * learned, mask-gated multimodal fusion so absent modalities contribute exactly zero.

Forward paths:
  * ``forward`` — fuse whatever modalities are present (training w/ modality dropout;
    computing gain targets). Returns the ContextLNN output dict.
  * ``predicted_gains`` — map IMU-only states -> {modality: predicted gain}, optionally
    biased by a PPG-arousal prior. Used at inference to gate sensing before paying cost.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
import torch.nn as nn

from ...config import Config
from ...encoders import build_imu_encoder, build_audio_encoder
from ..adapters import build_adapter
from ..gain_head import build_gain_head, cost_adjusted_gain
from ..lnn_core import ContextLNN
from ..physiology import PPGArousalEncoder, apply_physiology_prior
from ..world_model import ObservationModel, PosteriorSurrogate, expected_information_gain


@dataclass
class ModelDims:
    imu_in_channels: int = 6
    vision_in_dim: int = 384
    audio_in_dim: int = 64
    phys_in_channels: int = 7
    n_contexts: int = 20


class ActiveSensingModel(nn.Module):
    """Configurable assembly of the full pipeline (see module docstring)."""

    def __init__(self, cfg: Config, dims: ModelDims) -> None:
        super().__init__()
        self.cfg = cfg
        self.dims = dims
        lnn_in = cfg.encoders.imu_embed_dim          # shared LNN input width
        sd = cfg.lnn.hidden_size

        self.imu_encoder = build_imu_encoder(cfg.encoders, dims.imu_in_channels)
        self.audio_encoder = build_audio_encoder(cfg.encoders)
        self.adapt_imu = build_adapter(cfg.encoders.imu_embed_dim, lnn_in, sd)
        self.adapt_vision = build_adapter(dims.vision_in_dim, lnn_in, sd)
        self.adapt_audio = build_adapter(cfg.encoders.audio_embed_dim, lnn_in, sd)
        # Learned per-modality fusion gates: a plain sum lets a strong modality wash out the
        # others and gives the model no way to learn relative importance. Each optional modality
        # gets a content-dependent gate in [0,1]; the bias is initialized positive so gates start
        # near 1 (no early-training handicap) and the model learns to down-weight uninformative
        # observations. IMU (always-on) stays the ungated anchor.
        self.gate_vision = self._build_gate(dims.vision_in_dim, lnn_in)
        self.gate_audio = self._build_gate(cfg.encoders.audio_embed_dim, lnn_in)

        self.core = ContextLNN(cfg.lnn, lnn_in, dims.n_contexts)
        self.gain_heads = nn.ModuleDict(
            {m: build_gain_head(cfg.gain, sd) for m in cfg.gain.modalities}
        )
        # Embedding width per modality (the space the observation model generates in).
        self._emb_dim = {"camera": dims.vision_in_dim, "audio": cfg.encoders.audio_embed_dim}
        # Expected-free-energy machinery (Pillar A): a generative observation model + a cheap
        # posterior surrogate per modality, used to estimate expected uncertainty reduction from
        # the IMU-only state. Only built for the "efe" variant.
        self.obs_models = nn.ModuleDict()
        self.posteriors = nn.ModuleDict()
        if cfg.gain.variant == "efe":
            for m in cfg.gain.modalities:
                e = self._emb_dim.get(m)
                if e is None:
                    raise ValueError(f"No embedding dim known for EFE modality {m!r}")
                self.obs_models[m] = ObservationModel(sd, e)
                self.posteriors[m] = PosteriorSurrogate(sd, e, dims.n_contexts)
        self.physio = (
            PPGArousalEncoder(dims.phys_in_channels) if cfg.gain.use_physiology else None
        )

    # ---- fusion --------------------------------------------------------- #
    @staticmethod
    def _build_gate(in_dim: int, out_dim: int) -> nn.Module:
        gate = nn.Linear(in_dim, out_dim)
        nn.init.constant_(gate.bias, 2.0)        # sigmoid(2) ~ 0.88: gates open at init
        return gate

    def _encode_imu(self, imu_win):
        """imu_win (B,T,C,W) -> imu embedding (B,T,emb)."""
        B, T = imu_win.shape[:2]
        flat = imu_win.reshape(B * T, *imu_win.shape[2:])
        return self.imu_encoder(flat).reshape(B, T, -1)

    def _encode_audio(self, audio_feat):
        B, T = audio_feat.shape[:2]
        flat = audio_feat.reshape(B * T, *audio_feat.shape[2:])
        return self.audio_encoder(flat).reshape(B, T, -1)

    def fuse(self, imu_emb, vision_emb=None, audio_emb=None, state=None,
             vision_mask=None, audio_mask=None):
        """Sum per-modality adapter contributions, each gated by a presence mask.

        A modality that is absent/dropped/dormant must contribute *exactly zero*. Zeroing only
        the embedding is insufficient — the adapter's Linear bias + ReLU make ``adapter(0) != 0``,
        so a "dropped" sensor would still inject a constant vector and the IMU-only path would
        never see true absence. We therefore mask the adapter *output* by a per-timestep
        ``(B, T)`` presence mask (1 = present, 0 = absent). ``None`` mask = fully present.
        """
        x = self.adapt_imu(imu_emb, state)
        if vision_emb is not None:
            c = self.adapt_vision(vision_emb, state) * torch.sigmoid(self.gate_vision(vision_emb))
            if vision_mask is not None:
                c = c * vision_mask.unsqueeze(-1).to(c.dtype)
            x = x + c
        if audio_emb is not None:
            c = self.adapt_audio(audio_emb, state) * torch.sigmoid(self.gate_audio(audio_emb))
            if audio_mask is not None:
                c = c * audio_mask.unsqueeze(-1).to(c.dtype)
            x = x + c
        return x

    # ---- forward paths -------------------------------------------------- #
    def forward(self, imu_win, timespans, frame_emb=None, audio_feat=None, h0=None,
                frame_mask=None, audio_mask=None, return_state=False):
        """Sequence forward with whatever modalities are present. Returns ContextLNN dict.

        ``frame_mask`` / ``audio_mask`` are optional ``(B, T)`` presence masks (see ``fuse``).
        ``return_state`` carries the full recurrent state in ``h_last`` for the closed loop.
        """
        imu_emb = self._encode_imu(imu_win)
        aud_emb = self._encode_audio(audio_feat) if audio_feat is not None else None
        x = self.fuse(imu_emb, frame_emb, aud_emb, state=None,
                      vision_mask=frame_mask, audio_mask=audio_mask)
        return self.core(x, timespans=timespans, h0=h0, return_state=return_state)

    # Back-compat name used by older callers/tests.
    forward_full = forward

    def arousal(self, phys):
        """PPG-arousal scalar from a physiology window. Returns None if disabled.

        Accepts (B, C, W) -> (B,) or per-timestep (B, T, C, W) -> (B, T).
        """
        if self.physio is None:
            return None
        if phys.dim() == 4:
            B, T = phys.shape[:2]
            a = self.physio(phys.reshape(B * T, *phys.shape[2:]))
            return a.reshape(B, T)
        return self.physio(phys)

    def predicted_gains(self, states, arousal=None):
        """IMU-only states -> {modality: predicted gain}, optional physiology prior.

        For the "efe" variant the gain is the expected information gain computed on the fly from
        the learned observation model + posterior surrogate (no per-modality regression head);
        otherwise it is read from the amortized gain heads.
        """
        out = {}
        efe = self.cfg.gain.variant == "efe"
        for m in self.cfg.gain.modalities:
            if efe:
                g = expected_information_gain(
                    states, self.core.classifier, self.obs_models[m], self.posteriors[m],
                    n_samples=self.cfg.gain.efe_samples,
                )
            else:
                g = self.gain_heads[m](states)
            if self.physio is not None and arousal is not None:
                a = arousal
                if a.dim() == 1 and g.dim() == 2:        # per-sample arousal, per-step gain
                    a = a[:, None]
                g = apply_physiology_prior(g, a, self.cfg.gain)
            out[m] = g
        return out

    def modality_embedding(self, m: str, frame_emb=None, audio_feat=None):
        """Return modality m's encoder embedding (B,T,E) — the space the obs model generates in."""
        if m == "camera":
            return frame_emb
        if m == "audio":
            return self._encode_audio(audio_feat) if audio_feat is not None else None
        raise ValueError(f"Unknown modality {m!r}")

    def gate(self, predicted_gains):
        """Apply the cost-aware criterion: {modality: cost_adjusted_gain}."""
        return {m: cost_adjusted_gain(g, m, self.cfg.gain) for m, g in predicted_gains.items()}


def build_model(cfg: Config, dims: ModelDims) -> ActiveSensingModel:
    """Construct the full model. Frozen vision backbone stays external (Phase-0 cached)."""
    return ActiveSensingModel(cfg, dims)
