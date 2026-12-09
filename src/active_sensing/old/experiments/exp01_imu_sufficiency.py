#!/usr/bin/env python3
"""Experiment #1 — IMU-sufficiency probe (HIGHEST PRIORITY, IMPROVEMENTS.md §1).

The whole framework rests on one empirical question: does IMU alone carry enough signal
to predict visual context? This probe answers it in days, on the single participant we
already have, BEFORE building the full pipeline.

This experiment uses ALIGNED data from exp00_alignment.py.

Procedure:
  1. Load cached per-frame context labels (from scripts/02_cluster_context.py).
  2. Load aligned IMU data from data_aligned/ (produced by exp00).
  3. Build IMU windows aligned to each labeled frame.
  4. Train a simple IMU->context classifier (gradient-boosted trees on window features,
     or the 1D-CNN encoder) and report top-1/top-3 vs. the majority-class baseline.

Decision rule: if IMU-only accuracy is at/near the majority-class baseline, the approach
needs rescoping. If it is meaningfully above, proceed to Phase 2.

Run:
    # First, run exp00 to align data
    python src/active_sensing/old/experiments/exp00_alignment.py --participant-id C001_P001 --session-id 2025-12-21-10-32-55

    # Then run this experiment
    python src/active_sensing/old/experiments/exp01_imu_sufficiency.py \
        --participant-id C001_P001 \
        --session-id 2025-12-21-10-32-55 \
        --aligned-data-dir data_aligned \
        --config configs/default.yaml

    # Optional: compare different IMU sources
    python src/active_sensing/old/experiments/exp01_imu_sufficiency.py \
        --participant-id C001_P001 \
        --session-id 2025-12-21-10-32-55 \
        --aligned-data-dir data_aligned \
        --imu-source wristband \
        --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from active_sensing.config import Config                       # noqa: E402


def load_aligned_imu(aligned_data_dir: Path, participant_id: str, session_id: str,
                     imu_source: str = "glasses") -> pd.DataFrame:
    """Load aligned IMU data from exp00 output.

    Args:
        aligned_data_dir: Root directory of aligned data
        participant_id: e.g., C001_P001
        session_id: e.g., 2025-12-21-10-32-55
        imu_source: 'glasses', 'wristband', 'ring', or 'apple_watch'

    Returns:
        DataFrame with 't_rel' and IMU columns
    """
    session_dir = aligned_data_dir / participant_id / session_id

    if not session_dir.exists():
        raise FileNotFoundError(f"Aligned data not found at {session_dir}. "
                               f"Run exp00_alignment.py first.")

    # Load the appropriate IMU file
    imu_files = {
        'glasses': 'glasses_imu_aligned.csv',
        'wristband': 'wristband_imu_aligned.csv',
        'ring': 'ring_aligned.csv',
        'apple_watch': 'apple_watch_high_aligned.csv'
    }

    if imu_source not in imu_files:
        raise ValueError(f"Unknown IMU source: {imu_source}. Choose from {list(imu_files.keys())}")

    imu_path = session_dir / imu_files[imu_source]

    if not imu_path.exists():
        raise FileNotFoundError(f"IMU file not found: {imu_path}. "
                               f"Device '{imu_source}' may not be available for this session.")

    print(f"Loading aligned IMU from: {imu_path}")
    df = pd.read_csv(imu_path)

    if 't_rel' not in df.columns:
        raise ValueError(f"Aligned data missing 't_rel' column. Re-run exp00_alignment.py")

    print(f"  Loaded {len(df)} samples, duration: {df['t_rel'].max():.1f}s")

    return df


def detect_imu_columns(df: pd.DataFrame) -> dict:
    """Detect which IMU columns are available and return normalized names.

    Returns dict with 'gyro' and 'accel' keys, each containing [x, y, z] column names.
    """
    cols = df.columns.tolist()

    # Glasses format
    if "gyro x [deg/s]" in cols:
        return {
            'gyro': ["gyro x [deg/s]", "gyro y [deg/s]", "gyro z [deg/s]"],
            'accel': ["acceleration x [G]", "acceleration y [G]", "acceleration z [G]"]
        }

    # Wristband format (check with and without units in column names)
    elif "gx" in cols or "gx (deg/s)" in cols:
        gx = "gx" if "gx" in cols else "gx (deg/s)"
        ax = "ax" if "ax" in cols else "ax (m/s²)"
        return {
            'gyro': [gx, gx.replace('gx', 'gy'), gx.replace('gx', 'gz')],
            'accel': [ax, ax.replace('ax', 'ay'), ax.replace('ax', 'az')]
        }

    # Ring format
    elif "gyro_x" in cols:
        return {
            'gyro': ["gyro_x", "gyro_y", "gyro_z"],
            'accel': ["acc_x", "acc_y", "acc_z"]
        }

    # Apple Watch format
    elif "motionRotationRateX" in cols:
        return {
            'gyro': ["motionRotationRateX", "motionRotationRateY", "motionRotationRateZ"],
            'accel': ["accelerometerAccelerationX", "accelerometerAccelerationY", "accelerometerAccelerationZ"]
        }

    else:
        raise ValueError(f"Could not detect IMU column format. Available columns: {cols}")


def window_features(imu_df: pd.DataFrame, centers_s: np.ndarray, half_window_s: float) -> np.ndarray:
    """Extract hand-crafted IMU window features (mean/std/energy per axis).

    Fast, dependency-light alternative to the CNN: good enough to answer "is there signal?"

    Args:
        imu_df: DataFrame with 't_rel' and IMU columns
        centers_s: Array of window center times (seconds)
        half_window_s: Half-window size (seconds)

    Returns:
        Feature matrix (n_windows, n_features)
    """
    t = imu_df["t_rel"].to_numpy()

    # Detect column format
    imu_cols = detect_imu_columns(imu_df)
    all_cols = imu_cols['gyro'] + imu_cols['accel']

    # Extract data arrays
    cols_data = []
    for col in all_cols:
        if col not in imu_df.columns:
            raise ValueError(f"Expected column {col} not found in IMU data")
        cols_data.append(imu_df[col].astype(float).to_numpy())

    # Extract features for each window
    feats = []
    n_empty = 0

    for c in centers_s:
        sel = (t >= c - half_window_s) & (t <= c + half_window_s)
        n_selected = sel.sum()

        if n_selected == 0:
            # No data in this window - use zeros
            feats.append(np.zeros(len(cols_data) * 3))
            n_empty += 1
            continue

        row = []
        for arr in cols_data:
            seg = arr[sel]
            # Mean, std, RMS (energy)
            row += [seg.mean(), seg.std(), np.sqrt((seg ** 2).mean())]

        feats.append(np.asarray(row))

    if n_empty > 0:
        print(f"  WARNING: {n_empty}/{len(centers_s)} windows have no IMU data")

    return np.vstack(feats)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--participant-id", required=True, help="e.g., C001_P001")
    ap.add_argument("--session-id", required=True, help="e.g., 2025-12-21-10-32-55")
    ap.add_argument("--aligned-data-dir", default="data_aligned",
                    help="Directory containing aligned data from exp00")
    ap.add_argument("--config", default=None)
    ap.add_argument("--labels", default=None,
                    help="Path to cached context labels .npz. Defaults to outputs/<participant>/context.npz")
    ap.add_argument("--imu-source", default="glasses",
                    choices=["glasses", "wristband", "ring", "apple_watch"],
                    help="Which IMU source to use (default: glasses)")
    ap.add_argument("--compare-all", action="store_true",
                    help="Compare all available IMU sources")
    args = ap.parse_args(argv)

    cfg = Config.load(args.config)

    # Load context labels
    labels_path = Path(args.labels) if args.labels else (
        Path(cfg.paths.outputs_root) / args.participant_id / "context.npz")

    if not labels_path.exists():
        print(f"ERROR: context labels not found at {labels_path}.\n"
              f"Run src/active_sensing/old/scripts/02_cluster_context.py first (Phase 0).")
        return 2

    data = np.load(labels_path)
    frame_t, y = data["frame_t_rel"], data["context"]
    valid = y >= 0
    frame_t, y = frame_t[valid], y[valid]

    print(f"\n{'='*60}")
    print(f"IMU Sufficiency Test: {args.participant_id} / {args.session_id}")
    print(f"{'='*60}")
    print(f"Context labels: {len(y)} frames, {len(set(y.tolist()))} contexts")

    majority = np.bincount(y).max() / len(y)
    print(f"Majority-class baseline (top-1): {majority:.3f}")

    aligned_data_dir = Path(args.aligned_data_dir)

    # Determine which IMU sources to test
    if args.compare_all:
        imu_sources_to_test = ["glasses", "wristband", "ring", "apple_watch"]
    else:
        imu_sources_to_test = [args.imu_source]

    results = {}

    for imu_source in imu_sources_to_test:
        print(f"\n{'='*60}")
        print(f"Testing IMU source: {imu_source}")
        print(f"{'='*60}")

        try:
            # Load aligned IMU data
            imu = load_aligned_imu(aligned_data_dir, args.participant_id, args.session_id, imu_source)

            # Extract window features
            print("Extracting IMU window features...")
            X = window_features(imu, frame_t, cfg.encoders.imu_window_seconds / 2)

            print(f"Feature matrix: {X.shape}")

            # Train classifier
            from sklearn.ensemble import HistGradientBoostingClassifier
            from sklearn.model_selection import train_test_split
            from sklearn.metrics import top_k_accuracy_score

            Xtr, Xte, ytr, yte = train_test_split(
                X, y, test_size=0.3, random_state=cfg.train.seed, stratify=y)

            print("Training gradient boosting classifier...")
            clf = HistGradientBoostingClassifier(random_state=cfg.train.seed, max_iter=200)
            clf.fit(Xtr, ytr)

            proba = clf.predict_proba(Xte)
            top1 = top_k_accuracy_score(yte, proba, k=1, labels=clf.classes_)
            top3 = top_k_accuracy_score(yte, proba, k=min(3, len(clf.classes_)), labels=clf.classes_)

            print(f"\n{'='*60}")
            print(f"Results for {imu_source}:")
            print(f"{'='*60}")
            print(f"  IMU-only top-1 accuracy: {top1:.3f}")
            print(f"  IMU-only top-3 accuracy: {top3:.3f}")

            lift = top1 - majority
            print(f"  Lift over majority:      {lift:+.3f}")

            results[imu_source] = {
                'top1': float(top1),
                'top3': float(top3),
                'lift': float(lift),
                'majority_baseline': float(majority)
            }

        except FileNotFoundError as e:
            print(f"  Skipping {imu_source}: {e}")
            results[imu_source] = {'error': str(e)}

        except Exception as e:
            print(f"  Error processing {imu_source}: {e}")
            results[imu_source] = {'error': str(e)}

    # Summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")
    print(f"Majority baseline: {majority:.3f}\n")

    best_source = None
    best_lift = -1.0

    for source, res in results.items():
        if 'error' in res:
            print(f"{source:15} ✗ {res['error']}")
        else:
            top1 = res['top1']
            lift = res['lift']
            print(f"{source:15} top-1={top1:.3f}  lift={lift:+.3f}")

            if lift > best_lift:
                best_lift = lift
                best_source = source

    # Save results
    output_dir = Path(cfg.paths.outputs_root) / args.participant_id / args.session_id
    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "imu_sufficiency_results.json"

    with open(results_path, 'w') as f:
        json.dump({
            'participant_id': args.participant_id,
            'session_id': args.session_id,
            'majority_baseline': float(majority),
            'results': results,
            'best_source': best_source,
            'best_lift': float(best_lift)
        }, f, indent=2)

    print(f"\nResults saved to: {results_path}")

    # Verdict
    print(f"\n{'='*60}")
    print("VERDICT")
    print(f"{'='*60}")

    if best_lift < 0.05:
        print(f"IMU shows little signal over chance (best lift: {best_lift:+.3f})")
        print("⚠️  RESCOPE before Phase 2 — IMU alone insufficient")
        return 1
    else:
        print(f"IMU carries usable context signal (best lift: {best_lift:+.3f} with {best_source})")
        print("✓ Proceed to Phase 2 — IMU sufficiency confirmed")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
