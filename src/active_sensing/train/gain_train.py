"""Phase 3: train the contrastive information-gain heads.

Procedure (initial.md §5.4, IMPROVEMENTS.md §2):
  1. With the trained, FROZEN context core, compute per-timestep cross-entropy for:
        A) IMU-only prediction
        B) IMU + modality m prediction
     -> ground-truth gain_m(t) = CE_A(t) - CE_B(t).
  2. Train gain_head_m to regress gain_m(t) from the IMU-only state h(t) (MSE).

The context core is frozen here so gains reflect the model's true marginal benefit, not
co-adaptation between heads and backbone.
"""
from __future__ import annotations

from ..config import Config
from ..models.gain_head import true_gain


def compute_true_gains(model, batch, cfg: Config):
    """Return {modality: gain[B,T]} ground truth for one batch (model frozen)."""
    import torch
    import torch.nn.functional as F

    device = cfg.train.device
    y = batch["context"].to(device)

    def ce_per_step(frame_emb, audio_feat):
        logits, h_seq, _ = model.forward_full(
            batch["imu"].to(device), batch["timespans"].to(device),
            frame_emb=frame_emb, audio_feat=audio_feat,
        )
        ce = F.cross_entropy(
            logits.reshape(-1, logits.shape[-1]), y.reshape(-1),
            ignore_index=-1, reduction="none",
        ).reshape(y.shape)
        return ce, h_seq

    with torch.no_grad():
        ce_imu, h_imu = ce_per_step(None, None)
        gains = {}
        if "camera" in cfg.gain.modalities:
            ce_cam, _ = ce_per_step(_to(batch.get("frame_emb"), device), None)
            gains["camera"] = true_gain(ce_imu, ce_cam)
        if "audio" in cfg.gain.modalities:
            ce_aud, _ = ce_per_step(None, _to(batch.get("audio_feat"), device))
            gains["audio"] = true_gain(ce_imu, ce_aud)
    return gains, h_imu


def train_gain_heads(model, loader, cfg: Config):
    """Train all gain heads (MSE to the true gains). Core is frozen. Returns model."""
    import torch
    import torch.nn.functional as F

    device = cfg.train.device
    model = model.to(device)
    for p in model.core.parameters():
        p.requires_grad_(False)
    params = [p for h in model.gain_heads.values() for p in h.parameters()]
    opt = torch.optim.Adam(params, lr=cfg.train.lr)

    for epoch in range(cfg.train.epochs):
        running = 0.0
        for batch in loader:
            gains, h_imu = compute_true_gains(model, batch, cfg)
            pred = model.predicted_gains(h_imu)
            loss = sum(F.mse_loss(pred[m], gains[m]) for m in gains)
            opt.zero_grad()
            loss.backward()
            opt.step()
            running += float(loss)
        print(f"[gain] epoch {epoch+1}/{cfg.train.epochs} mse={running/max(1,len(loader)):.4f}")
    return model


def _to(x, device):
    return None if x is None else x.to(device)
