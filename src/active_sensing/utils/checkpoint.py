"""Model checkpoint save/load (config-aware, reconstructable)."""
from __future__ import annotations

from pathlib import Path


def save_checkpoint(model, cfg, dims, path: str | Path) -> None:
    """Save model weights + the config/dims needed to rebuild it."""
    import torch

    from ..config import Config  # noqa: F401 (documented dependency)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {"state_dict": model.state_dict(), "cfg": cfg.to_dict(), "dims": vars(dims)},
        path,
    )


def load_checkpoint(path: str | Path):
    """Rebuild a model from a checkpoint. Returns (model, cfg, dims)."""
    import torch

    from ..config import Config
    from ..models import build_model, ModelDims

    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    cfg = Config()
    from ..config import _apply_overrides

    _apply_overrides(cfg, ckpt["cfg"])
    dims = ModelDims(**ckpt["dims"])
    model = build_model(cfg, dims)
    model.load_state_dict(ckpt["state_dict"])
    return model, cfg, dims
