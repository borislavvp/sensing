"""Synthetic multimodal recordings — run the full pipeline before real data exists.

Generates arrays matching the verified p1 schema and the sample contract in
``data/dataset.py``, with *controllable* structure so a smoke test is meaningful:

  * A Markov context sequence (high self-transition) -> temporal persistence, so the
    fragmentation metric and the CfC's memory have something to model.
  * Each context has class-conditional signatures with TUNABLE separability per modality:
        vision_sep > audio_sep > imu_sep
    so that (a) IMU alone is only weakly informative (mirrors the real open question),
    and (b) adding camera reduces context cross-entropy more than audio -> the learned
    gains should come out  gain_camera > gain_audio > 0  (a sanity check for Phase 3).
  * Gaze dwell spikes near context transitions -> the agreement analysis has signal.

The exact same array dict is what the real pipeline will produce once frames are
embedded and streams aligned; only the *source* changes. Everything downstream consumes
``data.dataset.ArrayTimestepDataset``.

numpy-only (no torch) so generation works on a bare environment.
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import Config


@dataclass
class SyntheticSpec:
    n_steps: int = 512
    n_contexts: int = 5
    imu_channels: int = 6
    vision_dim: int = 32
    audio_mels: int = 16
    audio_frames: int = 8
    self_transition: float = 0.9
    imu_sep: float = 0.6        # weak: IMU only partly predicts context
    vision_sep: float = 2.5     # strong: camera is very informative
    audio_sep: float = 1.2      # medium
    noise: float = 1.0
    seed: int = 0
    # Seed for the *generative process* (class-conditional means + transition matrix).
    # Kept SEPARATE from ``seed`` and fixed by default so that train/eval splits (which differ
    # only in ``seed``) share the SAME modality->context relationship — otherwise a model
    # trained on one split cannot transfer to another and eval lands below chance.
    signature_seed: int = 7


def generate_arrays(cfg: Config, spec: SyntheticSpec | None = None) -> dict:
    """Return a dict of numpy arrays for one synthetic recording.

    Keys (T = spec.n_steps):
        imu        : (T, C, W)            float32  IMU windows
        frame_emb  : (T, Dv)              float32  pre-embedded "camera" frames
        audio_feat : (T, 1, M, Ta)        float32  log-mel-like audio features
        timespans  : (T,)                 float32  inter-step dt (seconds)
        context    : (T,)                 int64    ground-truth context cluster
        gaze_dwell : (T,)                 float32  attention proxy (peaks at transitions)
        phys       : (T, 7, W)            float32  ring physiology window (PPG+acc+temp, Pillar B)
    """
    import numpy as np

    sp = spec or SyntheticSpec()
    rng = np.random.default_rng(sp.seed)                  # samples the sequence + all noise
    sig = np.random.default_rng(sp.signature_seed)        # fixes the generative process
    T, K, C = sp.n_steps, sp.n_contexts, sp.imu_channels
    W = max(2, int(cfg.encoders.imu_window_seconds * cfg.encoders.imu_window_hz))
    Dv, M, Ta = sp.vision_dim, sp.audio_mels, sp.audio_frames

    # --- Markov context sequence ---------------------------------------- #
    trans = np.full((K, K), (1.0 - sp.self_transition) / max(1, K - 1))
    np.fill_diagonal(trans, sp.self_transition)
    ctx = np.empty(T, dtype="int64")
    ctx[0] = rng.integers(K)
    for t in range(1, T):
        ctx[t] = rng.choice(K, p=trans[ctx[t - 1]])

    # --- class-conditional means per modality --------------------------- #
    # Drawn from ``sig`` (not ``rng``) so the modality->context mapping is IDENTICAL across
    # splits; only the sampled sequence and the additive noise below depend on ``seed``.
    imu_mean = sig.standard_normal((K, C))
    vis_mean = sig.standard_normal((K, Dv))
    aud_mean = sig.standard_normal((K, M))

    # --- IMU windows: class mean + intra-window sinusoid + noise -------- #
    imu = np.empty((T, C, W), dtype="float32")
    phase = np.linspace(0, 2 * np.pi, W, endpoint=False)
    for t in range(T):
        base = (sp.imu_sep * imu_mean[ctx[t]])[:, None]            # (C,1)
        wave = np.sin(phase + imu_mean[ctx[t]][:, None])           # (C,W)
        imu[t] = base + 0.3 * wave + sp.noise * rng.standard_normal((C, W))

    # --- frame embeddings (strong signal) ------------------------------- #
    frame_emb = (sp.vision_sep * vis_mean[ctx]
                 + sp.noise * rng.standard_normal((T, Dv))).astype("float32")

    # --- audio features (medium signal), shaped (T,1,M,Ta) -------------- #
    audio = (sp.audio_sep * aud_mean[ctx][:, :, None]
             + sp.noise * rng.standard_normal((T, M, Ta)))
    audio_feat = audio[:, None, :, :].astype("float32")

    # --- timespans with jitter ------------------------------------------ #
    dt = 1.0 / cfg.timestep_hz
    timespans = (dt + 0.05 * dt * rng.standard_normal(T)).astype("float32")
    timespans[0] = dt

    # --- gaze dwell: peaks at context transitions ----------------------- #
    trans_mask = np.concatenate([[0], (ctx[1:] != ctx[:-1]).astype("float32")])
    gaze = (trans_mask + 0.1 * rng.random(T)).astype("float32")

    # --- physiology window (PPG+acc+temp, 7ch): arousal rises at transitions #
    # Pillar B: a cheap always-on signal correlated with salient moments. Channel layout
    # mirrors the real ring: [green, red, ir, acc_x, acc_y, acc_z, temp0].
    Cp = 7
    arousal = np.convolve(trans_mask, np.ones(5) / 5.0, mode="same")  # smoothed transitions
    phys = np.empty((T, Cp, W), dtype="float32")
    base_phys = rng.standard_normal((Cp,))
    for t in range(T):
        amp = 1.0 + 2.0 * arousal[t]                       # higher arousal -> larger PPG swing
        wave = amp * np.sin(phase + base_phys[:, None])    # (Cp, W)
        phys[t] = wave + sp.noise * rng.standard_normal((Cp, W))

    return {
        "imu": imu,
        "frame_emb": frame_emb,
        "audio_feat": audio_feat,
        "timespans": timespans,
        "context": ctx,
        "gaze_dwell": gaze,
        "phys": phys,
    }


def build_synthetic_dataset(cfg: Config, *, train: bool, spec: SyntheticSpec | None = None):
    """Convenience: arrays -> ArrayTimestepDataset ready for a DataLoader."""
    from .dataset import ArrayTimestepDataset

    arrays = generate_arrays(cfg, spec)
    return ArrayTimestepDataset(arrays, seq_len=cfg.train.seq_len, train=train, cfg=cfg)
