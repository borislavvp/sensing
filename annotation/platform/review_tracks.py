"""Versioned reviewed coverage and restricted privacy interval files."""
from __future__ import annotations

import json
from pathlib import Path

from .contracts import FACETS, now, validate_interval
from .event_files import atomic_write, locked, participant_dir

TRACKS = {"coverage": "review_coverage.json", "privacy": "privacy_events.json",
          "privacy_coverage": "privacy_coverage.json"}
PRIVACY = {"face_visible", "screen_content", "readable_text", "private_speech",
           "restricted_location"}
MODALITIES = {"video", "audio", "transcript"}


def path_for(participant: str, kind: str) -> Path:
    if kind not in TRACKS:
        raise ValueError("invalid track")
    return participant_dir(participant) / "events" / TRACKS[kind]


def load(participant: str, kind: str, video: dict, duration_s: float) -> dict:
    path = path_for(participant, kind)
    document = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "schema_version": "1.0", "kind": kind, "video": video, "duration_s": duration_s,
        "revision": 0, "intervals": []}
    if document["video"] != video or abs(document["duration_s"] - duration_s) > 1:
        raise ValueError("review track belongs to another video")
    validate(document, kind, duration_s)
    return document


def validate(document: dict, kind: str, duration_s: float) -> None:
    if kind not in TRACKS or document.get("kind") != kind or document.get("schema_version") != "1.0":
        raise ValueError("invalid review track")
    rows = document.get("intervals")
    if not isinstance(rows, list) or len(rows) > 10000:
        raise ValueError("invalid intervals")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"] or row["id"] in ids:
            raise ValueError("missing or duplicate interval ID")
        ids.add(row["id"])
        validate_interval(row.get("start_s"), row.get("end_s"), duration_s)
        if kind in {"coverage", "privacy_coverage"}:
            mods = row.get("reviewed_modalities")
            facets = row.get("complete_facets" if kind == "coverage" else "complete_categories")
            allowed = FACETS if kind == "coverage" else PRIVACY
            if (not isinstance(mods, list) or not mods or len(mods) != len(set(mods))
                    or not set(mods).issubset(MODALITIES)
                    or not isinstance(facets, list) or not facets or len(facets) != len(set(facets))
                    or not set(facets).issubset(allowed)
                    or not isinstance(row.get("annotation_complete"), bool)):
                raise ValueError("invalid coverage fields")
            if kind == "coverage" and "semantic_topic" in facets:
                if "audio" not in mods and not ("transcript" in mods and row.get("transcript_verified") is True):
                    raise ValueError("topic coverage requires audio or verified transcript")
            if kind == "coverage" and ({"place", "object", "interaction"} & set(facets)) and "video" not in mods:
                raise ValueError("visual coverage requires video")
            if kind == "privacy_coverage":
                if (set(facets) - {"private_speech"}) and "video" not in mods:
                    raise ValueError("visual privacy coverage requires video")
                if "private_speech" in facets and "audio" not in mods:
                    raise ValueError("private speech coverage requires audio")
        else:
            if row.get("category") not in PRIVACY or row.get("evidence_modality") not in {"video", "audio", "both"}:
                raise ValueError("invalid privacy category or evidence")
            if row.get("category") == "private_speech" and row["evidence_modality"] == "video":
                raise ValueError("private speech requires audio evidence")
            if row.get("region") is not None and not isinstance(row["region"], str):
                raise ValueError("invalid region reference")


def save(participant: str, kind: str, document: dict, expected_revision: int, video: dict, duration_s: float) -> dict:
    path = path_for(participant, kind)
    with locked(path):
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"revision": 0}
        if current["revision"] != expected_revision:
            raise RuntimeError("review track changed in another tab; reload")
        if document.get("video") != video or abs(document.get("duration_s", -1) - duration_s) > 1:
            raise ValueError("review track has different video identity or duration")
        validate(document, kind, duration_s)
        result = {**document, "revision": expected_revision + 1, "updated_at": now()}
        atomic_write(path, result)
        return result
