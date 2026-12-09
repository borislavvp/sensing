#!/usr/bin/env python3
"""Phase 2+3: train the context LNN and the gain heads, then save a checkpoint.

Two data sources:
  * real:      --participant dataset/p1   (needs alignment + Phase-0 caches; uses materialize)
  * synthetic: --synthetic                (no data needed; great for a dry run / CI)

Run:
    python src/active_sensing/old/scripts/03_train.py --synthetic --config configs/default.yaml
    python src/active_sensing/old/scripts/03_train.py --participant dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from active_sensing.config import Config                       # noqa: E402
from active_sensing.models import build_model, ModelDims        # noqa: E402
from active_sensing.train import train_lnn, train_gain_heads    # noqa: E402
from active_sensing.utils.checkpoint import save_checkpoint     # noqa: E402


def _synthetic_loader(cfg, spec):
    import torch
    from active_sensing.data.synthetic import build_synthetic_dataset
    ds = build_synthetic_dataset(cfg, train=True, spec=spec)
    return torch.utils.data.DataLoader(ds, batch_size=cfg.train.batch_size, shuffle=True)


def _real_loader(cfg, participant_dir):
    import json
    import torch
    from active_sensing.config import Config as _C  # noqa
    from active_sensing.data import (
        Participant, Alignment, build_aligned_recording, ArrayTimestepDataset,
    )

    p = Participant(root=Path(participant_dir), cfg=cfg)
    al_path = Path(cfg.paths.outputs_root) / p.root.name / "alignment.json"
    if not al_path.exists():
        raise FileNotFoundError(f"{al_path} missing — run experiments/exp00_alignment.py first.")
    al = Alignment(**json.loads(al_path.read_text()))
    rec = build_aligned_recording(p, al, cfg, materialize=True)
    ds = ArrayTimestepDataset(rec.arrays, seq_len=cfg.train.seq_len, train=True, cfg=cfg)
    n_ctx = int(rec.arrays["context"].max()) + 1
    dims = ModelDims(
        imu_in_channels=rec.arrays["imu"].shape[1],
        vision_in_dim=rec.arrays["frame_emb"].shape[-1],
        n_contexts=max(2, n_ctx),
    )
    return torch.utils.data.DataLoader(ds, batch_size=cfg.train.batch_size, shuffle=True), dims


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--participant", default=None)
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default=None, help="checkpoint path")
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)

    import torch
    if cfg.train.device == "cuda" and not torch.cuda.is_available():
        print("CUDA not available -> falling back to CPU.")
        cfg.train.device = "cpu"

    if args.synthetic or args.participant is None:
        from active_sensing.data.synthetic import SyntheticSpec
        spec = SyntheticSpec()
        loader = _synthetic_loader(cfg, spec)
        dims = ModelDims(imu_in_channels=spec.imu_channels, vision_in_dim=spec.vision_dim,
                         n_contexts=spec.n_contexts)
        out = args.out or str(Path(cfg.paths.outputs_root) / "synthetic" / "model.pt")
    else:
        loader, dims = _real_loader(cfg, args.participant)
        out = args.out or str(Path(cfg.paths.outputs_root) / Path(args.participant).name / "model.pt")

    model = build_model(cfg, dims)
    print(f"model params: {sum(p.numel() for p in model.parameters()):,}")
    model = train_lnn(model, loader, cfg)
    model = train_gain_heads(model, loader, cfg)
    save_checkpoint(model, cfg, dims, out)
    print(f"saved checkpoint -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
