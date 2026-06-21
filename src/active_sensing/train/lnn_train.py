"""Phase 2: train the LNN context model with modality dropout.

Objective (initial.md §5.3): predict context_cluster_t from whatever modalities are
available, with random modality dropout so the model learns to run on IMU-only and
across sensor gaps. Cross-entropy on context clusters; ignore noise label (-1).

This module defines the loop skeleton with the correct loss/optimizer/dropout wiring.
Data materialization (the Dataset.__getitem__) is the Phase-2 TODO in data/dataset.py.
"""
from __future__ import annotations

from ..config import Config


def apply_modality_dropout(batch, cfg: Config):
    """Randomly zero/None out optional modalities per cfg.train.dropout.

    Returns a shallow-copied batch with ``frame_emb`` / ``audio_feat`` masked. Keeps IMU
    always present (the always-on backbone).
    """
    import torch

    out = dict(batch)
    for mod, key in (("camera", "frame_emb"), ("audio", "audio_feat")):
        p = cfg.train.dropout.get(mod, 0.0)
        if key in out and out[key] is not None and p > 0:
            keep = (torch.rand(out[key].shape[:2], device=out[key].device) > p).float()
            out[key] = out[key] * keep[..., None]
    return out


def train_lnn(model, loader, cfg: Config):
    """Train the context model. Returns the trained model.

    Skeleton: real `loader` requires the Phase-2 Dataset. The loss/optim/dropout are
    wired so this runs end-to-end once batches are produced.
    """
    import torch
    import torch.nn.functional as F

    device = cfg.train.device
    model = model.to(device)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.train.lr)

    model.train()
    for epoch in range(cfg.train.epochs):
        running = 0.0
        for batch in loader:
            batch = apply_modality_dropout(batch, cfg)
            logits, _, _ = model.forward_full(
                batch["imu"].to(device),
                batch["timespans"].to(device),
                frame_emb=_to(batch.get("frame_emb"), device),
                audio_feat=_to(batch.get("audio_feat"), device),
            )
            loss = F.cross_entropy(
                logits.reshape(-1, logits.shape[-1]),
                batch["context"].reshape(-1).to(device),
                ignore_index=-1,
            )
            opt.zero_grad()
            loss.backward()
            opt.step()
            running += float(loss)
        print(f"[lnn] epoch {epoch+1}/{cfg.train.epochs} loss={running/max(1,len(loader)):.4f}")
    return model


def _to(x, device):
    return None if x is None else x.to(device)
