#!/usr/bin/env python3
"""Orchestrator: run the full offline pipeline for one participant (Phases 0->4).

This wires the steps in order and stops early on the two gates that matter
(IMPROVEMENTS.md §0 alignment, §1 IMU sufficiency). Each step is also runnable on its
own; this is the convenience path.

Run:
    python src/active_sensing/old/scripts/run_pipeline.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OLD = Path(__file__).resolve().parents[1]


def _run(rel: str, *args: str) -> int:
    cmd = [sys.executable, str(OLD / rel), *args]
    print(f"\n$ {' '.join(cmd)}")
    return subprocess.call(cmd)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)
    cfg = ["--config", args.config] if args.config else []
    pdir = args.participant_dir

    # Gate 1: cross-device alignment must succeed before anything multimodal.
    if _run("experiments/exp00_alignment.py", pdir, *cfg) != 0:
        print("STOP: alignment gate failed (IMPROVEMENTS.md §0).")
        return 1

    # Phase 0: frames -> context labels.
    _run("scripts/01_extract_frames.py", pdir, *cfg)
    _run("scripts/02_cluster_context.py", pdir, *cfg)

    # Gate 2: IMU sufficiency probe decides whether the framework is viable.
    if _run("experiments/exp01_imu_sufficiency.py", pdir, *cfg) != 0:
        print("STOP: IMU shows insufficient signal (IMPROVEMENTS.md §1). Rescope.")
        return 1

    # Phases 2-3: train context LNN + gain heads on the materialized recording.
    if _run("scripts/03_train.py", "--participant", pdir, *cfg) != 0:
        print("STOP: training failed.")
        return 1

    # Phase 4: evaluate (ours vs baselines).
    ckpt = str(ROOT / "outputs" / Path(pdir).name / "model.pt")
    _run("scripts/06_evaluate.py", "--participant", pdir, "--checkpoint", ckpt, *cfg)

    print("\nPipeline complete. See the metrics table above.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
