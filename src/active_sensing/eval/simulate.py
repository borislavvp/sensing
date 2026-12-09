"""Offline simulation — the primary evaluation (initial.md §7.1), runnable end-to-end.

Genuine closed-loop replay on the master clock: the hidden state ``h`` is carried across
timesteps, and at each step

  1. a *decision* forward runs IMU-only from the current ``h`` -> predicted gains per modality
     (no sensor is paid for yet);
  2. the SensingPolicy (cost-aware hysteresis) consumes the gains and decides which modalities
     are ACTIVE this step;
  3. an *update* forward feeds ONLY the activated modalities and advances ``h``.

Because step 3 changes ``h``, the gains predicted at step 1 of the NEXT timestep depend on what
was sensed before — the closed perception-sensing loop of initial.md §4, which a single static
two-pass replay does not capture. Swap ``policy`` for a baseline (AlwaysOn / Random) to reproduce
initial.md §7.5.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import Config
from ..policy import SensingPolicy, ACTIVE


@dataclass
class SimResult:
    times: object            # (T,) seconds
    predictions: object      # (T,) argmax context
    context_gt: object       # (T,) ground-truth cluster
    active: dict             # modality -> (T,) bool mask
    gains: dict              # modality -> (T,) predicted gain
    confidence: object = None
    retained: object = None


def simulate(model, arrays: dict, cfg: Config, policy=None, *, privacy_level="balanced") -> SimResult:
    """Run the online closed-loop replay for one recording given materialized arrays."""
    import numpy as np
    import torch

    if policy is None:
        policy = SensingPolicy(cfg.policy, cfg.gain)
    policy.reset()

    device = next(model.parameters()).device
    model.eval()

    def t(x):
        return torch.as_tensor(np.asarray(x), dtype=torch.float32, device=device)[None]  # (1,T,...)

    imu = t(arrays["imu"])
    ts = t(arrays["timespans"])
    frame = t(arrays["frame_emb"]) if arrays.get("frame_emb") is not None else None
    audio = t(arrays["audio_feat"]) if arrays.get("audio_feat") is not None else None
    gt = np.asarray(arrays["context"]).astype("int64")
    T = gt.shape[0]
    times = np.cumsum(np.asarray(arrays["timespans"], dtype="float64"))

    # Per-step arousal (Pillar B), precomputed full-sequence (cheap; always-on signal).
    arousal_seq = None
    if getattr(model, "physio", None) is not None and arrays.get("phys") is not None:
        arousal_seq = model.arousal(t(arrays["phys"]))           # (1, T)

    mods = list(cfg.gain.modalities)
    active = {m: np.zeros(T, dtype=bool) for m in mods}
    gains = {m: np.zeros(T, dtype="float32") for m in mods}
    preds = np.zeros(T, dtype="int64")
    confidence = np.zeros(T, dtype="float32")
    retained = []
    last_observation = 0.0

    h = None
    with torch.no_grad():
        for ti in range(T):
            imu_t, ts_t = imu[:, ti:ti + 1], ts[:, ti:ti + 1]

            # (1) decision pass: IMU-only from the carried state -> predicted gains.
            dec = model(imu_t, ts_t, h0=h)
            ar_t = arousal_seq[:, ti] if arousal_seq is not None else None
            if cfg.architecture == "system_proposal":
                activity = (audio[:, ti:ti + 1].abs().mean().item()
                            if audio is not None else 0.0)
                motion = imu_t.std().item()
                g_t = model.predicted_gains(dec["states"], arousal=ar_t,
                    observation_age=min(float(times[ti] - last_observation), 60.0),
                    audio_activity=activity, motion_change=motion)
            else:
                g_t = model.predicted_gains(dec["states"], arousal=ar_t)
            step_gains = {m: float(g_t[m].reshape(-1)[-1]) for m in mods}
            for m in mods:
                gains[m][ti] = step_gains[m]

            # (2) policy decides activations for this step.
            decision = policy.step(float(times[ti]), step_gains)
            if privacy_level not in {"strict", "balanced", "research"}:
                raise ValueError(f"Unknown privacy level: {privacy_level}")
            if privacy_level == "strict":
                decision = {m: "DORMANT" for m in mods}
            for m in mods:
                active[m][ti] = (decision.get(m) == ACTIVE)

            # (3) update pass: feed only activated modalities, advance the canonical state.
            #     return_state=True carries cell hidden + LSTM memory across steps.
            f_in = frame[:, ti:ti + 1] if (frame is not None and active["camera"][ti]) else None
            a_in = (audio[:, ti:ti + 1]
                    if (audio is not None and "audio" in active and active["audio"][ti]) else None)
            upd = model(imu_t, ts_t, frame_emb=f_in, audio_feat=a_in, h0=h, return_state=True)
            h = upd["h_last"]
            probs = torch.softmax(upd["logits"][0, -1], -1)
            preds[ti] = int(probs.argmax(-1))
            confidence[ti] = float(probs.max())
            if any(active[m][ti] for m in mods):
                last_observation = float(times[ti])
            retained.append({"time": float(times[ti]), "context": int(preds[ti]),
                "confidence": float(confidence[ti]),
                "active": {m: bool(active[m][ti]) for m in mods},
                "privacy_level": privacy_level})

    return SimResult(times=times, predictions=preds, context_gt=gt, active=active,
                     gains=gains, confidence=confidence, retained=retained)


# ---- Baseline policies (drop-in for `policy=`) ---------------------------- #
class AlwaysOnPolicy:
    """B1: every modality always ACTIVE."""
    def __init__(self, cfg: Config):
        self.mods = list(cfg.gain.modalities)

    def reset(self): ...
    def step(self, t, predicted_gains):
        return {m: ACTIVE for m in self.mods}


class RandomPolicy:
    """B4: activate randomly at a target duty cycle (matched to ours for fairness)."""
    def __init__(self, cfg: Config, duty: float = 0.3, seed: int = 0):
        import numpy as np
        self.mods = list(cfg.gain.modalities)
        self.duty = duty
        self.rng = np.random.default_rng(seed)

    def reset(self): ...
    def step(self, t, predicted_gains):
        return {m: (ACTIVE if self.rng.random() < self.duty else "DORMANT") for m in self.mods}
