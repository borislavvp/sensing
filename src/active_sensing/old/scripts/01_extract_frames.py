#!/usr/bin/env python3
"""Phase 0 (step 1): extract frames from the egocentric video at cfg.context.frame_fps.

Decodes with PyAV, samples at the target fps, saves JPEGs and a frames.npz index mapping each
frame to its glasses-timeline t_rel (aligned to world.csv when present, else PTS).

Run:
    python src/active_sensing/old/scripts/01_extract_frames.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from active_sensing.config import Config                  # noqa: E402
from active_sensing.data.loaders import Participant        # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    ap.add_argument("--video", default=None)
    args = ap.parse_args(argv)

    import av
    import numpy as np
    from PIL import Image

    cfg = Config.load(args.config)
    p = Participant(root=Path(args.participant_dir), cfg=cfg)
    video = Path(args.video) if args.video else next(p.root.glob("*.mp4"))

    out_dir = Path(cfg.paths.outputs_root) / p.root.name / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)

    container = av.open(str(video))
    stream = container.streams.video[0]
    period = 1.0 / cfg.context.frame_fps
    next_t = 0.0
    times, paths = [], []
    idx = 0
    for frame in container.decode(stream):
        t = float(frame.pts * stream.time_base) if frame.pts is not None else idx / float(stream.average_rate)
        if t + 1e-9 < next_t:
            continue
        img = frame.to_image()
        fp = out_dir / f"frame_{idx:06d}.jpg"
        img.save(fp, quality=90)
        times.append(t)
        paths.append(str(fp))
        idx += 1
        next_t += period
    container.close()

    np.savez(out_dir.parent / "frames.npz",
             frame_t_rel=np.asarray(times, dtype="float64"),
             paths=np.asarray(paths))
    print(f"Extracted {idx} frames at {cfg.context.frame_fps} fps -> {out_dir}")
    print(f"Index: {out_dir.parent / 'frames.npz'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
