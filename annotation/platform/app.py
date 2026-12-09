"""Local API for Vidat-based annotation. Start with python -m annotation.platform.app."""
from __future__ import annotations

import json
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .contracts import now, validate_event
from .media import probe
from . import event_files, review_tracks, legacy_api, semantic_facts

ROOT = Path(os.environ.get("ANNOTATION_DATA_DIR", Path(__file__).resolve().parents[1] / "runtime"))
ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
APP = FastAPI(title="EgoIntrospect Annotation")


class LocalVideoDraft(BaseModel):
    name: str
    size: int
    last_modified: int
    duration_s: float | None = None
    annotations: list[dict] = []
    revision: int = 0


class ParticipantEventRequest(BaseModel):
    name: str
    size: int
    last_modified: int
    duration_s: float
    proposed: dict | None = None
    new: dict | None = None
    coverage: dict | None = None
    privacy: dict | None = None
    privacy_coverage: dict | None = None
    facts: dict | None = None


@APP.post("/api/video-understanding/participant-events")
def load_participant_events(body: ParticipantEventRequest):
    try:
        participant, path = event_files.find_video(body.name, body.size, body.last_modified)
        actual_duration = probe(path)["duration_s"]
        if abs(actual_duration - body.duration_s) > 1:
            raise ValueError("browser and participant video durations differ")
        identity = event_files.video_identity(path)
        return {"participant": participant,
                "proposed": event_files.load_document(participant, "proposed", identity, actual_duration),
                "new": event_files.load_document(participant, "new", identity, actual_duration),
                "coverage": review_tracks.load(participant, "coverage", identity, actual_duration),
                "privacy": review_tracks.load(participant, "privacy", identity, actual_duration),
                "privacy_coverage": review_tracks.load(participant, "privacy_coverage", identity, actual_duration)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@APP.put("/api/video-understanding/participant-events/{participant}/{kind}")
def save_participant_events(participant: str, kind: str, body: ParticipantEventRequest):
    try:
        found, path = event_files.find_video(body.name, body.size, body.last_modified)
        if found != participant:
            raise ValueError("participant and video do not match")
        actual_duration = probe(path)["duration_s"]
        if abs(actual_duration - body.duration_s) > 1:
            raise ValueError("browser and participant video durations differ")
        document = body.proposed if kind == "proposed" else body.new if kind == "new" else None
        if not document or document.get("video") != event_files.video_identity(path) or abs(document.get("duration_s", -1) - actual_duration) > 1:
            raise ValueError("invalid event document or video identity")
        saved = event_files.save_document(participant, kind, document, document["revision"])
        return {"revision": saved["revision"]}
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, str(exc))


@APP.put("/api/video-understanding/review-track/{participant}/{kind}")
def save_review_track(participant: str, kind: str, body: ParticipantEventRequest):
    try:
        found, path = event_files.find_video(body.name, body.size, body.last_modified)
        if found != participant:
            raise ValueError("participant and video do not match")
        actual_duration = probe(path)["duration_s"]
        if abs(actual_duration - body.duration_s) > 1:
            raise ValueError("browser and participant video durations differ")
        document = (body.coverage if kind == "coverage" else body.privacy if kind == "privacy"
                    else body.privacy_coverage if kind == "privacy_coverage" else None)
        if not document:
            raise ValueError("invalid review track")
        saved = review_tracks.save(participant, kind, document, document["revision"],
                                   event_files.video_identity(path), actual_duration)
        return {"revision": saved["revision"]}
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, str(exc))


@APP.post("/api/video-understanding/facts")
def load_facts(body: ParticipantEventRequest):
    try:
        participant, path = event_files.find_video(body.name, body.size, body.last_modified)
        actual_duration = probe(path)["duration_s"]
        if abs(actual_duration - body.duration_s) > 1:
            raise ValueError("video duration mismatch")
        return {"participant": participant, "facts": semantic_facts.load(
            participant, event_files.video_identity(path), actual_duration)}
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, str(exc))


@APP.put("/api/video-understanding/facts/{participant}")
def save_facts(participant: str, body: ParticipantEventRequest):
    try:
        found, path = event_files.find_video(body.name, body.size, body.last_modified)
        if found != participant or body.facts is None:
            raise ValueError("participant or fact document mismatch")
        actual_duration = probe(path)["duration_s"]
        if abs(actual_duration - body.duration_s) > 1:
            raise ValueError("video duration mismatch")
        saved = semantic_facts.save(participant, body.facts, body.facts["revision"],
                                    event_files.video_identity(path), actual_duration)
        return {"revision": saved["revision"]}
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(400, str(exc))


def draft_path(body: LocalVideoDraft) -> Path:
    if not body.name or len(body.name) > 255 or body.size < 0 or body.last_modified < 0:
        raise HTTPException(400, "invalid video identity")
    identity = json.dumps([body.name, body.size, body.last_modified], ensure_ascii=False)
    return ROOT / "video_understanding" / f"{hashlib.sha256(identity.encode()).hexdigest()}.json"


@APP.post("/api/video-understanding/draft")
def load_video_understanding_draft(body: LocalVideoDraft):
    path = draft_path(body)
    if not path.exists():
        return {"revision": 0, "annotations": []}
    return json.loads(path.read_text(encoding="utf-8"))


@APP.put("/api/video-understanding/draft")
def save_video_understanding_draft(body: LocalVideoDraft):
    path = draft_path(body)
    if len(body.annotations) > 10000:
        raise HTTPException(400, "too many annotations")
    if body.duration_s is None or body.duration_s <= 0:
        raise HTTPException(400, "invalid duration")
    for item in body.annotations:
        try:
            modality = item["evidence_modality"]
            if modality not in {"video", "audio", "both"}:
                raise ValueError("invalid evidence modality")
            evidence = [{"modality": part, "start_s": item["start_s"], "end_s": item["end_s"]}
                        for part in (["video", "audio"] if modality == "both" else [modality])]
            validate_event({"record_type": item["record_type"], "facet": item["facet"],
                            "start_s": item["start_s"], "end_s": item["end_s"],
                            "evidence": evidence}, body.duration_s)
            if not item.get("id") or not str(item.get("description", "")).strip():
                raise ValueError("missing annotation ID or description")
        except (KeyError, ValueError, TypeError) as exc:
            raise HTTPException(400, f"invalid annotation: {exc}")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"revision": 0}
    if body.revision != current["revision"]:
        raise HTTPException(409, "draft changed in another tab; reload or export before retrying")
    payload = {"schema_version": "1.0", "video_name": body.name, "duration_s": body.duration_s,
               "annotations": body.annotations, "revision": body.revision + 1, "updated_at": now()}
    with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=".draft-", suffix=".tmp",
                                     encoding="utf-8", delete=False) as temp:
        json.dump(payload, temp, ensure_ascii=False)
        temp.flush()
        os.fsync(temp.fileno())
        temp_name = temp.name
    os.replace(temp_name, path)
    return {"revision": payload["revision"]}


@APP.get("/")
def home():
    built = Path(__file__).resolve().parents[1] / "ui" / "dist" / "index.html"
    if not built.exists(): raise HTTPException(503, "Vidat UI not built; run python -m annotation.platform.app")
    return FileResponse(built)


APP.include_router(legacy_api.ROUTER)

DIST = Path(__file__).resolve().parents[1] / "ui" / "dist"
APP.mount("/assets", StaticFiles(directory=DIST / "assets", check_dir=False), name="assets")
APP.mount("/img", StaticFiles(directory=DIST / "img", check_dir=False), name="img")


def main():
    import uvicorn
    ui = Path(__file__).resolve().parents[1] / "ui"
    if not (ui / "node_modules").is_dir():
        subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=ui, check=True)
    if not (ui / "dist" / "index.html").exists():
        subprocess.run(["npm", "run", "build"], cwd=ui, check=True)
    uvicorn.run(APP, host="127.0.0.1", port=int(os.environ.get("ANNOTATION_PORT", "8766")))


if __name__ == "__main__": main()
