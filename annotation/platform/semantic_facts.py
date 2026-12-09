"""Structured facts derived from human events and uncertain sensor observations."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

from . import event_files
from .contracts import FACETS, now

SCHEMA_VERSION = "1.0"
PROMPT_VERSION = "semantic-facts-v1"
RELATIONS = {"performs", "has_state", "located_at", "interacts_with", "mentions",
             "discusses", "requests", "produces_sound", "participates_in", "ends"}
FACT_STATUSES = {"pending", "verified", "rejected"}
DIMENSIONS = {
    "activity": "activity", "interaction": "activity", "object": "activity",
    "place": "place", "environment": "environment", "acoustic": "environment",
    "social": "social", "semantic_topic": "semantic_content", "temporal": "temporal",
}
ID = re.compile(r"^[a-z][a-z0-9_]{0,79}$")
OUTPUT_SCHEMA = {
    "type": "object", "properties": {"facts": {"type": "array", "items": {
        "type": "object", "properties": {
            "subject": {"type": "string"}, "relation": {"type": "string", "enum": sorted(RELATIONS)},
            "value": {"type": "string"}, "object": {"type": ["string", "null"]},
            "facet": {"type": "string", "enum": sorted(FACETS - {"unclassified"})},
            "evidence_excerpt": {"type": "string"}},
        "required": ["subject", "relation", "value", "object", "facet", "evidence_excerpt"],
        "additionalProperties": False}}},
    "required": ["facts"], "additionalProperties": False}
SYSTEM = """Convert one human-reviewed, observable event sentence into atomic contextual facts.
Use concise lowercase snake_case canonical values. Each fact must be directly supported by
the sentence and its stated evidence modality. Return separate facts for an action and its
observable result. Never infer a previous state, an unseen action, identity, intention, or
speech content from video alone. A spoken mention does not establish visual presence.
Use zero facts if the sentence does not support a concrete fact. Preserve an exact short
evidence excerpt from the sentence for every fact. Return JSON only."""


def _hash(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def source_hash(event: dict) -> str:
    return _hash({key: event.get(key) for key in
                  ("event_id", "description", "facet", "start_s", "end_s", "evidence",
                   "evidence_modality", "certainty", "status")})


def fact_path(participant: str) -> Path:
    return event_files.participant_dir(participant) / "events" / "structured_facts.json"


def empty_document(video: dict, duration_s: float) -> dict:
    return {"schema_version": SCHEMA_VERSION, "video": video, "duration_s": duration_s,
            "revision": 0, "prompt_version": PROMPT_VERSION, "model": None, "facts": []}


def load(participant: str, video: dict, duration_s: float) -> dict:
    path = fact_path(participant)
    doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty_document(video, duration_s)
    if doc["video"] != video or abs(doc["duration_s"] - duration_s) > 1:
        raise ValueError("facts belong to another video")
    validate(doc, participant, video, duration_s)
    events = {event["event_id"]: event for event in
              event_files.accepted_events(participant, video, duration_s)}
    for row in doc["facts"]:
        source = events.get(row["event_id"])
        if not source or row["source_hash"] != source_hash(source):
            row["status"] = "pending"
            row["needs_reextract"] = True
    return doc


def validate(doc: dict, participant: str, video: dict, duration_s: float) -> None:
    if doc.get("schema_version") != SCHEMA_VERSION or doc.get("video") != video:
        raise ValueError("invalid fact document")
    rows = doc.get("facts")
    if not isinstance(rows, list) or len(rows) > 50000:
        raise ValueError("invalid fact list")
    events = {event["event_id"]: event for event in
              event_files.accepted_events(participant, video, duration_s)}
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not row.get("fact_id") or row["fact_id"] in ids:
            raise ValueError("missing or duplicate fact ID")
        ids.add(row["fact_id"])
        if row.get("status") not in FACT_STATUSES:
            raise ValueError("invalid fact status")
        if row.get("facet") not in FACETS or row.get("relation") not in RELATIONS:
            raise ValueError("invalid fact facet or relation")
        if row["facet"] == "unclassified":
            raise ValueError("structured fact needs a contextual category")
        if row.get("dimension", DIMENSIONS[row["facet"]]) != DIMENSIONS[row["facet"]]:
            raise ValueError("fact dimension disagrees with facet")
        for key in ("subject", "value"):
            if not isinstance(row.get(key), str) or not ID.fullmatch(row[key]):
                raise ValueError("subject and value need canonical IDs")
        obj = row.get("object")
        if obj is not None and (not isinstance(obj, str) or not ID.fullmatch(obj)):
            raise ValueError("invalid object ID")
        if not isinstance(row.get("evidence_excerpt"), str) or not row["evidence_excerpt"].strip():
            raise ValueError("fact needs evidence excerpt")
        if row.get("origin") != "human_reference":
            raise ValueError("reference fact origin required")
        source = events.get(row.get("event_id"))
        if not source:
            continue  # Retain historical proposals if a human event is later removed.
        if (row.get("source_hash") == source_hash(source)
                and row["evidence_excerpt"].casefold() not in source["description"].casefold()):
            raise ValueError("excerpt must occur in source description")
        if (row.get("source_hash") == source_hash(source)
                and (row.get("start_s") != source["start_s"] or row.get("end_s") != source["end_s"])):
            raise ValueError("fact interval must match source event")
        if (row.get("source_hash") == source_hash(source)
                and row.get("evidence_modality") != source["evidence_modality"]):
            raise ValueError("fact evidence modality must match source event")


def save(participant: str, doc: dict, expected_revision: int, video: dict, duration_s: float) -> dict:
    path = fact_path(participant)
    with event_files.locked(path):
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"revision": 0}
        if current["revision"] != expected_revision:
            raise RuntimeError("facts changed in another tab; reload")
        validate(doc, participant, video, duration_s)
        events = {event["event_id"]: event for event in
                  event_files.accepted_events(participant, video, duration_s)}
        for row in doc["facts"]:
            if row["status"] == "verified" and (row["event_id"] not in events
                    or row["source_hash"] != source_hash(events[row["event_id"]])):
                raise ValueError("changed or removed source event needs re-extraction")
        result = {**doc, "revision": expected_revision + 1, "updated_at": now()}
        event_files.atomic_write(path, result)
        return result


def call_model(event: dict) -> tuple[list[dict], dict]:
    endpoint = os.environ["AZURE_FOUNDRY_ENDPOINT"].rstrip("/")
    deployment = os.environ["AZURE_FOUNDRY_TEXT_DEPLOYMENT"]
    key = os.environ["AZURE_FOUNDRY_API_KEY"]
    payload = {"model": deployment, "temperature": 0,
               "response_format": {"type": "json_schema", "json_schema": {
                   "name": "semantic_facts", "strict": True, "schema": OUTPUT_SCHEMA}},
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": json.dumps({
                                "description": event["description"],
                                "evidence_modality": event["evidence_modality"]}, ensure_ascii=False)}]}
    request = Request(f"{endpoint}/openai/v1/chat/completions",
                      json.dumps(payload, ensure_ascii=False).encode(),
                      {"Content-Type": "application/json", "api-key": key})
    with urlopen(request, timeout=120) as response:
        result = json.load(response)
    return json.loads(result["choices"][0]["message"]["content"])["facts"], result.get("usage", {})


def extract(participant: str, video: dict, duration_s: float, *, model_call=call_model,
            limit: int | None = None) -> dict:
    doc = load(participant, video, duration_s)
    events = event_files.accepted_events(participant, video, duration_s)
    existing = {row["event_id"]: [] for row in doc["facts"]}
    for row in doc["facts"]:
        existing[row["event_id"]].append(row)
        event = next((event for event in events if event["event_id"] == row["event_id"]), None)
        if event is None or row["source_hash"] != source_hash(event):
            row["status"] = "pending"
    added = 0
    usage = []
    for event in events:
        if limit is not None and added >= limit:
            break
        if event["certainty"] != "supported" or event.get("review_outcome", "verified") != "verified":
            continue
        old = existing.get(event["event_id"], [])
        if old and all(row["source_hash"] == source_hash(event) for row in old):
            continue
        generated, tokens = model_call(event)
        usage.append(tokens)
        for index, raw in enumerate(generated):
            row = {"fact_id": f"F-{hashlib.sha256((event['event_id'] + ':' + str(index) + ':' + source_hash(event)).encode()).hexdigest()[:20]}",
                   "event_id": event["event_id"], "source_hash": source_hash(event),
                   "origin": "human_reference", "status": "pending",
                   "subject": raw["subject"], "relation": raw["relation"],
                   "value": raw["value"], "object": raw.get("object"), "facet": raw["facet"],
                   "dimension": DIMENSIONS[raw["facet"]],
                   "evidence_excerpt": raw["evidence_excerpt"],
                   "start_s": event["start_s"], "end_s": event["end_s"],
                   "evidence_modality": event["evidence_modality"],
                   "proposal": raw}
            doc["facts"].append(row)
        added += 1
    doc["model"] = os.environ.get("AZURE_FOUNDRY_TEXT_DEPLOYMENT")
    doc["prompt_version"] = PROMPT_VERSION
    doc["usage_by_event"] = usage
    saved = save(participant, doc, doc["revision"], video, duration_s)
    return {"processed_events": added, "facts": len(saved["facts"]), "revision": saved["revision"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("participant")
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()
    base = event_files.participant_dir(args.participant)
    videos = [p for p in (base / "video").iterdir() if p.is_file()]
    if len(videos) != 1:
        raise SystemExit("expected one participant video")
    from .media import probe
    print(json.dumps(extract(args.participant, event_files.video_identity(videos[0]),
                             probe(videos[0])["duration_s"], limit=args.limit), indent=2))
