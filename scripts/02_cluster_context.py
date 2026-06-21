#!/usr/bin/env python3
"""Phase 0 (step 2): embed frames + cluster into context labels (IMPROVEMENTS.md §4).

Reads outputs/<participant>/frames/, embeds with the frozen backbone, clusters, validates
the clustering, and writes outputs/<participant>/context.npz with arrays:
    frame_t_rel : (N,) seconds on the glasses master clock
    context     : (N,) int cluster id (-1 = noise)
This .npz is consumed by exp01_imu_sufficiency.py and the Phase-2 Dataset.

Run:
    python scripts/02_cluster_context.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from active_sensing.config import Config                       # noqa: E402
from active_sensing.context import cluster_embeddings           # noqa: E402
from active_sensing.encoders import build_vision_encoder        # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)
    name = Path(args.participant_dir).name
    frames_dir = Path(cfg.paths.outputs_root) / name / "frames"
    if not frames_dir.exists():
        print(f"ERROR: {frames_dir} missing. Run scripts/01_extract_frames.py first.")
        return 2

    encoder = build_vision_encoder(cfg.context, cfg.encoders)  # noqa: F841
    # TODO(phase0): load frames, batch through `encoder` -> embeddings (N, D); also load
    # each frame's t_rel from the frames index.
    raise NotImplementedError(
        "Embedding loop stub. Encode frames -> embeddings, then:\n"
        "    res = cluster_embeddings(embeddings, cfg.context)\n"
        "    print(res.summary()); np.savez(out, frame_t_rel=..., context=res.labels)\n"
        "Reject and retune if not res.passed (silhouette gate)."
    )


if __name__ == "__main__":
    raise SystemExit(main())
