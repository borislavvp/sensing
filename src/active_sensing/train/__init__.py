"""Training loops: context LNN (Phase 2) and gain heads / world model (Phase 3)."""
from .lnn_train import train_lnn, apply_modality_dropout
from .gain_train import train_gain_heads, compute_gain_targets, train_world_model

__all__ = [
    "train_lnn",
    "apply_modality_dropout",
    "train_gain_heads",
    "compute_gain_targets",
    "train_world_model",
]
