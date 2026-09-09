"""Phase 3: train the gain heads (supervised CE-gap or surprise/free-energy).

With the trained, FROZEN context core, for each modality m and each timestep we run the core
twice — IMU-only and IMU+m — and form the gain TARGET per the configured variant:

    variant="supervised":  CE(p_imu, y) - CE(p_imu+m, y)     [needs labels]
    variant="surprise":    H(p_imu)     - H(p_imu+m)         [LABEL-FREE, Pillar A]

The gain head regresses h_imu(t) -> predicted gain (MSE). Freezing the core makes the gains
reflect the model's true marginal benefit, not head/backbone co-adaptation.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

from ..config import Config
from ..models.gain_head import cross_entropy_per_step, gain_target


def _to(x, device):
    return None if x is None else x.to(device)


def compute_gain_targets(model, batch, cfg: Config):
    """Return ({modality: target_gain[B,T]}, imu_only_states[B,T,H]) for one batch."""
    device = cfg.train.device
    variant = cfg.gain.variant
    imu = batch["imu"].to(device)
    ts = batch["timespans"].to(device)
    y = batch["context"].to(device)
    frame = _to(batch.get("frame_emb"), device)
    audio = _to(batch.get("audio_feat"), device)

    with torch.no_grad():
        base = model(imu, ts)                          # IMU-only
        logits_imu, states = base["logits"], base["states"]
        ce_imu = cross_entropy_per_step(logits_imu, y) if variant == "supervised" else None

        targets = {}
        for m in cfg.gain.modalities:
            fe = frame if m == "camera" else None
            af = audio if m == "audio" else None
            plus = model(imu, ts, frame_emb=fe, audio_feat=af)
            ce_plus = cross_entropy_per_step(plus["logits"], y) if variant == "supervised" else None
            targets[m] = gain_target(
                variant, logits_imu=logits_imu, logits_plus=plus["logits"],
                ce_imu=ce_imu, ce_plus=ce_plus,
            )
    return targets, states


def train_gain_heads(model, loader, cfg: Config):
    """Train the sensing criterion. Core frozen. Returns model.

    Dispatches on the variant: "efe" fits the world model (observation model + posterior
    surrogate, label-free); "supervised"/"surprise" regress amortized gain heads to the
    realized gain target.
    """
    if cfg.gain.variant == "efe":
        return train_world_model(model, loader, cfg)
    return _train_gain_regression(model, loader, cfg)


def train_world_model(model, loader, cfg: Config):
    """Fit q(e_m|h) and p(context|h,e_m) against the FROZEN core (Pillar A, label-free).

    For each modality m we (i) maximize the likelihood of the real observed embedding under the
    observation model and (ii) distill the full IMU+m context belief into the cheap posterior
    surrogate. Both targets come from the model's own forward passes — no context labels.
    """
    device = cfg.train.device
    model = model.to(device)
    for p in model.core.parameters():
        p.requires_grad_(False)
    for enc in (model.imu_encoder, model.audio_encoder):
        for p in enc.parameters():
            p.requires_grad_(False)

    params = [p for mod in (model.obs_models, model.posteriors) for p in mod.parameters()]
    if model.physio is not None:
        params += list(model.physio.parameters())
    opt = torch.optim.Adam(params, lr=cfg.train.lr)

    for epoch in range(cfg.train.epochs):
        running = 0.0
        for batch in loader:
            imu = batch["imu"].to(device)
            ts = batch["timespans"].to(device)
            frame = _to(batch.get("frame_emb"), device)
            audio = _to(batch.get("audio_feat"), device)

            with torch.no_grad():
                states = model(imu, ts)["states"]            # IMU-only latent (frozen)
                embeds, plus_logp = {}, {}
                for m in cfg.gain.modalities:
                    fe = frame if m == "camera" else None
                    af = audio if m == "audio" else None
                    e_m = model.modality_embedding(m, frame_emb=fe, audio_feat=af)
                    if e_m is None:
                        continue
                    embeds[m] = e_m
                    plus = model(imu, ts, frame_emb=fe, audio_feat=af)
                    plus_logp[m] = F.log_softmax(plus["logits"], dim=-1)

            loss = states.new_zeros(())
            for m, e_m in embeds.items():
                nll = model.obs_models[m].nll(states, e_m).mean()
                q_logp = F.log_softmax(model.posteriors[m](states, e_m), dim=-1)
                # KL(p_full || q_surrogate), p_full detached as the distillation target.
                kl = (plus_logp[m].exp() * (plus_logp[m] - q_logp)).sum(-1).mean()
                loss = loss + nll + kl
            if not loss.requires_grad:
                continue
            opt.zero_grad()
            loss.backward()
            opt.step()
            running += float(loss.detach())
        print(f"[gain:efe] epoch {epoch+1}/{cfg.train.epochs} "
              f"world_model_loss={running/max(1,len(loader)):.4f}")
    return model


def _train_gain_regression(model, loader, cfg: Config):
    """Train all gain heads (MSE to the variant target). Core frozen. Returns model."""
    device = cfg.train.device
    model = model.to(device)
    for p in model.core.parameters():
        p.requires_grad_(False)
    params = [p for h in model.gain_heads.values() for p in h.parameters()]
    if model.physio is not None:
        params += list(model.physio.parameters())
    opt = torch.optim.Adam(params, lr=cfg.train.lr)

    for epoch in range(cfg.train.epochs):
        running = 0.0
        for batch in loader:
            targets, states = compute_gain_targets(model, batch, cfg)
            arousal = None
            if model.physio is not None and batch.get("phys") is not None:
                # phys window per sequence: (B, C_phys, W) -> arousal (B,)
                arousal = model.arousal(batch["phys"].to(device))
            pred = model.predicted_gains(states, arousal=arousal)
            loss = sum(F.mse_loss(pred[m], targets[m]) for m in targets)
            opt.zero_grad()
            loss.backward()
            opt.step()
            running += float(loss.detach())
        print(f"[gain:{cfg.gain.variant}] epoch {epoch+1}/{cfg.train.epochs} "
              f"mse={running/max(1,len(loader)):.4f}")
    return model
