#!/usr/bin/env python3
"""Experiment #1 — IMU-sufficiency probe (HIGHEST PRIORITY, IMPROVEMENTS.md §1).

The whole framework rests on one empirical question: does IMU alone carry enough signal
to predict visual context? This probe answers it in days, on the single participant we
already have, BEFORE building the full pipeline.

Procedure:
  1. Load cached per-frame context labels (from scripts/02_cluster_context.py).
  2. Build IMU windows aligned to each labeled frame (uses the exp00 offset for the
     watch IMU; glasses IMU needs no offset).
  3. Train a simple IMU->context classifier (gradient-boosted trees on window features,
     or the 1D-CNN encoder) and report top-1/top-3 vs. the majority-class baseline.

Decision rule: if IMU-only accuracy is at/near the majority-class baseline, the approach
needs rescoping. If it is meaningfully above, proceed to Phase 2.

Run:
    python experiments/exp01_imu_sufficiency.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from active_sensing.config import Config                       # noqa: E402
from active_sensing.data.loaders import Participant, load_glasses_imu  # noqa: E402


def window_features(imu_df, centers_s, half_window_s: float):
    """Hand-crafted IMU window features (mean/std/energy per axis) for a quick baseline.

    Fast, dependency-light alternative to the CNN: good enough to answer "is there signal?"
    """
    import numpy as np

    t = imu_df["t_rel"].to_numpy()
    axes = ["gyro x [deg/s]", "gyro y [deg/s]", "gyro z [deg/s]",
            "acceleration x [G]", "acceleration y [G]", "acceleration z [G]"]
    cols = [imu_df[a].to_numpy() for a in axes]
    feats = []
    for c in centers_s:
        sel = (t >= c - half_window_s) & (t <= c + half_window_s)
        if sel.sum() == 0:
            feats.append(np.zeros(len(axes) * 3))
            continue
        row = []
        for arr in cols:
            seg = arr[sel]
            row += [seg.mean(), seg.std(), np.sqrt((seg ** 2).mean())]
        feats.append(np.asarray(row))
    return np.vstack(feats)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    ap.add_argument("--labels", default=None,
                    help="Path to cached context labels .npz with arrays "
                         "(frame_t_rel, context). Defaults to outputs/<p>/context.npz")
    args = ap.parse_args(argv)

    import numpy as np

    cfg = Config.load(args.config)
    p = Participant(root=Path(args.participant_dir), cfg=cfg)

    labels_path = Path(args.labels) if args.labels else (
        Path(cfg.paths.outputs_root) / p.root.name / "context.npz")
    if not labels_path.exists():
        print(f"ERROR: context labels not found at {labels_path}.\n"
              f"Run scripts/02_cluster_context.py first (Phase 0).")
        return 2

    data = np.load(labels_path)
    frame_t, y = data["frame_t_rel"], data["context"]
    valid = y >= 0
    frame_t, y = frame_t[valid], y[valid]

    print(f"== {len(y)} labeled frames, {len(set(y.tolist()))} contexts")
    majority = np.bincount(y).max() / len(y)
    print(f"== majority-class baseline top-1 = {majority:.3f}")

    imu = load_glasses_imu(p, columns=[
        "timestamp [ns]", "gyro x [deg/s]", "gyro y [deg/s]", "gyro z [deg/s]",
        "acceleration x [G]", "acceleration y [G]", "acceleration z [G]"])
    X = window_features(imu, frame_t, cfg.encoders.imu_window_seconds / 2)

    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import top_k_accuracy_score

    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=0.3, random_state=cfg.train.seed, stratify=y)
    clf = HistGradientBoostingClassifier(random_state=cfg.train.seed)
    clf.fit(Xtr, ytr)
    proba = clf.predict_proba(Xte)
    top1 = top_k_accuracy_score(yte, proba, k=1, labels=clf.classes_)
    top3 = top_k_accuracy_score(yte, proba, k=min(3, len(clf.classes_)), labels=clf.classes_)

    print(f"== IMU-only top-1 = {top1:.3f}  top-3 = {top3:.3f}")
    lift = top1 - majority
    print(f"== lift over majority = {lift:+.3f}")
    if lift < 0.05:
        print("VERDICT: IMU shows little signal over chance — RESCOPE before Phase 2.")
        return 1
    print("VERDICT: IMU carries usable context signal — proceed to Phase 2.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
