#!/usr/bin/env python3
"""Compare p5 glasses-IMU dynamics with visual changes in synchronized video.

Run the analysis and start the synchronized browser viewer:
    python src/active_sensing/old/experiments/exp02_imu_visual_transitions.py --serve

Outputs are written under outputs/p5_transition_test by default. The original video is
served in place with HTTP range support; it is never copied or modified.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))
from active_sensing.eval.transitions import (  # noqa: E402
    context_shift_score, event_capture, imu_change_score, make_trigger_baselines,
    select_peak_indices, top_fraction_mask, visual_change_score,
)


def _csv_columns(path: Path, required: list[str]):
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [name for name in required if name not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing required columns: {missing}")
        yield from reader


def _load_imu_windows(imu_path: Path, world_path: Path, n_seconds: int):
    """Stream IMU CSV into per-video-second channel means/stds; align through world.csv."""
    # video offset resets to zero at each camera-file boundary in P5's concatenated export.
    # recording offset is continuous across those segments and follows the source clock.
    world_required = ["timestamp [ns]", "recording offset [secs]"]
    world_rows = list(_csv_columns(world_path, world_required))
    if len(world_rows) < 2:
        raise ValueError("world.csv needs at least two timestamped frames to verify alignment")
    wt = np.asarray([float(r["timestamp [ns]"]) for r in world_rows], dtype=np.float64)
    recording_t = np.asarray([float(r["recording offset [secs]"]) for r in world_rows], dtype=np.float64)
    if np.any(np.diff(wt) <= 0) or np.any(np.diff(recording_t) <= 0):
        raise ValueError("world.csv timestamps and recording offsets must be strictly increasing")
    # Robustly map the common source clock to the continuous concatenated-video timeline.
    offsets = recording_t - (wt - wt[0]) / 1e9
    clock_offset = float(np.median(offsets))
    residual = offsets - clock_offset
    residual_p95 = float(np.percentile(np.abs(residual), 95))
    if residual_p95 > 0.10:
        raise ValueError(f"world.csv clock-to-recording alignment residual is {residual_p95:.3f}s (>0.10s)")

    names = ["gyro x [deg/s]", "gyro y [deg/s]", "gyro z [deg/s]",
             "acceleration x [G]", "acceleration y [G]", "acceleration z [G]"]
    required = ["timestamp [ns]", *names]
    sums = np.zeros((n_seconds, 6), dtype=np.float64)
    sums2 = np.zeros_like(sums)
    counts = np.zeros(n_seconds, dtype=np.int64)
    first_video_t = math.inf
    last_video_t = -math.inf
    previous_ts = None
    for row in _csv_columns(imu_path, required):
        ts = float(row["timestamp [ns]"])
        if previous_ts is not None and ts <= previous_ts:
            raise ValueError("IMU timestamps must be strictly increasing")
        previous_ts = ts
        video_t = (ts - wt[0]) / 1e9 + clock_offset - recording_t[0]
        first_video_t = min(first_video_t, video_t)
        last_video_t = max(last_video_t, video_t)
        bin_ix = int(math.floor(video_t))
        if 0 <= bin_ix < n_seconds:
            vals = np.asarray([float(row[c]) for c in names], dtype=np.float64)
            sums[bin_ix] += vals
            sums2[bin_ix] += vals * vals
            counts[bin_ix] += 1
    if counts.min() == 0:
        empty = np.flatnonzero(counts == 0)
        raise ValueError(f"IMU has no samples in {len(empty)} video-second bins (first: {empty[:8].tolist()})")
    means = sums / counts[:, None]
    variances = np.maximum(sums2 / counts[:, None] - means * means, 0.0)
    features = np.concatenate([means, np.sqrt(variances)], axis=1)
    return features, {
        "imu_video_time_start_s": first_video_t,
        "imu_video_time_end_s": last_video_t,
        "world_alignment_offset_s": clock_offset - recording_t[0],
        "world_alignment_abs_residual_p95_s": residual_p95,
        "imu_samples_per_second_min": int(counts.min()),
        "imu_samples_per_second_median": float(np.median(counts)),
    }


def _video_embeddings(video_path: Path, n_seconds: int, batch_size: int):
    try:
        import av
        import torch
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Video embedding requires PyAV, torch, and Pillow; install requirements.txt") from exc

    from active_sensing.config import Config
    from active_sensing.encoders.vision import build_vision_encoder

    config = Config()
    encoder = build_vision_encoder(config.context, config.encoders)
    container = av.open(str(video_path))
    stream = container.streams.video[0]
    if stream.duration is not None:
        duration = float(stream.duration * stream.time_base)
    elif container.duration is not None:
        duration = float(container.duration / av.time_base)
    else:
        container.close()
        raise ValueError("Unable to determine video duration")
    if duration < n_seconds:
        container.close()
        raise ValueError(f"Video duration {duration:.2f}s is shorter than expected {n_seconds}s")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = getattr(encoder, "model", None)
    if model is not None:
        model.to(device)
    targets = np.arange(n_seconds, dtype=np.float64)
    embeddings: list[np.ndarray] = []
    batch: list[object] = []
    target_ix = 0

    def embed_batch(images):
        if not images:
            return
        normalized = []
        for image in images:
            scale = 256.0 / min(image.size)
            resized = (round(image.width * scale), round(image.height * scale))
            image = image.resize(resized, Image.Resampling.BICUBIC)
            left = (image.width - 224) // 2
            top = (image.height - 224) // 2
            image = image.crop((left, top, left + 224, top + 224))
            arr = np.asarray(image, dtype=np.float32) / 255.0
            arr = (arr - np.asarray([0.485, 0.456, 0.406], dtype=np.float32)) / np.asarray(
                [0.229, 0.224, 0.225], dtype=np.float32)
            normalized.append(torch.from_numpy(arr.transpose(2, 0, 1)))
        tensors = torch.stack(normalized).to(device)
        with torch.no_grad():
            out = encoder(tensors)
        embeddings.extend(out.detach().float().cpu().numpy())

    try:
        for frame in container.decode(stream):
            frame_t = float(frame.pts * stream.time_base) if frame.pts is not None else None
            if frame_t is None:
                continue
            while target_ix < n_seconds and frame_t >= targets[target_ix]:
                batch.append(frame.to_image().convert("RGB"))
                target_ix += 1
                if len(batch) >= batch_size:
                    embed_batch(batch)
                    batch.clear()
        embed_batch(batch)
    finally:
        container.close()
    if target_ix != n_seconds or len(embeddings) != n_seconds:
        raise ValueError(f"Decoded {len(embeddings)} of {n_seconds} requested 1 Hz frames")
    return np.asarray(embeddings, dtype=np.float32), duration, str(device)


def _video_pixel_changes(video_path: Path, n_seconds: int):
    """Fast 1 Hz mean absolute grayscale pixel difference, for quick manual review."""
    try:
        import av
    except ImportError as exc:
        raise RuntimeError("Pixel-change analysis requires PyAV") from exc
    container = av.open(str(video_path))
    stream = container.streams.video[0]
    if stream.duration is not None:
        duration = float(stream.duration * stream.time_base)
    elif container.duration is not None:
        duration = float(container.duration / av.time_base)
    else:
        container.close()
        raise ValueError("Unable to determine video duration")
    container.close()
    base_cmd = ["ffmpeg", "-v", "error", "-hwaccel", "videotoolbox", "-i", str(video_path),
                "-vf", "fps=1,scale=64:48:flags=fast_bilinear,format=gray",
                "-frames:v", str(n_seconds), "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    proc = subprocess.run(base_cmd, capture_output=True)
    expected_bytes = n_seconds * 64 * 48
    if proc.returncode != 0:
        # Hardware decode is a speed-up, not a requirement; retry in software if unavailable.
        software_cmd = base_cmd.copy()
        del software_cmd[software_cmd.index("-hwaccel"):software_cmd.index("-hwaccel") + 2]
        proc = subprocess.run(software_cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg frame sampling failed: {proc.stderr.decode(errors='replace')[-1200:]}")
    if len(proc.stdout) != expected_bytes:
        raise ValueError(f"ffmpeg returned {len(proc.stdout) // (64 * 48)} of {n_seconds} requested 1 Hz frames")
    arr = np.frombuffer(proc.stdout, dtype=np.uint8).reshape(n_seconds, 48, 64).astype(np.float32) / 255.0
    scores = np.mean(np.abs(np.diff(arr, axis=0)), axis=(1, 2))
    return scores.astype(np.float64), duration


def _scene_embeddings(video_path: Path, sample_every_s: int = 10, batch_size: int = 32):
    """Embed sparse video samples with DINOv2 for sustained environment-change scoring."""
    import av
    import torch

    from active_sensing.config import Config
    from active_sensing.encoders.vision import build_vision_encoder

    container = av.open(str(video_path))
    stream = container.streams.video[0]
    if stream.duration is not None:
        duration = float(stream.duration * stream.time_base)
    elif container.duration is not None:
        duration = float(container.duration / av.time_base)
    else:
        container.close()
        raise ValueError("Unable to determine video duration")
    container.close()
    # ffmpeg's fps filter emits samples strictly before EOF (0, step, ...).
    n_frames = max(2, int(duration // sample_every_s))

    config = Config()
    encoder = build_vision_encoder(config.context, config.encoders)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    encoder.model.to(device)
    frame_bytes = 224 * 224 * 3
    command = ["ffmpeg", "-v", "error", "-hwaccel", "videotoolbox", "-i", str(video_path),
               "-vf", f"fps=1/{sample_every_s},scale=-2:256:flags=fast_bilinear,"
                     "crop=224:224,format=rgb24",
               "-frames:v", str(n_frames), "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]

    def read_exact(pipe, size):
        data = bytearray()
        while len(data) < size:
            block = pipe.read(size - len(data))
            if not block:
                return bytes(data) if data else None
            data.extend(block)
        return bytes(data)

    def run_sampler(cmd):
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        vectors: list[np.ndarray] = []
        batch: list[object] = []

        def embed_batch(frames):
            if not frames:
                return
            arr = np.stack(frames).astype(np.float32) / 255.0
            arr = (arr - np.asarray([0.485, 0.456, 0.406], dtype=np.float32)) / np.asarray(
                [0.229, 0.224, 0.225], dtype=np.float32)
            tensor = torch.from_numpy(arr.transpose(0, 3, 1, 2)).to(device)
            with torch.no_grad():
                out = encoder(tensor)
            vectors.extend(out.detach().float().cpu().numpy())

        assert proc.stdout is not None
        try:
            for frame_ix in range(n_frames):
                raw = read_exact(proc.stdout, frame_bytes)
                if raw is None or len(raw) != frame_bytes:
                    break
                batch.append(np.frombuffer(raw, dtype=np.uint8).reshape(224, 224, 3))
                if len(batch) == batch_size:
                    embed_batch(batch)
                    batch.clear()
                    if (frame_ix + 1) % (batch_size * 10) == 0:
                        print(f"Embedded scene samples: {frame_ix + 1}/{n_frames}", flush=True)
            embed_batch(batch)
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        proc.stdout.close()
        stderr = proc.communicate()[1]
        return proc.returncode, np.asarray(vectors, dtype=np.float32), stderr

    code, embeddings, stderr = run_sampler(command)
    if code != 0:
        fallback = command.copy()
        del fallback[fallback.index("-hwaccel"):fallback.index("-hwaccel") + 2]
        code, embeddings, stderr = run_sampler(fallback)
    if code != 0:
        raise RuntimeError(f"ffmpeg scene sampling failed: {stderr.decode(errors='replace')[-1200:]}")
    if len(embeddings) != n_frames:
        raise ValueError(f"DINOv2 embedded {len(embeddings)} of {n_frames} scene samples")
    sample_times = np.arange(n_frames, dtype=np.float64) * sample_every_s
    return embeddings, sample_times, duration, str(device)


def _load_score_rows(score_path: Path):
    with score_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"No transition scores in {score_path}")
    return [{"t_s": float(r["time_s"]), "imu_change": float(r["imu_change"]),
             "visual_change": float(r["visual_change"])} for r in rows]


def _build_review(output_dir: Path, video_path: Path, annotation_path: Path,
                  sample_every_s: int = 10, window_seconds: int = 60,
                  scene_percentile: float = 98.0, scene_min_separation_s: int = 180):
    """Build the event-only viewer from cached scores plus sparse DINO scene embeddings."""
    score_path = output_dir / "transition_scores.csv"
    report_path = output_dir / "report.json"
    if not score_path.is_file() or not report_path.is_file():
        raise FileNotFoundError("Run the IMU/pixel analysis first to create transition_scores.csv and report.json")
    rows = _load_score_rows(score_path)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
    bike = annotation["bike_reference"]

    imu_values = np.asarray([r["imu_change"] for r in rows])
    spike_ix = select_peak_indices(imu_values, percentile=99.5, min_separation_bins=15)
    imu_spikes = [{"time_s": rows[int(i)]["t_s"], "score": rows[int(i)]["imu_change"]}
                  for i in spike_ix]

    embeddings, sample_times, video_duration, device = _scene_embeddings(video_path, sample_every_s)
    window_frames = max(1, int(round(window_seconds / sample_every_s)))
    scene_scores = context_shift_score(embeddings, window_frames=window_frames)
    scene_ix = select_peak_indices(scene_scores, percentile=scene_percentile,
                                   min_separation_bins=max(1, int(math.ceil(scene_min_separation_s / sample_every_s))))
    semantic_events = [{"time_s": float(sample_times[int(i)]), "score": float(scene_scores[int(i)]),
                        "near_bike_start": abs(float(sample_times[int(i)]) - float(bike["start_s"])) <= 60}
                       for i in scene_ix]
    nearest_bike_candidate = min(semantic_events,
                                 key=lambda e: abs(e["time_s"] - float(bike["start_s"])),
                                 default=None)
    bike_match = (nearest_bike_candidate is not None and
                  abs(nearest_bike_candidate["time_s"] - float(bike["start_s"])) <= 60)
    for event in semantic_events:
        event["bike_transition_candidate"] = bool(event is nearest_bike_candidate and bike_match)
    nearby = [e for e in semantic_events if e["bike_transition_candidate"]]
    bike_eval = {"reference_start_s": float(bike["start_s"]), "tolerance_s": 60,
                 "detected": bool(nearby),
                 "nearest_candidate_s": nearest_bike_candidate["time_s"] if nearest_bike_candidate else None,
                 "offset_s": (nearest_bike_candidate["time_s"] - float(bike["start_s"])
                              if nearest_bike_candidate else None),
                 "candidate_score": nearest_bike_candidate["score"] if bike_match else None}

    for r in rows:
        r["imu_spike"] = False
    for event in imu_spikes:
        # Score rows are one-second transitions; exact index by their timeline timestamp.
        target = int(round(event["time_s"]))
        idx = target - 1
        if 0 <= idx < len(rows):
            rows[idx]["imu_spike"] = True

    scene_segments = [
        {"start_s": 0.0, "end_s": float(bike["start_s"]), "label": "Desk / nail work", "kind": "reference"},
        {"start_s": float(bike["start_s"]), "end_s": float(bike["end_s"]),
         "label": bike["label"], "kind": "bike_reference"},
        {"start_s": float(bike["end_s"]), "end_s": video_duration,
         "label": "After bike (environment to review)", "kind": "unknown"},
    ]
    review = {
        "visual_environment_method": "DINOv2 ViT-S/14; cosine distance between mean embeddings in 60-second windows before/after each candidate",
        "scene_sample_interval_s": sample_every_s,
        "scene_window_seconds_each_side": window_seconds,
        "scene_peak_percentile": scene_percentile,
        "scene_min_separation_s": scene_min_separation_s,
        "scene_candidates": semantic_events,
        "bike_reference": bike,
        "bike_detection_check": bike_eval,
        "bike_reference_source": annotation["source"],
        "imu_peak_method": "local maxima above the 99.5th percentile, at least 15 seconds apart",
        "imu_spikes": imu_spikes,
        "scene_embedding_device": device,
    }
    report["review"] = review
    report["review_note"] = "Scene candidates are visual embedding shifts; bike interval is a user-provided reference for checking detector output."
    (output_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output_dir / "semantic_events.json").write_text(json.dumps({"events": semantic_events,
                                                                   "bike_reference": bike}, indent=2), encoding="utf-8")
    (output_dir / "imu_spikes.json").write_text(json.dumps(imu_spikes, indent=2), encoding="utf-8")
    _write_viewer(output_dir, video_path, rows, report, scene_segments, semantic_events, imu_spikes)
    print(f"DINOv2 scene candidates: {len(semantic_events)}; bike start detected within 60s: {bike_eval['detected']}")
    if bike_eval["nearest_candidate_s"] is not None:
        print(f"Nearest scene candidate to bike start: {bike_eval['nearest_candidate_s']:.0f}s")


def _evaluate(imu_scores, visual_scores, budget, seed, random_repeats=100):
    event_mask = top_fraction_mask(visual_scores, budget)
    imu_mask = top_fraction_mask(imu_scores, budget)
    periodic, random_masks = make_trigger_baselines(len(visual_scores), budget, seed, random_repeats)
    imu_result = event_capture(event_mask, imu_mask, tolerance_bins=1)
    periodic_result = event_capture(event_mask, periodic, tolerance_bins=1)
    random_results = [event_capture(event_mask, mask, tolerance_bins=1) for mask in random_masks]
    return {
        "event_definition": f"Top {budget:.0%} adjacent-frame visual change scores",
        "trigger_budget": budget,
        "matching_tolerance_seconds": 1,
        "imu_change": imu_result,
        "periodic": periodic_result,
        "random_mean": {k: float(np.mean([r[k] for r in random_results]))
                        for k in ("precision", "recall", "f1", "hits")},
        "random_std": {k: float(np.std([r[k] for r in random_results], ddof=1 if len(random_results) > 1 else 0))
                       for k in ("precision", "recall", "f1", "hits")},
        "random_repeats": len(random_results),
    }, event_mask, imu_mask, periodic, random_masks


def _match_trigger_times(trigger_times: list[float], event_times: list[float], tolerance_seconds: int):
    """Greedily match each trigger to at most one nearest unmatched reference event."""
    unmatched = set(range(len(event_times)))
    matches = []
    ordered_triggers = sorted(enumerate(trigger_times), key=lambda item: item[1])
    for trigger_ix, time_s in ordered_triggers:
        nearby = [ix for ix in unmatched if abs(event_times[ix] - time_s) <= tolerance_seconds]
        if nearby:
            event_ix = min(nearby, key=lambda ix: (abs(event_times[ix] - time_s), event_times[ix]))
            unmatched.remove(event_ix)
            matches.append({"trigger_index": trigger_ix, "event_index": event_ix,
                            "trigger_time_s": time_s, "event_time_s": event_times[event_ix]})
    return matches


def _load_annotation_reference_sets(annotation_dir: Path) -> dict:
    """Load P5 recording, agent-question, and episodic-memory moment intervals."""
    refs = {}
    recorded_path = next(annotation_dir.glob("annotations_1.1_*.json"))
    recorded_data = json.loads(recorded_path.read_text(encoding="utf-8"))
    refs["Recording moments"] = [
        {"start_s": float(item["start"]), "end_s": float(item["end"]),
         "label": str(item.get("command", "Recorded moment"))}
        for item in recorded_data.get("recorded", [])
    ]
    questions_path = next(annotation_dir.glob("annotations_2.1_*.json"))
    question_data = json.loads(questions_path.read_text(encoding="utf-8"))
    refs["Questions to agent"] = [
        {"start_s": float(item["start"]), "end_s": float(item["end"]),
         "label": f"Question {i + 1}"}
        for i, item in enumerate(question_data)
    ]
    memory_path = next(annotation_dir.glob("annotations_3.1_*.json"))
    memory_data = json.loads(memory_path.read_text(encoding="utf-8"))
    refs["Memory moments"] = [
        {"start_s": float(item["start_time"]), "end_s": float(item["end_time"]),
         "label": str(item.get("vivid_detail", f"Memory {i + 1}"))}
        for scene in memory_data.get("scenes", [])
        for i, item in enumerate(scene.get("vivid_details", []))
    ]
    return refs


def _match_trigger_times_to_intervals(trigger_times: list[float], intervals: list[dict],
                                      tolerance_seconds: int) -> list[dict]:
    """Match each trigger and each annotated interval at most once."""
    unmatched = set(range(len(intervals)))
    matches = []
    for trigger_index, trigger_time in enumerate(sorted(trigger_times)):
        candidates = []
        for event_index in unmatched:
            event = intervals[event_index]
            start, end = event["start_s"], event["end_s"]
            if start - tolerance_seconds <= trigger_time <= end + tolerance_seconds:
                distance = max(start - trigger_time, 0.0, trigger_time - end)
                candidates.append((distance, event_index))
        if candidates:
            distance, event_index = min(candidates)
            unmatched.remove(event_index)
            matches.append({"trigger_index": trigger_index, "event_index": event_index,
                            "trigger_time_s": trigger_time,
                            "event_start_s": intervals[event_index]["start_s"],
                            "event_end_s": intervals[event_index]["end_s"],
                            "distance_s": distance})
    return matches


def _manual_transition_comparison(scores: dict, event_times: list[float], seed: int = 42,
                                  random_repeats: int = 100,
                                  tolerance_seconds: int = 60,
                                  periodic_interval_seconds: int | None = None,
                                  annotation_reference_sets: dict | None = None) -> dict:
    """Compare IMU spikes with count-matched periodic and random checks."""
    rows = scores["rows"]
    n = len(rows)
    if not n:
        raise ValueError("Cannot evaluate an empty score timeline")
    imu_events = scores.get("imu_spikes", [])
    dino_events = scores.get("semantic_events", [])
    trigger_count = len(imu_events)
    if not trigger_count:
        raise ValueError("No IMU spikes available to set the baseline trigger count")
    row_times = np.asarray([float(r["t_s"]) for r in rows])
    duration_s = float(scores["duration_s"])
    periodic_interval_seconds = duration_s / trigger_count
    periodic_targets = np.arange(trigger_count, dtype=float) * periodic_interval_seconds
    periodic_indices = sorted({int(np.argmin(np.abs(row_times - max(1.0, t))))
                               for t in periodic_targets})
    periodic_times = row_times[periodic_indices].tolist()
    rng = np.random.default_rng(seed)
    random_masks = []
    for _ in range(random_repeats):
        mask = np.zeros(n, dtype=bool)
        mask[rng.choice(n, size=trigger_count, replace=False)] = True
        random_masks.append(mask)
    random_example = random_masks[0]
    candidate_times = {
        "IMU spikes": [float(e["time_s"]) for e in imu_events],
        "DINO context candidates": [float(e["time_s"]) for e in dino_events],
        "Periodic (IMU-count matched)": periodic_times,
        "Random example (IMU-count matched)": row_times[np.flatnonzero(random_example)].tolist(),
    }

    def summarize(times):
        matches = _match_trigger_times(times, event_times, tolerance_seconds)
        return {"trigger_count": len(times), "hits": len(matches),
                "events": len(event_times),
                "recall": len(matches) / len(event_times) if event_times else 0.0,
                "trigger_times_s": times,
                "matched_event_indices": [m["event_index"] for m in matches],
                "matches": matches}

    methods = {name: summarize(times) for name, times in candidate_times.items()}
    random_hits = [len(_match_trigger_times(candidate_times["Random example (IMU-count matched)"],
                                             event_times, tolerance_seconds))]
    # Recompute all seeded draws for uncertainty; the representative draw is also plotted above.
    for mask in random_masks[1:]:
        times = row_times[np.flatnonzero(mask)].tolist()
        random_hits.append(len(_match_trigger_times(times, event_times, tolerance_seconds)))
    methods["Random example (IMU-count matched)"].update({
        "random_repeats": random_repeats,
        "mean_hits": float(np.mean(random_hits)),
        "std_hits": float(np.std(random_hits, ddof=1 if random_repeats > 1 else 0)),
        "mean_recall": float(np.mean(random_hits) / len(event_times)) if event_times else 0.0,
        "std_recall": float(np.std(random_hits, ddof=1 if random_repeats > 1 else 0) /
                             len(event_times)) if event_times else 0.0,
    })
    reference_sets = {"Personally marked moments": [
        {"start_s": float(t), "end_s": float(t), "label": f"Mark {i + 1}"}
        for i, t in enumerate(event_times)
    ], **(annotation_reference_sets or {})}
    reference_results = {}
    for reference_name, intervals in reference_sets.items():
        results = {}
        for method_name, method in methods.items():
            if method_name.startswith("Random"):
                draws = []
                rng_eval = np.random.default_rng(seed)
                for _ in range(random_repeats):
                    mask = np.zeros(n, dtype=bool)
                    mask[rng_eval.choice(n, size=trigger_count, replace=False)] = True
                    draws.append(row_times[np.flatnonzero(mask)].tolist())
                hit_counts = [len(_match_trigger_times_to_intervals(t, intervals, tolerance_seconds))
                              for t in draws]
                mean_hits = float(np.mean(hit_counts))
                std_hits = float(np.std(hit_counts, ddof=1 if random_repeats > 1 else 0))
                matches = _match_trigger_times_to_intervals(
                    method["trigger_times_s"], intervals, tolerance_seconds)
            else:
                hit_counts = None
                matches = _match_trigger_times_to_intervals(
                    method["trigger_times_s"], intervals, tolerance_seconds)
                mean_hits, std_hits = float(len(matches)), 0.0
            results[method_name] = {
                "trigger_count": method["trigger_count"], "event_count": len(intervals),
                "hits": int(round(mean_hits)) if hit_counts is None else mean_hits,
                "mean_hits": mean_hits, "std_hits": std_hits,
                "recall": mean_hits / len(intervals) if intervals else 0.0,
                "std_recall": std_hits / len(intervals) if intervals else 0.0,
                "matched_event_indices": [m["event_index"] for m in matches],
            }
        reference_results[reference_name] = {
            "event_count": len(intervals), "events": intervals, "methods": results,
        }
    return {
        "marked_events": len(event_times),
        "matching_tolerance_seconds": tolerance_seconds,
        "imu_trigger_count": trigger_count,
        "periodic_interval_seconds": periodic_interval_seconds,
        "random_trigger_count": trigger_count,
        "random_repeats": random_repeats,
        "random_seed": seed,
        "dino_trigger_count": len(dino_events),
        "dino_definition": "shown sustained context-shift candidates (DINOv2, 60s windows, 10s grid)",
        "methods": methods,
        "reference_sets": reference_results,
    }


def _write_viewer(output_dir: Path, video_path: Path, rows: list[dict], report: dict,
                  scene_segments: list[dict], semantic_events: list[dict], imu_spikes: list[dict]):
    payload = {"duration_s": report["video_duration_s"], "rows": rows, "report": report,
               "scene_segments": scene_segments, "semantic_events": semantic_events,
               "imu_spikes": imu_spikes}
    (output_dir / "scores.json").write_text(json.dumps(payload), encoding="utf-8")
    html = r'''<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P5 environment changes and IMU spikes</title><style>
*{box-sizing:border-box}body{font:15px system-ui,sans-serif;margin:0;background:#111827;color:#e5e7eb}main{max-width:1500px;margin:auto;padding:20px}
h1{font-size:22px;margin:0 0 8px}p,.hint{color:#aab8ca}.hint{font-size:13px;margin:8px 0 16px}
#layout{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(300px,1fr);gap:18px;align-items:start}video{width:100%;background:#000;border-radius:8px}
canvas{width:100%;height:360px;background:#0b1220;border-radius:8px;cursor:pointer}.legend{display:flex;flex-wrap:wrap;gap:18px;margin:10px 0;color:#cbd5e1}
.cyan{color:#38bdf8}.gold{color:#fbbf24}.bike{color:#818cf8}.card{background:#0b1220;border-radius:8px;padding:12px;margin:10px 0}
.list{max-height:260px;overflow:auto}.list button,.jump{width:100%;text-align:left;background:#1f2937;color:#e5e7eb;border:1px solid #475569;border-radius:5px;padding:7px 9px;margin:3px 0;cursor:pointer}
.list button:hover,.jump:hover,#mark:hover{background:#334155}.small{font-size:12px;color:#9ca3af}.status{font-weight:600;color:#e2e8f0}
#mark{background:#0e7490;color:#fff;border:0;border-radius:5px;padding:9px 12px;cursor:pointer}.remove{float:right;color:#fca5a5;background:transparent;border:0;cursor:pointer}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:right;padding:6px 3px;border-bottom:1px solid #263244}th:first-child,td:first-child{text-align:left}.error{color:#fca5a5}
@media(max-width:900px){#layout{grid-template-columns:1fr}}
</style></head><body><main><h1>P5: environment changes and IMU spikes</h1>
<p>Compare IMU, random, and periodic checks against your context marks and the P5 recording, agent-question, and memory annotations. DINO results remain in the comparison table. Matches allow a one-minute margin around each annotated moment.</p>
<div id="layout"><section><video id="video" controls preload="metadata" src="/video"></video>
<div class="legend"><span class="cyan">│ IMU spike</span><span style="color:#a78bfa">│ periodic check</span><span style="color:#e2e8f0">│ random check</span><span style="color:#34d399">● captured moment</span><span style="color:#fb7185">○ missed moment</span><span style="color:#2dd4bf">▬ recording</span><span style="color:#fb923c">▬ question</span><span class="bike">▬ bike reference interval</span></div>
<label class="small">Highlight captured moments for: <select id="strategy"></select></label>
<canvas id="plot" width="1400" height="360"></canvas><div class="hint">Random and periodic checks are always shown on separate lanes. The selector changes which reference moments are colored as captured or missed. Click the timeline to seek. <span id="where" class="status"></span></div>
<div class="card"><h3>Manual context-change reference</h3><button id="mark">Mark current time</button><div id="saveStatus" class="small">Loading saved marks…</div><div id="marks" class="list"></div></div>
<div class="card"><h3>Detection comparison by reference set</h3><div id="comparisonInfo" class="small">Loading annotations and saved marks…</div><div id="comparison"></div></div></section>
<section><div class="card"><h3>IMU change spikes</h3><div id="imuinfo" class="small"></div><div id="spikes" class="list">Loading…</div></div>
<div class="card"><h3>Bike reference</h3><div id="bikeinfo" class="small"></div><button id="bikejump" class="jump">Jump to bike segment start</button></div></section></div></main>
<script>
const video=document.querySelector('#video'),canvas=document.querySelector('#plot'),ctx=canvas.getContext('2d'),strategySelect=document.querySelector('#strategy');let data,markedTimes=[],comparisonData,referenceData;
const fmt=t=>{t=Math.max(0,Math.floor(t));let h=Math.floor(t/3600),m=Math.floor(t%3600/60),s=t%60;return [h,m,s].map(v=>String(v).padStart(2,'0')).join(':')};
function draw(){if(!data)return;const w=canvas.width,h=canvas.height,left=48,right=16,axisW=w-left-right,bandY=34,bandH=38,baseY=330;
ctx.clearRect(0,0,w,h);ctx.font='12px system-ui';ctx.fillStyle='#94a3b8';ctx.strokeStyle='#334155';
for(let k=0;k<=4;k++){let x=left+axisW*k/4;ctx.beginPath();ctx.moveTo(x,24);ctx.lineTo(x,baseY+4);ctx.stroke();ctx.fillText(fmt(data.duration_s*k/4),x-22,h-8)}
// Coarse context band: the bike section is an explicit reference; other stretches stay unlabelled.
ctx.fillStyle='#182235';ctx.fillRect(left,bandY,axisW,bandH);
for(const seg of data.scene_segments){let x=left+axisW*seg.start_s/data.duration_s,x2=left+axisW*seg.end_s/data.duration_s;
ctx.fillStyle=seg.kind==='bike_reference'?'rgba(129,140,248,.6)':seg.kind==='reference'?'rgba(71,85,105,.55)':'rgba(51,65,85,.25)';ctx.fillRect(x,bandY,Math.max(1,x2-x),bandH)}
ctx.fillStyle='#cbd5e1';ctx.fillText('ENVIRONMENT',4,bandY+23);ctx.fillText('YOUR MARKS',2,132);ctx.fillText('RECORD',10,152);ctx.fillText('QUESTIONS',1,172);ctx.fillText('PERIODIC',5,224);ctx.fillText('RANDOM',6,248);ctx.fillText('SELECTED',4,273);ctx.fillText('IMU',14,baseY-4);
// Draw only detected peaks as stems, never the dense score trace.
const top=Math.max(1,...data.imu_spikes.map(p=>p.score));
for(const p of data.imu_spikes){let x=left+axisW*p.time_s/data.duration_s,y=baseY-72*Math.min(1,p.score/top);ctx.strokeStyle='#38bdf8';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,baseY);ctx.lineTo(x,y);ctx.stroke();ctx.fillStyle='#38bdf8';ctx.beginPath();ctx.arc(x,y,3,0,Math.PI*2);ctx.fill()}
const selected=comparisonData?.methods[strategySelect.value],matched=new Set(selected?.matched_event_indices||[]);
for(const [i,t] of markedTimes.entries()){let x=left+axisW*t/data.duration_s,y=132,hit=matched.has(i);ctx.strokeStyle=hit?'#34d399':'#fb7185';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,y-7);ctx.lineTo(x,y+7);ctx.stroke();ctx.fillStyle=hit?'#34d399':'#fb7185';ctx.beginPath();ctx.arc(x,y,3.5,0,Math.PI*2);if(hit)ctx.fill();else ctx.stroke()}
const refKeys=['Recording moments','Questions to agent'],refYs=[152,172],refColors=['#2dd4bf','#fb923c'];
for(let k=0;k<refKeys.length;k++){const key=refKeys[k],set=comparisonData?.reference_sets?.[key],indices=new Set(set?.methods?.[strategySelect.value]?.matched_event_indices||[]);for(const [i,event] of (set?.events||[]).entries()){const x=left+axisW*event.start_s/data.duration_s,x2=left+axisW*event.end_s/data.duration_s,hit=indices.has(i),y=refYs[k];ctx.fillStyle=hit?'rgba(52,211,153,.8)':refColors[k]+'66';ctx.strokeStyle=hit?'#34d399':refColors[k];ctx.lineWidth=1.5;ctx.fillRect(x,y-5,Math.max(3,x2-x),10);ctx.strokeRect(x,y-5,Math.max(3,x2-x),10)}}
for(const [name,y,color] of [['Periodic (IMU-count matched)',220,'#a78bfa'],['Random example (IMU-count matched)',244,'#e2e8f0']]){const m=comparisonData?.methods[name];for(const t of (m?.trigger_times_s||[])){let x=left+axisW*t/data.duration_s;ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,y-7);ctx.lineTo(x,y+7);ctx.stroke();ctx.fillStyle=color;ctx.fillRect(x-2,y-2,4,4)}}
if(selected&&!strategySelect.value.startsWith('Periodic')&&!strategySelect.value.startsWith('Random')){const color=strategySelect.value.startsWith('IMU')?'#38bdf8':'#fbbf24';for(const t of selected.trigger_times_s){let x=left+axisW*t/data.duration_s;ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,265);ctx.lineTo(x,281);ctx.stroke();ctx.fillStyle=color;ctx.fillRect(x-2,270,4,5)}}
// A single subtle playhead tracks video playback; event markers remain localized to their lanes.
if(Number.isFinite(video.currentTime)){let x=left+axisW*video.currentTime/data.duration_s;ctx.strokeStyle='rgba(226,232,240,.65)';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x,22);ctx.lineTo(x,baseY+3);ctx.stroke()}}
function buttons(id,items,render){const el=document.querySelector(id);el.innerHTML=items.length?items.map((v,i)=>`<button data-i="${i}">${render(v)}</button>`).join(''):'<span class="small">No events selected.</span>';el.querySelectorAll('button').forEach(b=>b.onclick=()=>video.currentTime=items[+b.dataset.i].time_s)}
function renderMarks(){const el=document.querySelector('#marks');el.innerHTML=markedTimes.length?markedTimes.map((t,i)=>`<div><button data-i="${i}">${fmt(t)}</button><button class="remove" data-r="${i}" title="Remove mark">Remove</button></div>`).join(''):'<span class="small">No context changes marked yet.</span>';el.querySelectorAll('button[data-i]').forEach(b=>b.onclick=()=>video.currentTime=markedTimes[+b.dataset.i]);el.querySelectorAll('button[data-r]').forEach(b=>b.onclick=()=>saveMarks(markedTimes.filter((_,i)=>i!==+b.dataset.r)))}
function renderComparison(c){comparisonData=c;const info=document.querySelector('#comparisonInfo'),el=document.querySelector('#comparison');
info.textContent=`${c.marked_events} personally marked moments · ${c.reference_sets['Recording moments'].event_count} recording events · ${c.reference_sets['Questions to agent'].event_count} questions · ${c.reference_sets['Memory moments'].event_count} memory moments · ±${c.matching_tolerance_seconds}s margin around each reference interval. Periodic and random each use ${c.imu_trigger_count} checks; periodic interval ≈${(c.periodic_interval_seconds/60).toFixed(1)} min.`;
const order=['IMU spikes','Periodic (IMU-count matched)','Random example (IMU-count matched)'];
strategySelect.innerHTML=order.map(name=>`<option value="${name}">${name}</option>`).join('');strategySelect.onchange=draw;
const refs=['Personally marked moments','Recording moments','Questions to agent','Memory moments'];
const rows=refs.flatMap(ref=>order.map(name=>{const random=name.startsWith('Random'),m=ref==='Personally marked moments'?c.methods[name]:c.reference_sets[ref].methods[name],n=ref==='Personally marked moments'?c.marked_events:c.reference_sets[ref].event_count;const captured=random?`${m.mean_hits.toFixed(1)} ± ${m.std_hits.toFixed(1)} / ${n}`:`${m.hits} / ${n}`,recall=random?`${(m.recall*100).toFixed(1)} ± ${(m.std_recall*100).toFixed(1)}%`:`${(m.recall*100).toFixed(1)}%`;return `<tr><td>${ref}</td><td>${name}</td><td>${m.trigger_count}${random?' (100 draws)':''}</td><td>${captured}</td><td>${recall}</td></tr>`}));
el.innerHTML=`<table><thead><tr><th>Reference set</th><th>Method</th><th>Checks</th><th>Moments captured</th><th>Recall</th></tr></thead><tbody>${rows.join('')}</tbody></table><p class="small">A check captures an interval if it falls inside it or within 60 seconds before or after. Each check and each reference moment can match once. Recording targets are the 1.1 recorded events, questions are the 2.1 utterance intervals, and memory targets are the 3.1 vivid-detail intervals. Random results show mean ± SD across 100 draws; the graph shows one reproducible draw.</p>`;
draw()}
async function refreshComparison(){const r=await fetch('/comparison.json');if(!r.ok)throw Error(await r.text());renderComparison(await r.json())}
async function saveMarks(times){const status=document.querySelector('#saveStatus');status.textContent='Saving…';try{const r=await fetch('/annotations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({events:times})});const d=await r.json();if(!r.ok)throw Error(d.error||r.statusText);markedTimes=d.events;renderMarks();draw();await refreshComparison();status.textContent=`Saved ${markedTimes.length} context-change mark${markedTimes.length===1?'':'s'} to the local analysis output.`}catch(e){status.innerHTML=`<span class="error">Save failed: ${e.message}</span>`}}
fetch('/scores.json').then(r=>r.json()).then(d=>{data=d;draw();
document.querySelector('#imuinfo').textContent=`${d.imu_spikes.length} prominent peaks · top 0.5%, at least 15s apart`;
const bikeCheck=d.report.review.bike_detection_check;
document.querySelector('#bikeinfo').textContent=`Reference ${fmt(d.report.review.bike_reference.start_s)}–${fmt(d.report.review.bike_reference.end_s)} · ${bikeCheck.detected?`candidate ${fmt(bikeCheck.nearest_candidate_s)} (${bikeCheck.offset_s>0?'+':''}${bikeCheck.offset_s.toFixed(0)}s from start)`:'no candidate within 60s of start'}`;
buttons('#spikes',d.imu_spikes,e=>`${fmt(e.time_s)} · IMU change ${e.score.toFixed(2)}`);
document.querySelector('#bikejump').onclick=()=>video.currentTime=d.report.review.bike_reference.start_s;document.querySelector('#mark').onclick=()=>saveMarks([...markedTimes,Math.round(video.currentTime)]);video.addEventListener('timeupdate',draw);video.addEventListener('timeupdate',()=>{let t=video.currentTime,s=d.scene_segments.find(x=>t>=x.start_s&&t<x.end_s);document.querySelector('#where').textContent=s?'Current reference: '+s.label:''});
Promise.all([fetch('/annotations').then(r=>r.json()),fetch('/reference-annotations').then(r=>r.json())]).then(([a,refs])=>{markedTimes=a.events||[];referenceData=refs;renderMarks();draw();refreshComparison()}).catch(e=>document.querySelector('#saveStatus').textContent='Could not load annotation references: '+e);
}).catch(e=>{document.querySelector('#comparisonInfo').textContent='Could not load analysis data: '+e});
canvas.addEventListener('click',e=>{if(!data)return;const r=canvas.getBoundingClientRect(),x=(e.clientX-r.left)*canvas.width/r.width;video.currentTime=Math.max(0,Math.min(data.duration_s,(x-48)/(canvas.width-64)*data.duration_s))});window.addEventListener('resize',draw);
</script></body></html>'''
    (output_dir / "viewer.html").write_text(html, encoding="utf-8")
    (output_dir / "video_path.txt").write_text(str(video_path.resolve()), encoding="utf-8")


def _serve(output_dir: Path, video_path: Path, host: str, port: int):
    annotation_path = output_dir / "environment_transition_annotations.json"
    reference_sets = _load_annotation_reference_sets(video_path.parent / "annotations")

    def read_annotations():
        if not annotation_path.is_file():
            return {"events": []}
        return json.loads(annotation_path.read_text(encoding="utf-8"))

    def write_json(handler, status, payload):
        body = json.dumps(payload).encode("utf-8")
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = urlparse(self.path).path
            if route == "/video":
                size = video_path.stat().st_size
                start, end = 0, size - 1
                range_header = self.headers.get("Range")
                if range_header:
                    try:
                        spec = range_header.removeprefix("bytes=")
                        left, right = spec.split("-", 1)
                        start = int(left) if left else max(0, size - int(right))
                        end = int(right) + (start if not left else 0) if right else size - 1
                        end = min(end, size - 1)
                    except ValueError:
                        self.send_error(416); return
                if start > end or start >= size:
                    self.send_error(416); return
                self.send_response(206 if range_header else 200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(end - start + 1))
                if range_header:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.end_headers()
                with video_path.open("rb") as f:
                    f.seek(start); remaining = end - start + 1
                    while remaining:
                        block = f.read(min(1024 * 1024, remaining))
                        if not block: break
                        try:
                            self.wfile.write(block)
                        except BrokenPipeError:
                            # Seeking in the browser cancels the previous range request.
                            return
                        remaining -= len(block)
                return
            if route == "/annotations":
                write_json(self, 200, read_annotations())
                return
            if route == "/reference-annotations":
                write_json(self, 200, reference_sets)
                return
            if route == "/comparison.json":
                scores_path = output_dir / "scores.json"
                if not scores_path.is_file():
                    write_json(self, 404, {"error": "scores.json not found"})
                    return
                scores = json.loads(scores_path.read_text(encoding="utf-8"))
                report = scores.get("report", {})
                evaluation = report.get("evaluation", {})
                result = _manual_transition_comparison(
                    scores, read_annotations().get("events", []),
                    random_repeats=int(evaluation.get("random_repeats", 100)),
                    annotation_reference_sets=reference_sets)
                write_json(self, 200, result)
                return
            name = "viewer.html" if route in ("/", "/viewer.html") else route.lstrip("/")
            target = (output_dir / unquote(name)).resolve()
            if target.parent != output_dir.resolve() or not target.is_file():
                self.send_error(404); return
            body = target.read_bytes()
            ctype = "application/json" if target.suffix == ".json" else "text/html; charset=utf-8"
            self.send_response(200); self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

        def do_POST(self):
            if urlparse(self.path).path != "/annotations":
                write_json(self, 404, {"error": "not found"})
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
                if content_length <= 0 or content_length > 1_000_000:
                    raise ValueError("invalid request size")
                payload = json.loads(self.rfile.read(content_length))
                raw_events = payload.get("events") if isinstance(payload, dict) else None
                if not isinstance(raw_events, list) or len(raw_events) > 1000:
                    raise ValueError("events must be a list with at most 1000 timestamps")
                duration = float(json.loads((output_dir / "scores.json").read_text(
                    encoding="utf-8"))["duration_s"])
                events = []
                for value in raw_events:
                    if isinstance(value, bool) or not isinstance(value, (int, float)):
                        raise ValueError("each event timestamp must be numeric")
                    time_s = float(value)
                    if not math.isfinite(time_s) or not 0 <= time_s <= duration:
                        raise ValueError("event timestamp is outside the video duration")
                    events.append(int(round(time_s)))
                normalized = sorted(set(events))
                annotation_path.write_text(json.dumps({"events": normalized}, indent=2), encoding="utf-8")
                write_json(self, 200, {"events": normalized})
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                write_json(self, 400, {"error": str(exc)})

        def log_message(self, fmt, *args):
            if not self.path.startswith("/video"):
                print(fmt % args)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Viewer: http://{host}:{server.server_port}/  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--participant", type=Path, default=ROOT / "dataset/data/p5")
    ap.add_argument("--video", type=Path, default=None)
    ap.add_argument("--output", type=Path, default=ROOT / "outputs/p5_transition_test")
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--visual-method", choices=("dino", "pixel"), default="dino",
                    help="DINOv2 cosine distance (slower) or fast grayscale pixel difference")
    ap.add_argument("--budget", type=float, default=0.10)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--random-repeats", type=int, default=100)
    ap.add_argument("--serve", action="store_true", help="start synchronized local browser viewer")
    ap.add_argument("--serve-existing", action="store_true",
                    help="serve previously generated scores without recomputing them")
    ap.add_argument("--refresh-review", action="store_true",
                    help="rebuild the event-only viewer from cached scores and sparse DINOv2 scene samples")
    ap.add_argument("--annotations", type=Path,
                    default=Path(__file__).resolve().parent / "p5_environment_annotations.json")
    ap.add_argument("--scene-interval", type=int, default=10,
                    help="seconds between DINOv2 scene samples")
    ap.add_argument("--scene-window", type=int, default=60,
                    help="seconds on each side of a candidate environment transition")
    ap.add_argument("--scene-percentile", type=float, default=98.0)
    ap.add_argument("--scene-separation", type=int, default=180,
                    help="minimum seconds between shown environment-shift candidates")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    participant = args.participant.resolve()
    video = (args.video or participant / "concate_compressed_video.mp4").resolve()
    imu = participant / "glasses_export/imu.csv"
    world = participant / "glasses_export/world.csv"
    if args.refresh_review:
        if not video.is_file() or not args.annotations.is_file():
            raise FileNotFoundError("Video or scene annotation reference missing")
        _build_review(args.output, video, args.annotations, args.scene_interval, args.scene_window,
                      args.scene_percentile, args.scene_separation)
        return 0
    if args.serve_existing:
        if not video.is_file() or not (args.output / "scores.json").is_file():
            raise FileNotFoundError("Existing scores or video missing; run the analysis first")
        _serve(args.output.resolve(), video, args.host, args.port)
        return 0
    for path in (video, imu, world):
        if not path.is_file():
            raise FileNotFoundError(path)
    if not 0 < args.budget <= 1:
        ap.error("--budget must be in (0, 1]")
    if args.random_repeats < 1:
        ap.error("--random-repeats must be positive")
    args.output.mkdir(parents=True, exist_ok=True)

    # Probe video duration before streaming the IMU into its aligned 1-second bins.
    try:
        import av
    except ImportError as exc:
        raise RuntimeError("Video analysis requires PyAV; install requirements.txt") from exc
    container = av.open(str(video)); stream = container.streams.video[0]
    if stream.duration is not None:
        duration = float(stream.duration * stream.time_base)
    elif container.duration is not None:
        duration = float(container.duration / av.time_base)
    else:
        container.close(); raise ValueError("Unable to determine video duration")
    container.close()
    n_seconds = int(math.floor(duration))
    if n_seconds < 3:
        raise ValueError("Video is too short for adjacent-window transition analysis")

    print(f"Video duration: {duration:.1f}s; scoring {n_seconds - 1} one-second transitions")
    imu_features, alignment = _load_imu_windows(imu, world, n_seconds)
    print(f"IMU aligned coverage: {alignment['imu_video_time_start_s']:.3f}–"
          f"{alignment['imu_video_time_end_s']:.3f}s; world offset {alignment['world_alignment_offset_s']:.4f}s")
    if args.visual_method == "dino":
        embeddings, decoded_duration, device = _video_embeddings(video, n_seconds, args.batch_size)
        visual_scores = visual_change_score(embeddings)
        visual_definition = "cosine distance between adjacent 1 Hz DINOv2 ViT-S/14 embeddings"
    else:
        visual_scores, decoded_duration = _video_pixel_changes(video, n_seconds)
        device = "cpu"
        visual_definition = "mean absolute grayscale pixel difference between adjacent 1 Hz frames (64x48)"
    if abs(decoded_duration - duration) > 0.25:
        raise ValueError("Video duration changed between probe and embedding pass")
    imu_scores = imu_change_score(imu_features)
    if len(imu_scores) != len(visual_scores):
        raise RuntimeError("IMU and visual scores do not share the same transition grid")
    evaluation, visual_events, imu_triggers, periodic, random_masks = _evaluate(
        imu_scores, visual_scores, args.budget, args.seed, args.random_repeats)

    rows = []
    with (args.output / "transition_scores.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time_s", "imu_change", "visual_change", "visual_event_top_budget",
                         "imu_trigger_at_budget", "periodic_trigger"])
        for i, (iscore, vscore) in enumerate(zip(imu_scores, visual_scores), start=1):
            row = {"t_s": float(i), "imu_change": float(iscore), "visual_change": float(vscore),
                   "visual_event": bool(visual_events[i - 1]), "imu_trigger": bool(imu_triggers[i - 1]),
                   "periodic_trigger": bool(periodic[i - 1])}
            rows.append(row)
            writer.writerow([row["t_s"], row["imu_change"], row["visual_change"], int(row["visual_event"]),
                             int(row["imu_trigger"]), int(row["periodic_trigger"])])
    report = {
        "participant": participant.name, "video": str(video), "video_duration_s": duration,
        "scoring_fps": 1, "scored_transitions": len(imu_scores), "visual_method": args.visual_method,
        "embedding_model": "DINOv2 ViT-S/14" if args.visual_method == "dino" else None,
        "embedding_device": device, "imu_feature_definition": "per-second mean and std of 3-axis gyro and acceleration",
        "imu_score_definition": "RMS of robustly standardized adjacent-window feature deltas",
        "visual_score_definition": visual_definition,
        "alignment": alignment, "evaluation": evaluation,
        "random_trigger_budget_count": int(random_masks[0].sum()),
        "outputs": ["transition_scores.csv", "report.json", "viewer.html", "scores.json"],
    }
    (args.output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    _build_review(args.output, video, args.annotations, args.scene_interval, args.scene_window,
                  args.scene_percentile, args.scene_separation)
    print(f"Scores: {args.output / 'transition_scores.csv'}")
    print(f"Summary: {args.output / 'report.json'}")
    if args.serve:
        _serve(args.output.resolve(), video, args.host, args.port)
    else:
        print(f"Start viewer with: python {Path(__file__).relative_to(ROOT)} --serve --output {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
