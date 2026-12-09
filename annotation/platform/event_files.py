"""Versioned participant event files. Source media and annotations remain read-only."""
from __future__ import annotations

import json
import fcntl
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .contracts import FACETS, validate_event, now

DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
KINDS = {"proposed": "proposed_events.json", "new": "new_events.json"}
STATUSES = {"proposed": {"pending", "accepted", "rejected"}, "new": {"accepted"}}
CHANGES = {"start", "end", "transition", "update", "none"}
LABEL_KEYS = {
    "unclassified": set(),
    "activity": {"activity", "actor"}, "place": {"place"}, "object": {"object", "visibility"},
    "interaction": {"action", "actor", "target_object", "object_state_before", "object_state_after"},
    "environment": {"condition"}, "social": {"role", "exchange"},
    "acoustic": {"sound"}, "semantic_topic": {"topic", "speech_act"},
    "temporal": {"transition"},
}
LABEL_ID = re.compile(r"^[a-z][a-z0-9_]{0,79}$")


def participant_dir(name: str) -> Path:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,79}", name):
        raise ValueError("invalid participant folder name")
    base = DATA_ROOT / name
    if not (base / "participant.json").is_file():
        raise ValueError("unknown participant")
    return base


def video_identity(path: Path) -> dict:
    stat = path.stat()
    return {"name": path.name, "size": stat.st_size, "last_modified": int(stat.st_mtime * 1000)}


def find_video(name: str, size: int, last_modified: int) -> tuple[str, Path]:
    for base in sorted(DATA_ROOT.iterdir()) if DATA_ROOT.exists() else []:
        if not base.is_dir() or not (base / "participant.json").is_file():
            continue
        path = base / "video" / name
        if path.is_file():
            identity = video_identity(path)
            if identity["size"] == size and abs(identity["last_modified"] - last_modified) <= 1000:
                return base.name, path
    raise ValueError("video must be opened from a participant's video folder")


def event_path(participant: str, kind: str) -> Path:
    if kind not in KINDS:
        raise ValueError("invalid event file kind")
    return participant_dir(participant) / "events" / KINDS[kind]


def empty_document(participant: str, video: dict, duration_s: float, kind: str) -> dict:
    metadata = json.loads((participant_dir(participant) / "participant.json").read_text(encoding="utf-8"))
    return {"schema_version": "1.0", "participant_name": metadata["participant_name"],
            "participant_code": metadata.get("participant_code"), "video": video,
            "duration_s": duration_s, "kind": kind, "revision": 0, "events": []}


def load_document(participant: str, kind: str, video: dict, duration_s: float) -> dict:
    path = event_path(participant, kind)
    document = json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty_document(participant, video, duration_s, kind)
    if any(document["video"].get(key) != video[key] for key in ("name", "size", "last_modified")):
        raise ValueError(f"{kind} events belong to another video")
    if abs(document["duration_s"] - duration_s) > 1:
        raise ValueError(f"{kind} events have a different video duration")
    return document


def validate_document(document: dict, kind: str, duration_s: float) -> None:
    if not isinstance(document.get("events"), list) or len(document["events"]) > 10000:
        raise ValueError("invalid event list")
    ids = set()
    for item in document["events"]:
        if not isinstance(item, dict) or item.get("status") not in STATUSES[kind]:
            raise ValueError("invalid event status")
        if item.get("origin") != ("llm" if kind == "proposed" else "human"):
            raise ValueError("invalid event origin")
        if item.get("taxonomy_version") != "1.0":
            raise ValueError("invalid taxonomy version")
        if item.get("certainty") not in {"pending", "supported", "uncertain", "unknown", "restricted"}:
            raise ValueError("invalid certainty")
        if item["status"] == "accepted" and item["certainty"] == "pending":
            raise ValueError("accepted event needs reviewed certainty")
        if item["status"] == "accepted" and item.get("evidence_modality") == "transcript":
            raise ValueError("accepted event needs recording evidence")
        event_id = item.get("event_id")
        if not isinstance(event_id, str) or not event_id or event_id in ids:
            raise ValueError("missing or duplicate event ID")
        ids.add(event_id)
        if not str(item.get("description", "")).strip():
            raise ValueError("empty event description")
        if item.get("evidence_modality") not in {"video", "audio", "both", "transcript"}:
            raise ValueError("invalid evidence modality")
        evidence = item.get("evidence", [])
        if not isinstance(evidence, list) or not evidence:
            raise ValueError("event requires evidence")
        validate_event({"record_type": item.get("record_type"), "facet": item.get("facet"),
                        "start_s": item.get("start_s"), "end_s": item.get("end_s"),
                        "evidence": evidence}, duration_s)
        if kind == "proposed" and (not item.get("source_refs") or not item.get("proposal")):
            raise ValueError("model event requires sources and original proposal")
        labels = item.get("labels", {})
        if not isinstance(labels, dict) or not set(labels).issubset(LABEL_KEYS[item["facet"]]):
            raise ValueError("invalid facet-specific labels")
        if any(not isinstance(value, str) or not LABEL_ID.fullmatch(value) for value in labels.values()):
            raise ValueError("labels must use canonical snake_case IDs")
        if item.get("change_type", "none") not in CHANGES:
            raise ValueError("invalid change type")
        changed = item.get("changed_facets", [])
        if not isinstance(changed, list) or len(changed) != len(set(changed)) or not set(changed).issubset(FACETS):
            raise ValueError("invalid changed facets")
        if item.get("change_type", "none") == "none" and changed:
            raise ValueError("none change cannot list changed facets")
        if "new_information" in item and not isinstance(item["new_information"], bool):
            raise ValueError("new_information must be boolean")
        if item.get("review_outcome", "verified") not in {"verified", "qualified", "excluded"}:
            raise ValueError("invalid review outcome")
    local = {item["event_id"]: item for item in document["events"]}
    for item in document["events"]:
        parent = item.get("parent_event_id")
        related = item.get("related_event_ids", [])
        if not isinstance(related, list) or len(related) != len(set(related)) or item["event_id"] in related:
            raise ValueError("invalid related event IDs")
        if parent is not None:
            if not isinstance(parent, str) or parent == item["event_id"]:
                raise ValueError("invalid parent event ID")
            if parent in local:
                ancestor = local[parent]
                if ancestor["record_type"] != "context_interval" or not (
                    ancestor["start_s"] <= item["start_s"] and item["end_s"] <= ancestor["end_s"]):
                    raise ValueError("child must fit inside a context interval")
        if any(not isinstance(ref, str) or not ref for ref in related):
            raise ValueError("invalid related event ID")


def validate_links(document: dict, sibling: dict) -> None:
    items = document["events"] + sibling["events"]
    by_id = {item["event_id"]: item for item in items}
    if len(by_id) != len(items):
        raise ValueError("duplicate event ID across files")
    for item in items:
        parent_id = item.get("parent_event_id")
        if parent_id:
            parent = by_id.get(parent_id)
            if not parent or parent_id == item["event_id"] or parent["record_type"] != "context_interval" or not (
                parent["start_s"] <= item["start_s"] and item["end_s"] <= parent["end_s"]):
                raise ValueError("parent must be a containing context interval in this recording")
        if any(ref not in by_id for ref in item.get("related_event_ids", [])):
            raise ValueError("related event must exist in this recording")
        seen = {item["event_id"]}
        ancestor = parent_id
        while ancestor:
            if ancestor in seen:
                raise ValueError("parent links cannot form a cycle")
            seen.add(ancestor)
            ancestor = by_id[ancestor].get("parent_event_id")


def atomic_write(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=".events-", suffix=".tmp",
                                     encoding="utf-8", delete=False) as temp:
        json.dump(document, temp, ensure_ascii=False, indent=2, allow_nan=False)
        temp.write("\n")
        temp.flush()
        os.fsync(temp.fileno())
        temp_name = temp.name
    os.replace(temp_name, path)
    path.chmod(0o600)


@contextmanager
def locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(str(path) + ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def save_document(participant: str, kind: str, document: dict, expected_revision: int) -> dict:
    path = event_path(participant, kind)
    with locked(path):
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"revision": 0, "events": []}
        if current["revision"] != expected_revision:
            raise RuntimeError("events changed in another tab or process; reload before saving")
        if kind == "proposed":
            old = {x["event_id"]: x for x in current["events"]}
            if not set(old).issubset({x.get("event_id") for x in document["events"]}):
                raise ValueError("model proposals must be accepted or rejected, not deleted")
            for item in document["events"]:
                if item["event_id"] in old and item.get("proposal") != old[item["event_id"]].get("proposal"):
                    raise ValueError("original model proposal cannot be changed")
        validate_document(document, kind, document["duration_s"])
        sibling_kind = "new" if kind == "proposed" else "proposed"
        sibling_path = event_path(participant, sibling_kind)
        sibling = json.loads(sibling_path.read_text(encoding="utf-8")) if sibling_path.exists() else {"events": []}
        validate_links(document, sibling)
        result = {**document, "revision": expected_revision + 1, "updated_at": now()}
        atomic_write(path, result)
        return result


def accepted_events(participant: str, video: dict, duration_s: float) -> list[dict]:
    """Training view: only human-accepted records, with original provenance intact."""
    proposed = load_document(participant, "proposed", video, duration_s)["events"]
    manual = load_document(participant, "new", video, duration_s)["events"]
    return sorted((item for item in proposed + manual if item["status"] == "accepted"),
                  key=lambda item: (item["start_s"], item["event_id"]))
