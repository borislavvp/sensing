#!/usr/bin/env python3
"""Experiment #0 — Cross-device data alignment (THE BLOCKER).

This script aligns sensor data from all available devices to a common video timeline
using the alignment metadata (which was created using dataset/alignment/ tools).

Workflow that created the metadata:
  1. Convert IMU/PPG to WAV: imu2wav_*.py, ppg2wav_*.py
  2. Load WAV + video in Audacity, mark sync points
  3. Run align_data.py to compute offsets → alignment_metadata.json

This experiment (exp00):
  4. Load alignment_metadata.json
  5. Load raw sensor data
  6. Apply computed offsets to align all devices to video timeline
  7. Save aligned data with common t_rel column

Run:
    python src/active_sensing/old/experiments/exp00_alignment.py \
        --participant-id C001_P001 \
        --session-id 2025-12-21-10-32-55 \
        --raw-data-dir dataset \
        --output-dir data_aligned
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from typing import Dict, Optional

# Make dependencies importable
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "dataset"))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "dataset" / "alignment"))

try:
    from utils import read_data
    READERS_AVAILABLE = True
except ImportError:
    print("WARNING: dataset/utils/read_data.py not available")
    READERS_AVAILABLE = False

# Import alignment utilities
try:
    from align_data import jianying_time_parser, audacity_label_parser, parse_glasses_marker, align_devices2glasses
    ALIGN_UTILS_AVAILABLE = True
except ImportError:
    print("WARNING: dataset/alignment/align_data.py utilities not available")
    ALIGN_UTILS_AVAILABLE = False


def load_alignment_metadata(metadata_path: Path, participant_id: str, session_id: str):
    """Load alignment metadata for specific participant/session."""
    with open(metadata_path) as f:
        metadata = json.load(f)

    if participant_id not in metadata:
        raise ValueError(f"Participant {participant_id} not found in metadata")

    if session_id not in metadata[participant_id]:
        raise ValueError(f"Session {session_id} not found for participant {participant_id}")

    return metadata[participant_id][session_id]


def compute_device_offset_from_metadata(signal_anchors: list, visual_anchors: list) -> tuple[float, float]:
    """Compute offset using alignment metadata.

    This replicates the logic from align_data.py but works with the stored metadata.

    Returns:
        offset_s: Device starts this many seconds BEFORE video (device_time + offset = video_time)
        std_s: Standard deviation of offset (quality metric)
    """
    signal_arr = np.array(signal_anchors)
    visual_arr = np.array(visual_anchors)

    # offset = visual_time - device_time
    # This matches align_data.py: start_time_diff = device_markers - glasses_markers
    offsets = visual_arr - signal_arr

    return float(np.mean(offsets)), float(np.std(offsets))


def align_timestamps_to_video(timestamps_device: np.ndarray, offset_s: float,
                               video_start: float, video_end: float) -> tuple[np.ndarray, np.ndarray]:
    """Align device timestamps to video timeline.

    Args:
        timestamps_device: Device timestamps (seconds from device start)
        offset_s: Offset to add (visual_time - device_time)
        video_start: Start time of video reference window
        video_end: End time of video reference window

    Returns:
        aligned_timestamps: Timestamps in video timeline
        mask: Boolean mask for samples within video window
    """
    aligned = timestamps_device + offset_s
    mask = (aligned >= video_start) & (aligned <= video_end)
    return aligned, mask


def save_aligned_csv(df: pd.DataFrame, output_path: Path, device_name: str):
    """Save aligned data to CSV."""
    df.to_csv(output_path, index=False)
    print(f"  ✓ Saved {device_name}: {len(df)} samples → {output_path.name}")


def align_glasses_data(export_dir: Path, output_dir: Path) -> Dict:
    """Align glasses data (IMU, gaze, world) - reference device, no offset needed."""
    print("\n=== Aligning Glasses Data (Reference Device) ===")

    output_dir.mkdir(parents=True, exist_ok=True)

    # Glasses is the reference timeline
    print("  Loading glasses IMU...")
    glasses_imu = read_data.read_glasses_imu(str(export_dir))
    glasses_imu['t_rel'] = (glasses_imu['timestamp [ns]'] - glasses_imu['timestamp [ns]'].min()) / 1e9

    print("  Loading glasses gaze...")
    glasses_gaze = read_data.read_glasses_gaze(str(export_dir))
    glasses_gaze['t_rel'] = (glasses_gaze['timestamp [ns]'] - glasses_gaze['timestamp [ns]'].min()) / 1e9

    print("  Loading glasses world...")
    glasses_world = read_data.read_glasses_world(str(export_dir))
    glasses_world['t_rel'] = (glasses_world['timestamp [ns]'] - glasses_world['timestamp [ns]'].min()) / 1e9

    # Save
    save_aligned_csv(glasses_imu, output_dir / "glasses_imu_aligned.csv", "glasses IMU")
    save_aligned_csv(glasses_gaze, output_dir / "glasses_gaze_aligned.csv", "glasses gaze")
    save_aligned_csv(glasses_world, output_dir / "glasses_world_aligned.csv", "glasses world")

    duration = float(glasses_imu['t_rel'].max())
    print(f"  Duration: {duration:.1f}s")

    return {
        'duration_s': duration,
        'samples': {
            'imu': len(glasses_imu),
            'gaze': len(glasses_gaze),
            'world': len(glasses_world)
        }
    }


def align_device_data(device_name: str, csv_path: Path, reader_func,
                      signal_anchors: list, visual_anchors: list,
                      video_start: float, video_end: float,
                      output_dir: Path) -> Dict:
    """Generic device alignment function.

    Args:
        device_name: Human-readable device name
        csv_path: Path to device CSV directory or file
        reader_func: Function to read the device data
        signal_anchors: List of timestamps in device timeline (seconds)
        visual_anchors: List of timestamps in video timeline (seconds)
        video_start: Video reference start time
        video_end: Video reference end time
        output_dir: Where to save aligned data
    """
    print(f"\n=== Aligning {device_name} Data ===")

    # Compute offset using metadata
    offset_s, std_s = compute_device_offset_from_metadata(signal_anchors, visual_anchors)
    print(f"  Computed offset: {offset_s:+.3f}s (std: {std_s:.4f}s)")

    if std_s > 0.5:
        print(f"  ⚠️  WARNING: High alignment uncertainty (std={std_s:.3f}s)")

    # Load data
    print(f"  Loading {device_name} data from {csv_path}...")
    df = reader_func(str(csv_path))

    # Convert timestamp to seconds
    if 'timestamp [ns]' in df.columns:
        # Nanoseconds (glasses)
        t_device = (df['timestamp [ns]'] - df['timestamp [ns]'].min()) / 1e9
    elif 'timestamp' in df.columns:
        # Milliseconds (wristband, ring)
        df['timestamp'] = df['timestamp'].astype(float)
        t_device = (df['timestamp'] - df['timestamp'].min()) / 1000.0
    else:
        # ISO timestamp (Apple Watch)
        df['timestamp_dt'] = pd.to_datetime(df['timestamp'])
        t_device = (df['timestamp_dt'] - df['timestamp_dt'].min()).dt.total_seconds()

    # Align to video timeline
    df['t_device'] = t_device
    df['t_rel'], mask = align_timestamps_to_video(t_device.values, offset_s, video_start, video_end)
    df_aligned = df[mask].copy()

    if len(df_aligned) == 0:
        print(f"  ⚠️  WARNING: No samples within video window after alignment!")
        return None

    return {
        'offset_s': offset_s,
        'offset_std_s': std_s,
        'samples': len(df_aligned),
        'data': df_aligned
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--participant-id", required=True, help="e.g., C001_P001")
    ap.add_argument("--session-id", required=True, help="e.g., 2025-12-21-10-32-55")
    ap.add_argument("--raw-data-dir", default="dataset", help="Root directory containing raw data")
    ap.add_argument("--output-dir", default="data_aligned", help="Output directory for aligned data")
    ap.add_argument("--metadata-path", default=None,
                    help="Path to alignment_metadata.json (default: dataset/alignment/alignment_metadata.json)")
    args = ap.parse_args(argv)

    if not READERS_AVAILABLE:
        print("ERROR: dataset/utils/read_data.py not available")
        return 1

    # Load metadata
    metadata_path = Path(args.metadata_path) if args.metadata_path else \
                    Path(__file__).resolve().parents[4] / "dataset" / "alignment" / "alignment_metadata.json"

    if not metadata_path.exists():
        print(f"ERROR: Alignment metadata not found at {metadata_path}")
        return 1

    print(f"Loading alignment metadata from {metadata_path}")
    session_meta = load_alignment_metadata(metadata_path, args.participant_id, args.session_id)

    file_info = session_meta.get("file_info", {})
    start_align = session_meta.get("start_alignment", {})

    print(f"\n{'='*70}")
    print(f"Aligning data for {args.participant_id} / {args.session_id}")
    print(f"{'='*70}")
    print(f"Available devices:")
    for device in ['ring', 'wristband', 'apple_watch']:
        available = start_align.get(device, {}).get('available', False)
        approach = start_align.get(device, {}).get('alignment_approach', 'N/A') if available else ''
        status = f"✓ ({approach})" if available else "✗"
        print(f"  {device:15} {status}")

    # Set up output directory
    output_dir = Path(args.output_dir) / args.participant_id / args.session_id
    output_dir.mkdir(parents=True, exist_ok=True)

    raw_data_dir = Path(args.raw_data_dir)

    # Alignment report
    alignment_report = {
        'participant_id': args.participant_id,
        'session_id': args.session_id,
        'metadata_source': str(metadata_path),
        'devices': {}
    }

    # Align glasses (reference)
    # TODO: Make path discovery more robust
    glasses_export = raw_data_dir / "p1" / "export"

    if not glasses_export.exists():
        print(f"ERROR: Glasses export directory not found at {glasses_export}")
        print("Expected structure: dataset/p1/export/")
        return 1

    glasses_info = align_glasses_data(glasses_export, output_dir)
    alignment_report['devices']['glasses'] = glasses_info
    video_duration = glasses_info['duration_s']

    # Align other devices
    # Wristband
    if start_align.get('wristband', {}).get('available'):
        signal_anchors = start_align['wristband'].get('signal_anchors')
        visual_anchors = start_align['wristband'].get('visual_anchors')

        if signal_anchors and visual_anchors:
            wristband_csv = raw_data_dir / "p1" / "watch" / "csv" / "biovital_s2_10"
            if wristband_csv.exists():
                result = align_device_data(
                    "Wristband IMU", wristband_csv, read_data.read_wristband_imu,
                    signal_anchors, visual_anchors, 0, video_duration, output_dir)

                if result:
                    save_aligned_csv(result['data'], output_dir / "wristband_imu_aligned.csv", "wristband IMU")
                    alignment_report['devices']['wristband'] = {k: v for k, v in result.items() if k != 'data'}

    # Ring
    if start_align.get('ring', {}).get('available'):
        signal_anchors = start_align['ring'].get('signal_anchors')
        visual_anchors = start_align['ring'].get('visual_anchors')

        if signal_anchors and visual_anchors:
            ring_output = raw_data_dir / "p1" / "ring" / "output"
            if ring_output.exists():
                result = align_device_data(
                    "Ring", ring_output, read_data.read_ring,
                    signal_anchors, visual_anchors, 0, video_duration, output_dir)

                if result:
                    save_aligned_csv(result['data'], output_dir / "ring_aligned.csv", "ring")
                    alignment_report['devices']['ring'] = {k: v for k, v in result.items() if k != 'data'}

    # Apple Watch
    if start_align.get('apple_watch', {}).get('available'):
        signal_anchors = start_align['apple_watch'].get('signal_anchors')
        visual_anchors = start_align['apple_watch'].get('visual_anchors')

        if signal_anchors and visual_anchors and file_info.get('apple_watch'):
            pebbl_dir = raw_data_dir / "p1" / "watch" / file_info['apple_watch']
            if pebbl_dir.exists():
                result = align_device_data(
                    "Apple Watch", pebbl_dir, read_data.read_apple_watch_high,
                    signal_anchors, visual_anchors, 0, video_duration, output_dir)

                if result:
                    save_aligned_csv(result['data'], output_dir / "apple_watch_high_aligned.csv", "apple_watch")
                    alignment_report['devices']['apple_watch'] = {k: v for k, v in result.items() if k != 'data'}

    # Save report
    report_path = output_dir / "alignment_report.json"
    with open(report_path, 'w') as f:
        json.dump(alignment_report, f, indent=2)

    print(f"\n{'='*70}")
    print("✓ Alignment Complete!")
    print(f"{'='*70}")
    print(f"Aligned data: {output_dir}")
    print(f"Report: {report_path}")
    print(f"\nDevices aligned: {', '.join(k for k in alignment_report['devices'].keys())}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
