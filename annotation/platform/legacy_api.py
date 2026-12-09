"""Legacy session-based pilot API retained until its fact/QA tools are migrated."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import subprocess
from pathlib import Path

from fastapi import APIRouter, HTTPException, Header, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from .core import append, read, latest, now, validate_event, export_gold, source_records
from .media import probe, clip

ROOT = Path(os.environ.get("ANNOTATION_DATA_DIR", Path(__file__).resolve().parents[1] / "runtime"))
ROUTER = APIRouter()


class Session(BaseModel):
    id: str
    video_path: str
    duration_s: float | None = None
    participant_paths: dict[str, str] = {}
    transcript_path: str | None = None


@ROUTER.post("/api/upload-video")
async def upload_video(video: UploadFile = File(...), session_id: str = Form(...)):
    """Store uploaded media locally, validate it, then register a session."""
    if not session_id or not session_id.replace("-", "").isalnum():
        raise HTTPException(400, "session ID must be letters, numbers, or hyphens")
    if session_id in latest(ROOT / "sessions.jsonl"):
        raise HTTPException(409, "session already exists")
    suffix = Path(video.filename or "").suffix.lower()
    if suffix not in {".mp4", ".m4v", ".mov", ".mkv", ".avi", ".webm"}:
        raise HTTPException(400, "unsupported video extension")
    media_dir = ROOT / "media"
    media_dir.mkdir(exist_ok=True, mode=0o700)
    target = media_dir / f"{session_id}{suffix}"
    if target.exists(): raise HTTPException(409, "uploaded media already exists")
    import hashlib
    digest = hashlib.sha256()
    size = 0
    temp = media_dir / f".{session_id}.{secrets.token_hex(8)}.upload"
    try:
        with temp.open("xb") as out:
            while chunk := await video.read(4 * 1024 * 1024):
                size += len(chunk)
                if size > 4_000_000_000:
                    raise HTTPException(413, "video exceeds 4 GB local limit")
                digest.update(chunk)
                out.write(chunk)
        try: info = probe(temp)
        except (ValueError, subprocess.CalledProcessError, FileNotFoundError) as e:
            raise HTTPException(400, f"invalid video: {e}")
        temp.replace(target)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    participant_paths = {}
    if session_id.upper() == "P5":
        source_dir = Path(__file__).resolve().parents[2] / "dataset" / "data" / "p5" / "annotations"
        for task in ("1.1", "2.1", "3.1"):
            matches = sorted(source_dir.glob(f"annotations_{task}_*.json"))
            if len(matches) == 1: participant_paths[task] = str(matches[0])
    row = {"id": session_id, "video_path": str(target), "duration_s": info["duration_s"],
           "media_info": info, "media_sha256": digest.hexdigest(), "participant_paths": participant_paths,
           "transcript_path": None, "created_at": now()}
    append(ROOT / "sessions.jsonl", row)
    return {"id": session_id, "duration_s": info["duration_s"], "media_info": info}


class Record(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    start_s: float | None = None
    end_s: float | None = None
    record_type: str | None = None
    facet: str | None = None
    description: str | None = None
    evidence: list[dict] = []
    status: str = "pending"
    event_ids: list[str] = []
    gold_fact_ids: list[str] = []
    accepted_answers: list[str] = []
    deleted: bool = False
    extra: dict = {}


class Assignment(BaseModel):
    start_s: float
    end_s: float


class SyncCheck(BaseModel):
    at_s: float
    video_audio_aligned: bool
    note: str = ""


class ReviewTime(BaseModel):
    seconds: int
    phase: str


@ROUTER.post("/api/sessions/{sid}/review-time")
def review_time(sid: str, body: ReviewTime, authorization: str | None = Header(None)):
    user = actor(authorization); session_data(sid)
    if not 1 <= body.seconds <= 60 or body.phase not in {"observer", "salience", "participant", "adjudication", "qa"}:
        raise HTTPException(400, "invalid review time")
    append(ROOT / sid / "review_time.jsonl", {"at": now(), "seconds": body.seconds, "phase": body.phase})
    return {"saved": True}


def actor(token: str | None) -> dict:
    return {}


def allowed(user: dict, roles: set[str]):
    return None


def session_data(sid: str) -> dict:
    row = latest(ROOT / "sessions.jsonl").get(sid)
    if not row:
        raise HTTPException(404, "unknown session")
    return row


def assigned(sid: str, user: dict, start: float, end: float):
    return None


def log_access(user: dict, sid: str, action: str):
    append(ROOT / sid / "access.jsonl", {"at": now(), "action": action})


def observer_phase_complete(sid: str) -> bool:
    return bool(read(ROOT / sid / "observer_lock.jsonl"))


@ROUTER.post("/api/sessions")
def create_session(body: Session, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"admin"})
    video = Path(body.video_path).resolve()
    if not video.is_file() or not body.id.replace("-", "").isalnum():
        raise HTTPException(400, "valid local video and ID required")
    try: media_info = probe(video)
    except (ValueError, subprocess.CalledProcessError, FileNotFoundError) as e: raise HTTPException(400, f"media probe failed: {e}")
    if body.duration_s is not None and abs(media_info["duration_s"] - body.duration_s) > 1:
        raise HTTPException(400, f"duration differs from media ({media_info['duration_s']:.2f}s)")
    if body.id in latest(ROOT / "sessions.jsonl"):
        raise HTTPException(409, "session exists")
    participant_paths = dict(body.participant_paths)
    if body.id.upper() == "P5" and not participant_paths:
        source_dir = Path(__file__).resolve().parents[2] / "dataset" / "data" / "p5" / "annotations"
        for task in ("1.1", "2.1", "3.1"):
            matches = sorted(source_dir.glob(f"annotations_{task}_*.json"))
            if len(matches) == 1: participant_paths[task] = str(matches[0])
    for path in participant_paths.values():
        if not Path(path).is_file():
            raise HTTPException(400, f"missing participant file: {path}")
    if body.transcript_path and not Path(body.transcript_path).is_file():
        raise HTTPException(400, "transcript file missing")
    row = {**body.model_dump(), "participant_paths": participant_paths, "video_path": str(video), "duration_s": media_info["duration_s"],
           "media_info": media_info, "created_at": now()}
    append(ROOT / "sessions.jsonl", {**row, "id": body.id})
    log_access(user, body.id, "register_session")
    return row


@ROUTER.get("/api/sessions")
def sessions(authorization: str | None = Header(None)):
    actor(authorization)
    return [{k: v for k, v in x.items() if k not in {"video_path", "participant_paths"}} for x in latest(ROOT / "sessions.jsonl").values()]


@ROUTER.get("/api/sessions/{sid}/media")
def media(sid: str, authorization: str | None = Header(None)):
    user = actor(authorization); row = session_data(sid)
    log_access(user, sid, "media")
    return FileResponse(row["video_path"], media_type="video/mp4")


@ROUTER.get("/api/sessions/{sid}/records/{kind}")
def records(sid: str, kind: str, authorization: str | None = Header(None)):
    user = actor(authorization); session_data(sid)
    roles = {"events": {"observer", "adjudicator", "participant", "qa"},
             "facts": {"participant", "adjudicator", "qa"}, "questions": {"qa", "adjudicator"},
             "flags": {"adjudicator"}, "participant_candidates": {"participant", "adjudicator"}}
    if kind not in roles: raise HTTPException(404)
    allowed(user, roles[kind]); log_access(user, sid, f"read_{kind}")
    rows = list(latest(ROOT / sid / f"{kind}.jsonl").values())
    return rows


@ROUTER.post("/api/sessions/{sid}/records/{kind}")
def save(sid: str, kind: str, body: Record, authorization: str | None = Header(None)):
    user = actor(authorization); session = session_data(sid)
    roles = {"events": {"observer", "adjudicator"}, "facts": {"participant", "adjudicator"},
             "questions": {"qa"}, "flags": {"adjudicator"}}
    if kind not in roles: raise HTTPException(404)
    allowed(user, roles[kind])
    if kind == "events":
        try: validate_event(body.model_dump(), session["duration_s"])
        except (ValueError, KeyError) as e: raise HTTPException(400, str(e))
        if not observer_phase_complete(sid) and (body.status == "verified" or body.extra.get("salience") is not None):
            raise HTTPException(400, "lock factual pass before verification or salience")
    elif kind in {"facts", "questions"}:
        from .core import validate_interval
        try:
            validate_interval(body.start_s, body.end_s, session["duration_s"])
            for evidence in body.evidence:
                validate_interval(evidence["start_s"], evidence["end_s"], session["duration_s"])
        except (ValueError, TypeError, KeyError) as e: raise HTTPException(400, f"invalid evidence interval: {e}")
        if body.status == "verified" and not body.evidence:
            raise HTTPException(400, "verified record requires evidence")
        if kind == "facts" and body.status == "verified" and not body.event_ids:
            raise HTTPException(400, "verified fact requires linked event")
        if kind == "questions" and body.status == "verified" and (not body.gold_fact_ids or not body.accepted_answers):
            raise HTTPException(400, "verified question requires fact and answer")
    row = {**body.model_dump(), "at": now(), "revision_id": secrets.token_hex(12)}
    append(ROOT / sid / f"{kind}.jsonl", row)
    log_access(user, sid, f"write_{kind}")
    return row


@ROUTER.post("/api/sessions/{sid}/sync-checks")
def sync_check(sid: str, body: SyncCheck, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"admin", "adjudicator"}); session = session_data(sid)
    from .core import validate_interval
    try: validate_interval(body.at_s, body.at_s, session["duration_s"])
    except ValueError as e: raise HTTPException(400, str(e))
    append(ROOT / sid / "sync_checks.jsonl", {"id": secrets.token_hex(8), **body.model_dump(), "at": now()})
    return {"saved": True}


@ROUTER.get("/api/sessions/{sid}/sync-checks")
def list_sync_checks(sid: str, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"admin", "adjudicator"}); session_data(sid)
    return read(ROOT / sid / "sync_checks.jsonl")


@ROUTER.post("/api/sessions/{sid}/inspected")
def mark_inspected(sid: str, body: Assignment, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"observer"}); session_data(sid)
    if observer_phase_complete(sid):
        raise HTTPException(409, "observer pass locked")
    from .core import validate_interval
    try: validate_interval(body.start_s, body.end_s, session_data(sid)["duration_s"])
    except ValueError as e: raise HTTPException(400, str(e))
    append(ROOT / sid / "inspected.jsonl", {"start_s": body.start_s, "end_s": body.end_s, "at": now()})
    return {"saved": True}


@ROUTER.post("/api/sessions/{sid}/lock-observer")
def lock_observer(sid: str, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"observer"}); session_data(sid)
    inspected_rows = sorted(read(ROOT / sid / "inspected.jsonl"), key=lambda x: x["start_s"])
    if not inspected_rows: raise HTTPException(409, "mark an inspected range first")
    covered = inspected_rows[0]["end_s"]
    for interval in inspected_rows[1:]:
        if interval["start_s"] > covered + 0.01:
            raise HTTPException(409, "inspected ranges contain a gap")
        covered = max(covered, interval["end_s"])
    append(ROOT / sid / "observer_lock.jsonl", {"at": now()})
    return {"locked": True}


@ROUTER.post("/api/sessions/{sid}/import-participant")
def import_participant(sid: str, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"participant"})
    if not observer_phase_complete(sid):
        raise HTTPException(409, "observer phase must be locked first")
    session = session_data(sid); count = 0
    seen = latest(ROOT / sid / "participant_original_index.jsonl")
    for task, filename in session["participant_paths"].items():
        for row in source_records(Path(filename), task):
            if row["id"] not in seen:
                append(ROOT / sid / "participant_original_index.jsonl", row); count += 1
    log_access(user, sid, "import_participant")
    return {"imported": count}


@ROUTER.post("/api/sessions/{sid}/extract-participant")
def extract_participant(sid: str, authorization: str | None = Header(None)):
    from .llm import extract
    user = actor(authorization); allowed(user, {"participant"}); session_data(sid)
    if not observer_phase_complete(sid):
        raise HTTPException(409, "observer phase must be locked first")
    existing = latest(ROOT / sid / "participant_candidates.jsonl")
    count = 0
    for source in read(ROOT / sid / "participant_original_index.jsonl"):
        if source["id"] not in existing:
            append(ROOT / sid / "participant_candidates.jsonl", extract(source)); count += 1
    log_access(user, sid, "extract_participant")
    return {"extracted": count}


@ROUTER.post("/api/sessions/{sid}/audit-transcript")
def audit(sid: str, authorization: str | None = Header(None)):
    from .llm import audit_transcript
    user = actor(authorization); allowed(user, {"adjudicator"})
    session = session_data(sid)
    if not observer_phase_complete(sid):
        raise HTTPException(409, "observer pass must be locked")
    path = session.get("transcript_path")
    if not path: raise HTTPException(400, "register transcript path first")
    transcript = read(Path(path))
    events = list(latest(ROOT / sid / "events.jsonl").values())
    result = audit_transcript(events, transcript)
    existing = read(ROOT / sid / "flags.jsonl")
    for i, flag in enumerate(result["flags"]):
        append(ROOT / sid / "flags.jsonl", {**flag, "id": f"audit-{len(existing)+i+1}",
               "status": "pending", "at": now(),
               "model": result["model"]})
    log_access(user, sid, "audit_transcript")
    return {"flags": len(result["flags"]), "usage": result["usage"]}


class VideoAuditRange(BaseModel):
    start_s: float
    end_s: float


class Salience(BaseModel):
    event_id: str
    rating: int
    reasons: list[str]


class QAAudit(BaseModel):
    question_id: str
    decision: str
    answer_correct: bool
    evidence_sufficient: bool
    unambiguous: bool
    non_leaking: bool
    note: str = ""


class CandidateReview(BaseModel):
    candidate_id: str
    claim_index: int
    decision: str
    event_ids: list[str] = []
    start_s: float | None = None
    end_s: float | None = None
    modality: str | None = None
    note: str = ""


@ROUTER.post("/api/sessions/{sid}/participant-review")
def participant_review(sid: str, body: CandidateReview, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"participant", "adjudicator"}); session = session_data(sid)
    candidate = latest(ROOT / sid / "participant_candidates.jsonl").get(body.candidate_id)
    if not candidate or body.claim_index < 0 or body.claim_index >= len(candidate.get("claims", [])):
        raise HTTPException(404, "candidate claim not found")
    if body.decision not in {"verified", "partially_verified", "subjective_only", "unverifiable", "not_an_observed_event", "restricted", "rejected"}:
        raise HTTPException(400, "invalid decision")
    evidence = []
    if body.decision in {"verified", "partially_verified"}:
        from .core import validate_interval
        try: validate_interval(body.start_s, body.end_s, session["duration_s"])
        except (ValueError, TypeError) as e: raise HTTPException(400, str(e))
        if body.modality not in {"video", "audio", "transcript"} or not body.event_ids:
            raise HTTPException(400, "verified claim needs modality and linked event")
        evidence = [{"modality": body.modality, "start_s": body.start_s, "end_s": body.end_s}]
    review_id = f"{body.candidate_id}:{body.claim_index}"
    append(ROOT / sid / "participant_reviews.jsonl", {"id": review_id, **body.model_dump(),
           "at": now(), "source_sha256": candidate["source_sha256"]})
    if body.decision == "verified":
        claim = candidate["claims"][body.claim_index]
        append(ROOT / sid / "facts.jsonl", {"id": f"PF:{review_id}", "status": "pending",
               "description": claim["claim"], "category": claim["category"], "event_ids": body.event_ids,
               "source_annotation_ids": [body.candidate_id], "source_fields": claim["source_fields"],
               "evidence": evidence, "start_s": body.start_s, "end_s": body.end_s,
               "at": now()})
    log_access(user, sid, "participant_review")
    return {"saved": review_id}


@ROUTER.post("/api/sessions/{sid}/qa-audit")
def qa_audit(sid: str, body: QAAudit, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"qa"}); session_data(sid)
    question = latest(ROOT / sid / "questions.jsonl").get(body.question_id)
    if not question: raise HTTPException(404, "question not found")
    if body.decision not in {"accept", "reject", "rewrite"}:
        raise HTTPException(400, "invalid decision")
    if body.decision == "accept" and not all((body.answer_correct, body.evidence_sufficient,
                                               body.unambiguous, body.non_leaking)):
        raise HTTPException(400, "all checks must pass to accept")
    append(ROOT / sid / "qa_audits.jsonl", {"id": body.question_id, **body.model_dump(),
           "at": now()})
    log_access(user, sid, "qa_audit")
    return {"saved": True}


@ROUTER.post("/api/sessions/{sid}/salience")
def rate_salience(sid: str, body: Salience, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"observer"}); session_data(sid)
    if not observer_phase_complete(sid):
        raise HTTPException(409, "lock factual review before rating")
    event = latest(ROOT / sid / "events.jsonl").get(body.event_id)
    if not event: raise HTTPException(404, "event not found")
    valid = {"activity_change", "place_change", "object_interaction", "social_change",
             "acoustic_change", "topic_change", "distinctive_event", "other"}
    if body.rating not in range(4) or any(x not in valid for x in body.reasons):
        raise HTTPException(400, "invalid salience rating or reasons")
    append(ROOT / sid / "salience.jsonl", {"id": body.event_id, "rating": body.rating,
           "reasons": body.reasons, "at": now()})
    log_access(user, sid, "rate_salience")
    return {"saved": True}


@ROUTER.get("/api/sessions/{sid}/salience")
def list_salience(sid: str, authorization: str | None = Header(None)):
    user = actor(authorization); session_data(sid)
    allowed(user, {"observer", "adjudicator", "qa"})
    rows = list(latest(ROOT / sid / "salience.jsonl").values())
    return rows


@ROUTER.post("/api/sessions/{sid}/audit-video")
def audit_video(sid: str, body: VideoAuditRange, authorization: str | None = Header(None)):
    from .llm import analyze_video_clip, video_review_flags
    from .core import validate_interval
    user = actor(authorization); allowed(user, {"adjudicator"}); session = session_data(sid)
    if not observer_phase_complete(sid):
        raise HTTPException(409, "observer pass must be locked")
    try: validate_interval(body.start_s, body.end_s, session["duration_s"])
    except ValueError as e: raise HTTPException(400, str(e))
    events = [x for x in latest(ROOT / sid / "events.jsonl").values()
              if x.get("start_s") is not None and x["start_s"] <= body.end_s and x["end_s"] >= body.start_s]
    with tempfile.TemporaryDirectory(prefix="annotation-audit-") as temp:
        path = Path(temp) / "clip.mp4"
        try: clip(Path(session["video_path"]), body.start_s, body.end_s, path)
        except (ValueError, subprocess.CalledProcessError) as e: raise HTTPException(400, f"clip failed: {e}")
        analysis = analyze_video_clip(path)
    result = video_review_flags(events, analysis, body.start_s, body.end_s)
    existing = read(ROOT / sid / "flags.jsonl")
    for i, flag in enumerate(result["flags"]):
        append(ROOT / sid / "flags.jsonl", {**flag, "id": f"video-audit-{len(existing)+i+1}",
               "status": "pending", "at": now(),
               "model": result["model"], "source": "video", "clip_start_s": body.start_s,
               "clip_end_s": body.end_s})
    log_access(user, sid, "audit_video")
    return {"flags": len(result["flags"]), "usage": result["usage"]}


@ROUTER.post("/api/sessions/{sid}/export")
def export(sid: str, authorization: str | None = Header(None)):
    user = actor(authorization); allowed(user, {"adjudicator", "qa"}); session = session_data(sid)
    if not observer_phase_complete(sid): raise HTTPException(409, "observer phase incomplete")
    if session.get("media_info", {}).get("audio_codec"):
        checks = read(ROOT / sid / "sync_checks.jsonl")
        if len(checks) < 3 or not all(x["video_audio_aligned"] for x in checks):
            raise HTTPException(409, "three aligned audio/video sync checks required")
    result = export_gold(ROOT, sid); log_access(user, sid, "export")
    return result


