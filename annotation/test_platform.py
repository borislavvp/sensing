import json
from pathlib import Path

import pytest

from annotation.platform.core import append, export_gold, latest, source_records, validate_event


def test_p5_import_preserves_source_references():
    base = Path(__file__).resolve().parents[1] / "dataset/data/p5/annotations"
    for task in ("1.1", "2.1", "3.1"):
        files = list(base.glob(f"annotations_{task}_*.json"))
        if not files: pytest.skip("P5 source files absent")
        rows = source_records(files[0], task)
        assert rows and len({r["id"] for r in rows}) == len(rows)
        assert all(r["source_sha256"] and isinstance(r["original"], dict) for r in rows)


def test_event_validation_and_gold_links(tmp_path):
    validate_event({"record_type": "atomic_event", "facet": "interaction", "start_s": 1,
                    "end_s": 2, "evidence": [{"modality": "video", "start_s": 1, "end_s": 2}]}, 10)
    with pytest.raises(ValueError):
        validate_event({"record_type": "atomic_event", "facet": "interaction", "start_s": 1,
                        "end_s": 11}, 10)
    base = tmp_path / "P5"
    append(base / "events.jsonl", {"id": "E1", "status": "verified"})
    append(base / "facts.jsonl", {"id": "F1", "status": "verified", "event_ids": ["E1"], "evidence": [{"modality": "video"}]})
    append(base / "facts.jsonl", {"id": "F2", "status": "verified", "event_ids": ["MISSING"], "evidence": [{"modality": "video"}]})
    append(base / "questions.jsonl", {"id": "Q1", "status": "verified", "gold_fact_ids": ["F1"], "accepted_answers": ["lamp"], "evidence": [{"modality": "video"}]})
    append(base / "qa_audits.jsonl", {"id": "Q1", "decision": "accept"})
    assert export_gold(tmp_path, "P5") == {"events": 1, "facts": 1, "questions": 1}


def test_local_workflow_and_lock(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import annotation.platform.app as app
    from annotation.platform import legacy_api
    monkeypatch.setattr(legacy_api, "ROOT", tmp_path)
    media = tmp_path / "pilot.mp4"
    media.write_bytes(b"fixture")
    monkeypatch.setattr(legacy_api, "probe", lambda _: {"duration_s": 100, "audio_codec": None})
    client = TestClient(app.APP)
    assert client.post("/api/sessions", json={"id": "P5", "video_path": str(media), "duration_s": 100}).status_code == 200
    event = {"id": "E1", "record_type": "atomic_event", "facet": "interaction", "start_s": 1, "end_s": 2,
             "description": "opens bottle", "evidence": [{"modality": "video", "start_s": 1, "end_s": 2}]}
    assert client.post("/api/sessions/P5/records/events", json=event).status_code == 200
    assert "reviewer_id" not in client.get("/api/sessions/P5/records/events").json()[0]
    assert client.post("/api/sessions/P5/lock-observer").status_code == 409
    assert client.post("/api/sessions/P5/inspected", json={"start_s": 0, "end_s": 100}).status_code == 200
    assert client.post("/api/sessions/P5/lock-observer").status_code == 200
    assert client.post("/api/sessions/P5/import-participant").status_code == 200


def test_nested_participant_source_citation():
    from annotation.platform.llm import _field_exists
    record = {"vivid_details": [{"vivid_detail": "打开iPad"}]}
    assert _field_exists(record, "vivid_details.0.vivid_detail")
    assert not _field_exists(record, "vivid_details.1.vivid_detail")


def test_real_media_probe_if_ffmpeg_fixture_available(tmp_path, monkeypatch):
    import shutil
    import subprocess
    from annotation.platform.media import probe
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg unavailable")
    video = tmp_path / "sample.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10",
                    "-t", "1", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)], check=True)
    info = probe(video)
    assert 0.9 <= info["duration_s"] <= 1.1
    assert info["width"] == 320
    from fastapi.testclient import TestClient
    import annotation.platform.app as app
    from annotation.platform import legacy_api
    monkeypatch.setattr(legacy_api, "ROOT", tmp_path / "runtime")
    (tmp_path / "runtime").mkdir()
    client = TestClient(app.APP)
    with video.open("rb") as source:
        uploaded = client.post("/api/upload-video", data={"session_id": "pilot"},
                               files={"video": ("sample.mp4", source, "video/mp4")})
    assert uploaded.status_code == 200, uploaded.text
    assert uploaded.json()["id"] == "pilot"
    assert client.get("/api/sessions").json()[0]["id"] == "pilot"
    assert client.get("/api/sessions/pilot/media").status_code == 200


def test_local_video_draft_recovery_and_conflict(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    import annotation.platform.app as app
    monkeypatch.setattr(app, "ROOT", tmp_path)
    client = TestClient(app.APP)
    video = {"name": "two-hour.mp4", "size": 5_000_000_000, "last_modified": 1733600000000}
    event = {"id": "e1", "record_type": "atomic_event", "facet": "activity", "start_s": 7198,
             "end_s": 7200, "description": "walks", "evidence_modality": "both"}
    assert client.post("/api/video-understanding/draft", json=video).json() == {"revision": 0, "annotations": []}
    saved = client.put("/api/video-understanding/draft", json={**video, "duration_s": 7200,
                                                                 "annotations": [event], "revision": 0})
    assert saved.status_code == 200, saved.text
    assert saved.json()["revision"] == 1
    assert client.post("/api/video-understanding/draft", json=video).json()["annotations"] == [event]
    assert client.put("/api/video-understanding/draft", json={**video, "duration_s": 7200,
                                                                "annotations": [], "revision": 0}).status_code == 409
    assert client.put("/api/video-understanding/draft", json={**video, "duration_s": 7200,
                                                                "annotations": [{**event, "end_s": 7201}], "revision": 1}).status_code == 400
    assert client.post("/api/video-understanding/draft", json={**video, "size": 1}).json()["annotations"] == []
