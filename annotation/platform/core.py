"""Append-only annotation records and source import."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


from .contracts import EVENT_TYPES, FACETS, now, validate_interval, validate_event


def append(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line.encode())
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open() as f:
        return [json.loads(line) for line in f if line.strip()]


def latest(path: Path) -> dict[str, dict]:
    result = {}
    for row in read(path):
        result[row["id"]] = row
    return result


def source_records(path: Path, task: str) -> list[dict]:
    """Keep exact source pointer and content; never rewrite source JSON."""
    raw = path.read_bytes()
    data = json.loads(raw)
    if task == "1.1":
        groups = [(key, value) for key, value in data.items() if isinstance(value, list)]
    elif task == "3.1":
        groups = [("scenes", data.get("scenes", []))]
    elif isinstance(data, list):
        groups = [("items", data)]
    else:
        groups = [(key, value) for key, value in data.items() if isinstance(value, list)]
    digest = hashlib.sha256(raw).hexdigest()
    return [{"id": f"{task}:{group}:{i}", "task": task, "group": group,
             "index": i, "source_sha256": digest, "source_path": str(path.resolve()),
             "original": item} for group, items in groups for i, item in enumerate(items)]


def export_gold(root: Path, session: str) -> dict:
    base = root / session
    events = latest(base / "events.jsonl")
    facts = latest(base / "facts.jsonl")
    questions = latest(base / "questions.jsonl")
    qa_audits = latest(base / "qa_audits.jsonl")
    salience = latest(base / "salience.jsonl")
    accepted_events = [dict(x, observer_salience=salience.get(x["id"], {}).get("rating"))
                       for x in events.values() if x.get("status") == "verified" and not x.get("deleted")]
    event_ids = {x["id"] for x in accepted_events}
    accepted_facts = []
    for x in facts.values():
        if x.get("status") != "verified" or not x.get("evidence") or not x.get("event_ids"):
            continue
        if not all(e in event_ids for e in x["event_ids"]): continue
        has_participant = bool(x.get("source_annotation_ids"))
        has_observer = bool(x["event_ids"])
        membership = "both" if has_participant and has_observer else "participant_only" if has_participant else "observer_only"
        accepted_facts.append(dict(x, source_membership=membership))
    fact_ids = {x["id"] for x in accepted_facts}
    accepted_questions = [x for x in questions.values() if x.get("status") == "verified" and
                          x.get("accepted_answers") and x.get("evidence") and x.get("gold_fact_ids") and
                          qa_audits.get(x["id"], {}).get("decision") == "accept" and
                          all(f in fact_ids for f in x.get("gold_fact_ids", []))]
    memberships = {x["id"]: x["source_membership"] for x in accepted_facts}
    accepted_questions = [dict(x, source_membership=("both" if len({memberships[f] for f in x["gold_fact_ids"]}) > 1
                                                    else memberships[x["gold_fact_ids"][0]]))
                          for x in accepted_questions]
    out = base / "gold"
    out.mkdir(exist_ok=True, mode=0o700)
    for name, rows in (("verified_events", accepted_events), ("verified_facts", accepted_facts), ("verified_qa", accepted_questions)):
        target = out / f"{name}.jsonl"
        target.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
        target.chmod(0o600)
    links = [{"fact_id": x["id"], "event_id": event_id, "source_annotation_ids": x.get("source_annotation_ids", []),
              "source_membership": x["source_membership"]} for x in accepted_facts for event_id in x["event_ids"]]
    (out / "event_links.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in links))
    (out / "event_links.jsonl").chmod(0o600)
    return {"events": len(accepted_events), "facts": len(accepted_facts), "questions": len(accepted_questions)}


