#!/usr/bin/env python3
"""Phase 0 (step 1): extract frames from the egocentric video at cfg.context.frame_fps.

Writes outputs/<participant>/frames/frame_<idx>.jpg and a frames.npz index mapping each
frame to its glasses-timeline t_rel (so labels align to the master clock).

Run:
    python scripts/01_extract_frames.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from active_sensing.config import Config                  # noqa: E402
from active_sensing.data.loaders import Participant        # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    ap.add_argument("--video", default=None,
                    help="Path to egocentric video (defaults to the participant mp4).")
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)
    p = Participant(root=Path(args.participant_dir), cfg=cfg)
    video = Path(args.video) if args.video else next(p.root.glob("*.mp4"))

    out_dir = Path(cfg.paths.outputs_root) / p.root.name / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)

    # TODO(phase0): decode with PyAV, sample at cfg.context.frame_fps, save JPEGs, and
    # record each frame's presentation timestamp aligned to world.csv t_rel.
    raise NotImplementedError(
        f"Frame extraction stub. Decode {video} at {cfg.context.frame_fps} fps -> {out_dir}; "
        f"align timestamps via world.csv. (PyAV in requirements.txt.)"
    )


if __name__ == "__main__":
    raise SystemExit(main())
