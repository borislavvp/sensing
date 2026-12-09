"""Causal, model-agnostic offline replay for camera/audio utility targets.

Adapters consume only observations available at or before a decision. This module
does not interpret raw video or audio; a fixed trained interpreter must be supplied.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import math
from pathlib import Path
from typing import Callable

from .training_export import utility_rows

ACTIONS = {"camera", "audio"}


def _stable_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def _check_observation(row: dict, *, decision_s: float | None = None) -> None:
    if row.get("modality") not in {"imu", "camera", "audio"}:
        raise ValueError("invalid observation modality")
    if not isinstance(row.get("available_s"), (int, float)) or not math.isfinite(row["available_s"]):
        raise ValueError("observation needs finite available_s")
    if decision_s is not None and row["available_s"] > decision_s:
        raise ValueError("future observation leaked into pre-decision history")
    if not isinstance(row.get("id"), str) or not row["id"]:
        raise ValueError("observation needs stable ID")


def build_histories(observations: list[dict], decision_s: float,
                    schedules: dict[str, list[str]]) -> dict[str, list[dict]]:
    """Select past observations by schedule; IMU is always-on.

    A schedule lists IDs of prior optional observations. The IDs must all refer
    to observations available by the decision time. Empty schedules are valid.
    """
    by_id = {}
    for row in observations:
        _check_observation(row)
        if row["id"] in by_id:
            raise ValueError("duplicate observation ID")
        by_id[row["id"]] = row
    histories = {}
    for history_id, selected in schedules.items():
        if not isinstance(history_id, str) or not history_id or len(selected) != len(set(selected)):
            raise ValueError("invalid sensing history")
        chosen = []
        for row in observations:
            if row["available_s"] > decision_s:
                continue
            if row["modality"] == "imu" or row["id"] in selected:
                chosen.append(row)
        for obs_id in selected:
            if obs_id not in by_id or by_id[obs_id]["modality"] == "imu":
                raise ValueError("schedule references unknown or always-on observation")
            _check_observation(by_id[obs_id], decision_s=decision_s)
        histories[history_id] = sorted(chosen, key=lambda x: (x["available_s"], x["id"]))
    return histories


def replay_trials(
    *,
    observations: list[dict],
    decisions: list[dict],
    schedules: dict[str, list[str]],
    predict: Callable[[list[dict], dict | None], object],
    loss: Callable[[object, dict], float],
) -> list[dict]:
    """Generate paired losses for every decision, history, and allowed action.

    predict(history, candidate) never receives the verified reference. candidate
    is None for the no-new-sensing branch. loss(prediction, reference) scores
    the result separately. Inputs are deep-copied to isolate branches.
    """
    if not callable(predict) or not callable(loss):
        raise ValueError("fixed prediction and loss adapters are required")
    trials = []
    observation_by_id = {row.get("id"): row for row in observations}
    if len(observation_by_id) != len(observations):
        raise ValueError("duplicate observation ID")
    for decision in decisions:
        time_s = decision["time_s"]
        if not isinstance(time_s, (int, float)) or not math.isfinite(time_s) or time_s < 0:
            raise ValueError("invalid decision time")
        reference = decision["reference"]
        if not isinstance(reference, dict) or not reference.get("id"):
            raise ValueError("decision requires verified reference")
        if reference.get("eligible") is not True:
            continue
        histories = build_histories(observations, time_s, schedules)
        for history_id, history in histories.items():
            state_hash = _stable_hash(history)
            reference_id = reference["id"]
            baseline_prediction = predict(copy.deepcopy(history), None)
            baseline_loss = loss(baseline_prediction, copy.deepcopy(reference))
            for action, candidate_id in decision["candidates"].items():
                if action not in ACTIONS:
                    raise ValueError("invalid action")
                candidate = observation_by_id.get(candidate_id)
                if candidate is None or candidate["modality"] != action:
                    raise ValueError("candidate observation missing or wrong modality")
                if candidate_id in {row["id"] for row in history}:
                    raise ValueError("candidate observation already present in pre-decision history")
                _check_observation(candidate)
                if candidate["available_s"] < time_s:
                    raise ValueError("candidate predates decision; include it in history instead")
                # Capture latency and horizon are defined by the decision row.
                if candidate["available_s"] > decision["evaluation_s"]:
                    raise ValueError("candidate arrives after evaluation horizon")
                action_prediction = predict(copy.deepcopy(history), copy.deepcopy(candidate))
                action_loss = loss(action_prediction, copy.deepcopy(reference))
                if not all(isinstance(x, (int, float)) and math.isfinite(x) and x >= 0
                           for x in (baseline_loss, action_loss)):
                    raise ValueError("prediction adapter must return finite nonnegative losses")
                trial = {
                    "history_id": history_id, "time_s": time_s, "action": action,
                    "state_hash": state_hash, "target_id": decision["target_id"],
                    "cost": decision["costs"][action],
                    "baseline": {"reference_id": reference_id, "state_hash": state_hash,
                                 "loss": baseline_loss},
                    "after": {"reference_id": reference_id, "state_hash": state_hash,
                              "loss": action_loss},
                    "candidate_id": candidate_id,
                    "evaluation_s": decision["evaluation_s"],
                }
                # Reuse the export contract's invariant checks.
                utility_rows([trial])
                trials.append(trial)
    return trials


def main() -> None:
    parser = argparse.ArgumentParser(description="Replay camera/audio decisions with a fixed loss adapter")
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--schedules", type=Path, required=True)
    parser.add_argument("--predict", required=True, help="Trusted import path module:function")
    parser.add_argument("--loss", required=True, help="Trusted import path module:function")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    def load_callable(spec: str) -> Callable:
        if ":" not in spec:
            parser.error("adapter paths must be module:function")
        module_name, function_name = spec.rsplit(":", 1)
        callback = getattr(importlib.import_module(module_name), function_name)
        if not callable(callback):
            parser.error(f"{spec} is not callable")
        return callback
    predict, loss = load_callable(args.predict), load_callable(args.loss)
    observations = json.loads(args.observations.read_text(encoding="utf-8"))
    decisions = json.loads(args.decisions.read_text(encoding="utf-8"))
    schedules = json.loads(args.schedules.read_text(encoding="utf-8"))
    trials = replay_trials(observations=observations, decisions=decisions,
                           schedules=schedules, predict=predict, loss=loss)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(trials, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"trials": len(trials), "output": str(args.output)}))


if __name__ == "__main__":
    main()
