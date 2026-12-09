"""Derive supported state changes without backdating sparse observations."""
from __future__ import annotations

from .semantic_facts import source_hash

STATE_RELATIONS = {"has_state", "located_at", "discusses", "participates_in"}


def reference_timeline(facts: list[dict], events: dict[str, dict]) -> list[dict]:
    state: dict[tuple[str, str, str | None], dict] = {}
    timeline = []
    for fact in sorted(facts, key=lambda x: (x["start_s"], x["end_s"], x["fact_id"])):
        event = events.get(fact["event_id"])
        if (fact["status"] != "verified" or not event or event["status"] != "accepted"
                or fact["source_hash"] != source_hash(event)):
            continue
        key = (fact["subject"], fact["relation"], fact.get("object"))
        previous = state.get(key)
        if fact["relation"] == "ends":
            ending = next(((active_key, active) for active_key, active in state.items()
                           if active_key[0] == fact["subject"] and active["value"] == fact["value"]), None)
            change = "ended" if ending else "introduced"
            if ending:
                previous = ending[1]
                state.pop(ending[0], None)
        elif previous is None:
            change = "introduced"
            if fact["relation"] in STATE_RELATIONS:
                state[key] = fact
        elif previous["value"] == fact["value"]:
            change = "reconfirmed"
        else:
            change = "updated"
            if fact["relation"] in STATE_RELATIONS:
                state[key] = fact
        # An action fact is an occurrence; it does not establish an earlier object state.
        if fact["relation"] not in STATE_RELATIONS and fact["relation"] != "ends":
            change = "introduced"
        timeline.append({"fact_id": fact["fact_id"], "event_id": fact["event_id"],
                         "observed_at_s": fact["start_s"], "change_type": change,
                         "previous_value": previous["value"] if previous else "unknown",
                         "new_value": fact["value"], "subject": fact["subject"],
                         "relation": fact["relation"], "object": fact.get("object"),
                         "facet": fact["facet"], "evidence_modality": fact["evidence_modality"]})
    return timeline


def ingest_observation(state: dict, observation: dict) -> dict:
    """Update an inference belief; never promote sensor output to human reference."""
    if observation.get("source") not in {"camera", "audio"} or "observation_time_s" not in observation:
        raise ValueError("observation needs source and time")
    result = dict(state)
    for fact in observation.get("facts", []):
        if not 0 <= fact.get("confidence", -1) <= 1:
            raise ValueError("observation fact needs confidence")
        key = (fact["subject"], fact["relation"], fact.get("object"))
        result[key] = {"value": fact["value"], "observed_at_s": observation["observation_time_s"],
                       "source": observation["source"], "confidence": fact["confidence"],
                       "status": "observation", "model": observation.get("model"),
                       "prompt_version": observation.get("prompt_version")}
    return result
