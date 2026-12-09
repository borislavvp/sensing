"""Derive masked temporal labels and validated counterfactual utility rows.

No sensor gain is inferred from event annotations alone.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

from . import event_files, review_tracks, semantic_facts, context_state


def eligible(event: dict) -> bool:
    return (event["status"] == "accepted" and event.get("certainty") == "supported"
            and event.get("review_outcome", "verified") == "verified")


def temporal_rows(participant: str, video: dict, duration_s: float, step_s: float = 1) -> list[dict]:
    if step_s <= 0:
        raise ValueError("step_s must be positive")
    events = event_files.accepted_events(participant, video, duration_s)
    unresolved = event_files.load_document(participant, "proposed", video, duration_s)["events"]
    coverage = review_tracks.load(participant, "coverage", video, duration_s)["intervals"]
    count = math.ceil(duration_s / step_s)
    facets = sorted(event_files.FACETS - {"unclassified"})
    positive = {facet: [[] for _ in range(count)] for facet in facets}
    ambiguous = {facet: [0] * (count + 1) for facet in facets}
    checked = {facet: [0] * (count + 1) for facet in facets}

    def overlapping_indices(start: float, end: float) -> range:
        first = max(0, min(count, int(math.floor(start / step_s))))
        last = max(first, min(count, int(math.ceil(end / step_s))))
        return range(first, last)

    for event in events:
        facet = event["facet"]
        if facet == "unclassified":
            indices = overlapping_indices(event["start_s"], event["end_s"])
            for possible in facets:
                if indices:
                    ambiguous[possible][indices.start] += 1
                    ambiguous[possible][indices.stop] -= 1
            continue
        if eligible(event):
            for index in overlapping_indices(event["start_s"], event["end_s"]):
                positive[facet][index].append(event["event_id"])
        else:
            indices = overlapping_indices(event["start_s"], event["end_s"])
            if indices:
                ambiguous[facet][indices.start] += 1
                ambiguous[facet][indices.stop] -= 1
    for event in unresolved:
        if event["status"] != "pending":
            continue
        indices = overlapping_indices(event["start_s"], event["end_s"])
        possible_facets = facets if event["facet"] == "unclassified" else [event["facet"]]
        if indices:
            for facet in possible_facets:
                ambiguous[facet][indices.start] += 1
                ambiguous[facet][indices.stop] -= 1
    for interval in coverage:
        if not interval["annotation_complete"]:
            continue
        # A covered window must lie fully inside an inspected interval.
        first = max(0, min(count, int(math.ceil(interval["start_s"] / step_s))))
        last = max(first, min(count, int(math.floor(interval["end_s"] / step_s))))
        if interval["end_s"] >= duration_s and (count - 1) * step_s >= interval["start_s"]:
            last = count
        for facet in interval["complete_facets"]:
            checked[facet][first] += 1
            checked[facet][last] -= 1
    rows = []
    active_checked = {facet: 0 for facet in facets}
    active_ambiguous = {facet: 0 for facet in facets}
    for index in range(count):
        labels = {}
        for facet in facets:
            active_checked[facet] += checked[facet][index]
            active_ambiguous[facet] += ambiguous[facet][index]
            ids = positive[facet][index]
            negative = active_checked[facet] > 0 and active_ambiguous[facet] == 0
            labels[facet] = {"target": 1 if ids else 0 if negative else None,
                             "mask": bool(ids or negative), "event_ids": ids}
        rows.append({"participant": participant, "video": video, "start_s": index * step_s,
                     "end_s": min((index + 1) * step_s, duration_s), "labels": labels})
    return rows


def utility_rows(trials: list[dict]) -> list[dict]:
    """Validate paired predictions from one pre-decision state, then compute loss delta.

    Each trial must contain history_id, time_s, action, state_hash, target_id,
    baseline and after objects with the same reference_id and numeric loss.
    """
    result = []
    for trial in trials:
        before, after = trial["baseline"], trial["after"]
        if before["reference_id"] != after["reference_id"] or before["state_hash"] != after["state_hash"]:
            raise ValueError("counterfactual branches must share reference and pre-decision state")
        if trial["state_hash"] != before["state_hash"]:
            raise ValueError("trial state hash mismatch")
        if trial["action"] not in {"camera", "audio"}:
            raise ValueError("invalid sensing action")
        if any(not isinstance(trial[key], (int, float)) or isinstance(trial[key], bool)
               or not math.isfinite(trial[key]) or trial[key] < 0 for key in ("time_s", "cost")):
            raise ValueError("invalid decision time or cost")
        if not all(isinstance(x["loss"], (int, float)) and not isinstance(x["loss"], bool)
                   and math.isfinite(x["loss"]) and x["loss"] >= 0 for x in (before, after)):
            raise ValueError("loss must be nonnegative and numeric")
        result.append({key: trial[key] for key in ("history_id", "time_s", "action", "state_hash", "target_id", "cost")}
                      | {"reference_id": before["reference_id"], "baseline_loss": before["loss"],
                         "after_loss": after["loss"], "realized_gain": before["loss"] - after["loss"],
                         "candidate_id": trial.get("candidate_id"),
                         "evaluation_s": trial.get("evaluation_s")})
    return result


def privacy_rows(participant: str, video: dict, duration_s: float) -> list[dict]:
    """Positive exposure intervals only; absence is not a reviewed negative."""
    intervals = review_tracks.load(participant, "privacy", video, duration_s)["intervals"]
    return [{"participant": participant, "video": video, **row} for row in intervals]


def privacy_target_rows(participant: str, video: dict, duration_s: float,
                        step_s: float = 1) -> list[dict]:
    if step_s <= 0:
        raise ValueError("step_s must be positive")
    exposures = review_tracks.load(participant, "privacy", video, duration_s)["intervals"]
    coverage = review_tracks.load(participant, "privacy_coverage", video, duration_s)["intervals"]
    categories = sorted(review_tracks.PRIVACY)
    count = math.ceil(duration_s / step_s)
    positive = {category: [[] for _ in range(count)] for category in categories}
    checked = {category: [0] * (count + 1) for category in categories}
    for exposure in exposures:
        first = max(0, min(count, int(math.floor(exposure["start_s"] / step_s))))
        last = max(first, min(count, int(math.ceil(exposure["end_s"] / step_s))))
        for index in range(first, last):
            positive[exposure["category"]][index].append(exposure["id"])
    for interval in coverage:
        if not interval["annotation_complete"]:
            continue
        first = max(0, min(count, int(math.ceil(interval["start_s"] / step_s))))
        last = max(first, min(count, int(math.floor(interval["end_s"] / step_s))))
        if interval["end_s"] >= duration_s and (count - 1) * step_s >= interval["start_s"]:
            last = count
        for category in interval["complete_categories"]:
            checked[category][first] += 1
            checked[category][last] -= 1
    rows = []
    active = {category: 0 for category in categories}
    for index in range(count):
        start, end = index * step_s, min((index + 1) * step_s, duration_s)
        labels = {}
        for category in categories:
            active[category] += checked[category][index]
            ids = positive[category][index]
            is_checked = active[category] > 0
            labels[category] = {"target": 1 if ids else 0 if is_checked else None,
                                "mask": bool(ids or is_checked), "interval_ids": ids}
        rows.append({"participant": participant, "video": video, "start_s": start,
                     "end_s": end, "labels": labels})
    return rows


def semantic_rows(participant: str, video: dict, duration_s: float) -> tuple[list[dict], list[dict]]:
    events = {event["event_id"]: event for event in
              event_files.accepted_events(participant, video, duration_s)}
    document = semantic_facts.load(participant, video, duration_s)
    verified = [row for row in document["facts"] if row["status"] == "verified"
                and row["event_id"] in events
                and row["source_hash"] == semantic_facts.source_hash(events[row["event_id"]])
                and eligible(events[row["event_id"]])]
    verified = [{**row, "dimension": semantic_facts.DIMENSIONS[row["facet"]]} for row in verified]
    return verified, context_state.reference_timeline(verified, events)


def export(participant: str, step_s: float, output: Path) -> dict:
    base = event_files.participant_dir(participant)
    videos = [p for p in (base / "video").iterdir() if p.is_file()]
    if len(videos) != 1:
        raise ValueError("expected exactly one participant video")
    from .media import probe
    video = event_files.video_identity(videos[0])
    duration = probe(videos[0])["duration_s"]
    rows = temporal_rows(participant, video, duration, step_s)
    source_files = [event_files.event_path(participant, kind) for kind in ("proposed", "new")]
    source_files.append(review_tracks.path_for(participant, "coverage"))
    source_files.extend(review_tracks.path_for(participant, kind)
                        for kind in ("privacy", "privacy_coverage"))
    source_files.append(semantic_facts.fact_path(participant))
    manifest = {"schema_version": "1.0", "participant": participant, "video": video,
                "duration_s": duration, "step_s": step_s, "taxonomy_version": "1.0",
                "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in source_files if p.exists()},
                "rows": len(rows)}
    output.mkdir(parents=True, exist_ok=True)
    (output / "temporal_context.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    privacy = privacy_rows(participant, video, duration)
    (output / "privacy_exposure.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in privacy), encoding="utf-8")
    manifest["privacy_rows"] = len(privacy)
    privacy_targets = privacy_target_rows(participant, video, duration, step_s)
    (output / "privacy_targets.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in privacy_targets), encoding="utf-8")
    facts, changes = semantic_rows(participant, video, duration)
    fact_document = semantic_facts.load(participant, video, duration)
    manifest["fact_extraction"] = {key: fact_document.get(key) for key in
                                   ("schema_version", "prompt_version", "model")}
    (output / "verified_facts.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in facts), encoding="utf-8")
    (output / "semantic_changes.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in changes), encoding="utf-8")
    manifest["verified_facts"] = len(facts)
    manifest["semantic_changes"] = len(changes)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("participant")
    parser.add_argument("--step-s", type=float, default=1)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trials", type=Path, help="Paired counterfactual trial JSON; writes utility labels")
    args = parser.parse_args()
    manifest = export(args.participant, args.step_s, args.output)
    if args.trials:
        trials = json.loads(args.trials.read_text(encoding="utf-8"))
        rows = utility_rows(trials)
        (args.output / "sensor_utility.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        manifest["utility_trials_sha256"] = hashlib.sha256(args.trials.read_bytes()).hexdigest()
        manifest["utility_rows"] = len(rows)
        (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
