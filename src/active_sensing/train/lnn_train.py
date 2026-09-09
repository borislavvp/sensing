"""Phase 2: train the context LNN with modality dropout.

Objective (initial.md §5.3): predict context_cluster_t from whatever modalities are
available, with random modality dropout so the model learns to run IMU-only and across
sensor gaps. Cross-entropy on context clusters; ignore noise label (-1). If the core has a
predictive head, an auxiliary next-context loss trains the world model (enables the surprise
sensing variant, Pillar A).
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

from ..config import Config
from ..models.lnn_core import ContextLNN


def apply_modality_dropout(batch: dict, cfg: Config) -> dict:
    """Randomly drop optional modalities per cfg.train.dropout. IMU is always kept.

    Emits explicit per-timestep presence masks (``frame_mask`` / ``audio_mask``, shape ``(B, T)``)
    rather than only zeroing the embedding: the LNN adapters have a bias + ReLU, so a zeroed
    embedding still injects a constant vector. The mask gates the adapter *output* downstream so a
    dropped modality contributes exactly zero — preserving a faithful IMU-only training signal.
    """
    out = dict(batch)
    for mod, key, mask_key in (
        ("camera", "frame_emb", "frame_mask"),
        ("audio", "audio_feat", "audio_mask"),
    ):
        x = out.get(key)
        if x is None:
            continue
        p = cfg.train.dropout.get(mod, 0.0)
        keep = (torch.rand(x.shape[:2], device=x.device) > p).to(x.dtype)  # (B, T)
        out[mask_key] = keep
    return out


def _to(x, device):
    return None if x is None else x.to(device)


def train_lnn(model, loader, cfg: Config, *, aux_predictive: bool = True):
    """Train the context model. Returns the trained model."""
    device = cfg.train.device
    model = model.to(device)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.train.lr)

    model.train()
    for epoch in range(cfg.train.epochs):
        running = 0.0
        for batch in loader:
            batch = apply_modality_dropout(batch, cfg)
            out = model(
                batch["imu"].to(device), batch["timespans"].to(device),
                frame_emb=_to(batch.get("frame_emb"), device),
                audio_feat=_to(batch.get("audio_feat"), device),
                frame_mask=_to(batch.get("frame_mask"), device),
                audio_mask=_to(batch.get("audio_mask"), device),
            )
            y = batch["context"].to(device)
            logits = out["logits"]
            loss = F.cross_entropy(
                logits.reshape(-1, logits.shape[-1]), y.reshape(-1), ignore_index=-1)

            # Auxiliary world-model loss: predict the NEXT context (self-supervised-ish).
            if aux_predictive and out.get("next_logits") is not None:
                nl = out["next_logits"][:, :-1]
                ny = y[:, 1:]
                loss = loss + F.cross_entropy(
                    nl.reshape(-1, nl.shape[-1]), ny.reshape(-1), ignore_index=-1)

            # Latent-dynamics loss: predict the next hidden state (JEPA/CPC-style, label-free).
            # Trains the precision-aware world model whose prediction error is the intrinsic
            # surprise (Pillar A); target is stop-gradient so it cannot collapse the latent.
            w = getattr(cfg.train, "latent_dynamics_weight", 0.0)
            if w > 0 and out.get("next_state_mu") is not None:
                surprise = ContextLNN.latent_surprise(
                    out["states"], out["next_state_mu"], out["next_state_logprec"])
                loss = loss + w * surprise.mean()

            opt.zero_grad()
            loss.backward()
            opt.step()
            running += float(loss.detach())
        print(f"[lnn] epoch {epoch+1}/{cfg.train.epochs} loss={running/max(1,len(loader)):.4f}")
    return model
