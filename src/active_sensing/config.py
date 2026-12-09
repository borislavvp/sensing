"""Typed configuration objects + YAML loading.

Usage::

    from active_sensing.config import Config
    cfg = Config.load("configs/default.yaml")
    cfg.lnn.hidden_size          # -> 128

Keeping config in dataclasses (rather than raw dicts) gives editor autocomplete,
defaults in one place, and a single source of truth that mirrors the phases in
initial.md. YAML only needs to override what differs from the defaults below.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any


# --------------------------------------------------------------------------- #
# Sub-configs, grouped by pipeline stage.
# --------------------------------------------------------------------------- #
@dataclass
class PathsConfig:
    dataset_root: str = "dataset"
    outputs_root: str = "outputs"
    # Per-participant sub-paths relative to <dataset_root>/<participant>/
    glasses_export_dir: str = "export"
    watch_dir: str = "watch"


@dataclass
class SyncConfig:
    """Cross-device temporal alignment (see IMPROVEMENTS.md §0 — this is a BLOCKER).

    The watch and glasses clocks are ~359 days apart in p1, so absolute timestamps
    cannot be used. We estimate a constant offset by cross-correlating the two IMU
    acceleration-magnitude signals, optionally seeded by the manual sync markers in
    the Audacity `Labels*.txt` track.
    """
    resample_hz: float = 50.0          # common grid for cross-correlation
    max_lag_seconds: float = 600.0     # search +/- 10 min for the offset
    use_label_markers: bool = True     # seed/validate with Labels*.txt anchors
    min_corr: float = 0.3              # warn if best correlation is below this


@dataclass
class ContextConfig:
    """Phase 0 unsupervised context labels (see IMPROVEMENTS.md §4)."""
    frame_fps: float = 1.0             # frames sampled from video for clustering
    encoder: str = "dinov2"            # "dinov2" | "clip"
    clip_model: str = "ViT-B-32"
    clip_pretrained: str = "laion2b_s34b_b79k"
    cluster_algo: str = "hdbscan"      # "hdbscan" | "kmeans"
    n_clusters: int = 20               # used when cluster_algo == "kmeans"
    hdbscan_min_cluster_size: int = 50
    # Cluster-quality gate: reject a clustering whose silhouette is below this.
    min_silhouette: float = 0.05


@dataclass
class EncoderConfig:
    imu_window_seconds: float = 2.0
    imu_window_hz: float = 50.0        # IMU resample rate inside a window
    imu_embed_dim: int = 64
    vision_embed_dim: int = 384        # DINOv2-S = 384; CLIP ViT-B = 512
    audio_window_seconds: float = 2.0
    audio_embed_dim: int = 64


@dataclass
class LNNConfig:
    """Liquid network core (see IMPROVEMENTS.md §3; implemented in models/liquid.py)."""
    cell_type: str = "cfc"             # "cfc" | "ltc"
    backend: str = "native"            # "native" (pure torch) | "ncps" (optional library)
    hidden_size: int = 128
    backbone_units: int = 128
    backbone_layers: int = 2
    activation: str = "lecun_tanh"     # lecun_tanh | tanh | relu | gelu
    ode_unfolds: int = 6               # LTC solver sub-steps (ignored by CfC)
    mixed_memory: bool = True          # LSTM-augmented memory for long gaps
    mode: str = "default"              # CfC mode: default | no_gate
    predictive_head: bool = True       # add next-context predictor (world model / surprise)
    latent_dynamics: bool = True       # predict next hidden state + precision (intrinsic surprise)


@dataclass
class GainConfig:
    """Contrastive information-gain heads + cost-aware policy (IMPROVEMENTS.md §2).

    ``variant`` selects the discussed model variations (STRATEGY.md):
      * "supervised" — regress to the labeled CE-gap  gain = CE_imu - CE_imu+m  (baseline).
      * "surprise"   — regress to the label-free entropy drop  gain = H_imu - H_imu+m
                       (realized; cheap self-supervised baseline).
      * "efe"        — expected free energy: the gain is the EXPECTED uncertainty reduction from
                       sensing m, estimated from the IMU-only state via a learned observation
                       model + posterior surrogate, BEFORE paying for the sensor (Pillar A, the
                       headline). See models/world_model.py.
    ``use_physiology`` adds a PPG-arousal prior to the predicted gain (Pillar B).
    """
    modalities: list[str] = field(default_factory=lambda: ["camera", "audio"])
    hidden_size: int = 64
    variant: str = "efe"               # "supervised" | "surprise" | "efe"
    efe_samples: int = 4               # look-ahead samples for the EFE expectation (<=0: mean)
    use_physiology: bool = False       # Pillar B: PPG-arousal gating prior
    physio_beta: float = 0.5           # weight of the arousal prior on predicted gain
    physio_mode: str = "precision"     # "precision" (gain *= 1+beta*arousal) | "add" (gain += beta*arousal)
    # Cost-aware activation: activate when gain_m - lambda_m * cost_m > theta.
    lambda_cost: dict[str, float] = field(
        default_factory=lambda: {"camera": 0.1, "audio": 0.05}
    )
    cost: dict[str, float] = field(
        default_factory=lambda: {"camera": 1.0, "audio": 0.5}
    )


@dataclass
class PolicyConfig:
    """Hysteresis state machine (initial.md §4.1)."""
    theta_high: dict[str, float] = field(
        default_factory=lambda: {"camera": 0.10, "audio": 0.08}
    )
    theta_low: dict[str, float] = field(
        default_factory=lambda: {"camera": 0.04, "audio": 0.03}
    )
    min_on_seconds: dict[str, float] = field(
        default_factory=lambda: {"camera": 1.0, "audio": 1.0}
    )
    max_on_seconds: dict[str, float] = field(
        default_factory=lambda: {"camera": 10.0, "audio": 5.0}
    )


@dataclass
class TrainConfig:
    lr: float = 1e-3
    batch_size: int = 32
    epochs: int = 30
    seq_len: int = 256                 # timesteps per training sequence
    # Modality-dropout rates during LNN training (initial.md §5.3).
    dropout: dict[str, float] = field(
        default_factory=lambda: {"camera": 0.3, "audio": 0.2}
    )
    latent_dynamics_weight: float = 0.1   # weight of the latent next-state prediction loss
    seed: int = 1234
    device: str = "cuda"               # "cuda" | "cpu" | "mps"


@dataclass
class Config:
    architecture: str = "contrastive_gain"  # contrastive_gain | system_proposal
    timestep_hz: float = 2.0           # master clock for the aligned Dataset
    paths: PathsConfig = field(default_factory=PathsConfig)
    sync: SyncConfig = field(default_factory=SyncConfig)
    context: ContextConfig = field(default_factory=ContextConfig)
    encoders: EncoderConfig = field(default_factory=EncoderConfig)
    lnn: LNNConfig = field(default_factory=LNNConfig)
    gain: GainConfig = field(default_factory=GainConfig)
    policy: PolicyConfig = field(default_factory=PolicyConfig)
    train: TrainConfig = field(default_factory=TrainConfig)

    # ---- loading -------------------------------------------------------- #
    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        """Build a Config from defaults, overlaying a YAML file if given."""
        cfg = cls()
        if path is None:
            return cfg
        import yaml  # lazy

        with open(path, "r", encoding="utf-8") as fh:
            overrides = yaml.safe_load(fh) or {}
        _apply_overrides(cfg, overrides)
        return cfg

    def to_dict(self) -> dict[str, Any]:
        return _to_dict(self)


def _apply_overrides(obj: Any, overrides: dict[str, Any]) -> None:
    """Recursively overlay a (possibly nested) dict onto a dataclass instance."""
    valid = {f.name for f in fields(obj)}
    for key, val in overrides.items():
        if key not in valid:
            raise KeyError(f"Unknown config key '{key}' for {type(obj).__name__}")
        cur = getattr(obj, key)
        if is_dataclass(cur) and isinstance(val, dict):
            _apply_overrides(cur, val)
        else:
            setattr(obj, key, val)


def _to_dict(obj: Any) -> Any:
    if is_dataclass(obj):
        return {f.name: _to_dict(getattr(obj, f.name)) for f in fields(obj)}
    return obj
