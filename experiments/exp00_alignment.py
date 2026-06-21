#!/usr/bin/env python3
"""Experiment #0 — cross-device temporal alignment (THE BLOCKER, IMPROVEMENTS.md §0).

Estimates the watch<->glasses offset by IMU accel cross-correlation, validates against
the Audacity sync markers in watch/Labels*.txt, and writes the result to
outputs/<participant>/alignment.json. Everything downstream refuses to run on an
untrusted offset, so this must pass first.

Run:
    python experiments/exp00_alignment.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make `src/` importable when running the file directly (no install needed).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from active_sensing.config import Config                       # noqa: E402
from active_sensing.data.loaders import (                      # noqa: E402
    Participant, load_glasses_imu, load_watch, summarize,
)
from active_sensing.data.parsers import read_audacity_labels    # noqa: E402
from active_sensing.data.sync import estimate_offset            # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)
    p = Participant(root=Path(args.participant_dir), cfg=cfg)

    print("== provenance / rates ==")
    for k, v in summarize(p).items():
        print(f"  {k}: {v}")

    g = load_glasses_imu(p, columns=[
        "timestamp [ns]", "acceleration x [G]", "acceleration y [G]", "acceleration z [G]"])
    w = load_watch(p, columns=["timestamp", "acc_x", "acc_y", "acc_z"])

    markers = None
    lt = p.labels_txt()
    if lt is not None:
        markers = [float(m["start"]) for m in read_audacity_labels(lt)]
        print(f"== sync markers (s, watch timeline): {markers}")

    al = estimate_offset(g, w, cfg.sync, label_markers=markers)
    print("== alignment ==")
    print(f"  offset_s    = {al.offset_s:+.3f}")
    print(f"  correlation = {al.correlation:.3f}")
    print(f"  overlap_s   = {al.n_overlap_s:.1f}")

    out_dir = Path(cfg.paths.outputs_root) / p.root.name
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "alignment.json"
    out.write_text(json.dumps(al.__dict__, indent=2))
    print(f"== wrote {out}")

    if not al.is_confident(cfg.sync.min_corr):
        print(f"WARNING: correlation < min_corr ({cfg.sync.min_corr}); offset unreliable.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
