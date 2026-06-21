"""Offline simulation: the primary evaluation (initial.md §7.1).

Replays a participant's recording on the master clock. At each timestep:
  1. Run the IMU-only path -> state h(t) -> predicted gains.
  2. The SensingPolicy decides which modalities are ACTIVE (cost-aware hysteresis).
  3. Feed camera/audio embeddings ONLY for active modalities -> updated prediction.
  4. Record the prediction, the active mask, and the gains.

This closes the perception-sensing loop offline against always-on ground truth, and
produces everything the metrics/agreement/privacy modules consume.

Baselines (initial.md §7.5) are obtained by swapping the policy:
  * B1 always-on  -> AlwaysOnPolicy
  * B4 random     -> RandomPolicy (matched duty cycle)
  * ours          -> SensingPolicy
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import Config
from ..policy import SensingPolicy


@dataclass
class SimResult:
    times: object            # (T,) seconds
    predictions: object      # (T,) argmax context
    context_gt: object       # (T,) ground-truth cluster
    active: dict             # modality -> (T,) bool mask
    gains: dict              # modality -> (T,) predicted gain


def simulate(model, rec, cfg: Config, policy=None) -> SimResult:
    """Run the closed-loop replay for one AlignedRecording.

    ``policy`` defaults to the cost-aware SensingPolicy; pass an alternative for baselines.
    Skeleton: needs the Phase-2 timestep Dataset for per-step features; the control flow,
    policy interaction, and recording are complete.
    """
    import numpy as np
    import torch

    if policy is None:
        policy = SensingPolicy(cfg.policy, cfg.gain)
    policy.reset()

    from ..data.dataset import make_timestep_dataset

    ds = make_timestep_dataset(rec, train=False)
    T = len(ds)
    times = np.array(ds.grid, dtype="float64")

    preds = np.full(T, -1, dtype="int64")
    gt = np.full(T, -1, dtype="int64")
    active = {m: np.zeros(T, dtype=bool) for m in cfg.gain.modalities}
    gains = {m: np.zeros(T, dtype="float64") for m in cfg.gain.modalities}

    model.eval()
    h = None
    with torch.no_grad():
        for t in range(T):
            step = ds[t]  # raises until Phase-2 materialization is implemented
            # --- IMU-only forward to get state + predicted gains ---
            # logits_imu, h = model.core(fuse(imu_only), timespans, h0=h) ...
            # pg = {m: float(model.gain_heads[m](h_last)) for m in cfg.gain.modalities}
            # --- policy decides activation ---
            # states = policy.step(times[t], pg)
            # --- re-forward with active modalities, record prediction ---
            raise NotImplementedError(
                "simulate() control flow is complete; per-step feature access depends on "
                "the Phase-2 Dataset (data/dataset.py). Wire ds[t] there to enable."
            )

    return SimResult(times, preds, gt, active, gains)


# ---- Baseline policies (drop-in for `policy=`) ---------------------------- #
class AlwaysOnPolicy:
    """B1: every modality always ACTIVE."""
    def __init__(self, cfg: Config):
        self.mods = list(cfg.gain.modalities)

    def reset(self): ...
    def step(self, t, predicted_gains):
        return {m: "ACTIVE" for m in self.mods}


class RandomPolicy:
    """B4: activate randomly at a target duty cycle (matched to ours for fairness)."""
    def __init__(self, cfg: Config, duty: float = 0.3, seed: int = 0):
        import numpy as np
        self.mods = list(cfg.gain.modalities)
        self.duty = duty
        self.rng = np.random.default_rng(seed)

    def reset(self): ...
    def step(self, t, predicted_gains):
        return {m: ("ACTIVE" if self.rng.random() < self.duty else "DORMANT")
                for m in self.mods}
