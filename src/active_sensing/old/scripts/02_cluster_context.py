#!/usr/bin/env python3
"""Phase 0 (step 2): embed frames + cluster into context labels (IMPROVEMENTS.md §4).

Loads frames.npz, embeds with the frozen backbone (DINOv2/CLIP), clusters, validates with
silhouette/CH, and writes:
    outputs/<p>/frame_emb.npy   (N, D) float32 embeddings
    outputs/<p>/context.npz     frame_t_rel (N,), context (N,) int  (-1 = noise)

Run:
    python src/active_sensing/old/scripts/02_cluster_context.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from active_sensing.config import Config                       # noqa: E402
from active_sensing.context import cluster_embeddings           # noqa: E402
from active_sensing.encoders import build_vision_encoder        # noqa: E402


def _load_image_tensor(path, encoder):
    from PIL import Image
    import torch
    import torchvision.transforms as T

    # DINOv2 expects 224-ish normalized input; CLIP encoders ship their own preprocess.
    pre = getattr(encoder, "preprocess", None)
    img = Image.open(path).convert("RGB")
    if pre is not None:
        return pre(img)
    tf = T.Compose([
        T.Resize(256), T.CenterCrop(224), T.ToTensor(),
        T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    return tf(img)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    ap.add_argument("--batch-size", type=int, default=64)
    args = ap.parse_args(argv)

    import numpy as np
    import torch

    cfg = Config.load(args.config)
    name = Path(args.participant_dir).name
    cache = Path(cfg.paths.outputs_root) / name
    frames_npz = cache / "frames.npz"
    if not frames_npz.exists():
        print(f"ERROR: {frames_npz} missing. Run src/active_sensing/old/scripts/01_extract_frames.py first.")
        return 2

    fr = np.load(frames_npz, allow_pickle=True)
    paths, times = fr["paths"], fr["frame_t_rel"]
    encoder = build_vision_encoder(cfg.context, cfg.encoders)

    embs = []
    for i in range(0, len(paths), args.batch_size):
        batch = torch.stack([_load_image_tensor(p, encoder) for p in paths[i:i + args.batch_size]])
        with torch.no_grad():
            embs.append(encoder(batch).cpu().numpy())
    emb = np.concatenate(embs, axis=0).astype("float32")

    res = cluster_embeddings(emb, cfg.context)
    print(res.summary())
    np.save(cache / "frame_emb.npy", emb)
    np.savez(cache / "context.npz",
             frame_t_rel=np.asarray(times, dtype="float64"),
             context=np.asarray(res.labels, dtype="int64"))
    print(f"Wrote {cache/'frame_emb.npy'} and {cache/'context.npz'}")
    if not res.passed:
        print("WARNING: clustering failed the silhouette gate; retune encoder/K before training.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
