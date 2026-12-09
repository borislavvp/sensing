import json

import pytest
from fastapi.testclient import TestClient

from annotation.platform import event_files, propose_events
import annotation.platform.app as app


def participant_fixture(tmp_path, monkeypatch, video_duration=125):
    monkeypatch.setattr(event_files, "DATA_ROOT", tmp_path)
    base = tmp_path / "ExamplePerson"
    for folder in ("video", "transcripts", "annotations", "events"):
        (base / folder).mkdir(parents=True)
    (base / "participant.json").write_text(json.dumps({"participant_name": "Example Person", "participant_code": "P1"}))
    video = base / "video" / "session.mp4"
    video.write_bytes(b"synthetic video identity")
    monkeypatch.setattr(propose_events, "probe", lambda _: {"duration_s": video_duration})
    monkeypatch.setattr(app, "probe", lambda _: {"duration_s": video_duration})
    chunks = [{"offset_s": 0, "words": [{"text": "book", "start": 2, "end": 2.5},
                                           {"text": "recommendation", "start": 2.5, "end": 3}]},
              {"offset_s": 60000, "words": [{"text": "travel", "start": 60001, "end": 60002}]}]
    (base / "transcripts" / "transcribed_60s_all_transcripts.json").write_text(json.dumps(chunks))
    (base / "transcripts" / "transcribed_60s_all_commands.json").write_text("[]")
    return base, video


def test_p3_transcript_normalization_uses_video_seconds():
    from pathlib import Path
    path = Path(__file__).parent / "data" / "BorislavPavlov" / "transcripts" / "transcribed_60s_all_transcripts.json"
    words = propose_events.normalize_transcript(path)
    assert words[0]["start_s"] == pytest.approx(0.199)
    assert any(w["start_s"] == pytest.approx(60) for w in words)
    assert 11460 <= words[-1]["end_s"] < 11470


def test_generation_and_review_preserve_decisions(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    report = propose_events.generate(base, validate_only=True)
    assert report["word_count"] == 3 and report["transcript_end_s"] == 62
    assert not (base / "events" / "proposed_events.json").exists()
    output = {"record_type": "topic_interval", "facet": "semantic_topic", "subtype": "recommendation",
              "description": "Book recommendation is discussed", "start_word_id": "w0:0",
              "end_word_id": "w0:1", "source_word_ids": ["w0:0", "w0:1"]}
    def model(window):
        return ([output] if any(w["id"] == "w0:0" for w in window["words"]) else []), {"total_tokens": 10}
    propose_events.generate(base, model_call=model)
    identity = event_files.video_identity(video)
    doc = event_files.load_document(base.name, "proposed", identity, 125)
    assert len(doc["events"]) == 1
    event = doc["events"][0]
    assert (event["start_s"], event["end_s"], event["status"]) == (2, 3, "pending")
    event["status"] = "accepted"
    event["certainty"] = "supported"
    event["description"] = "A book recommendation is discussed"
    event["evidence_modality"] = "audio"
    event["evidence"] = [{"modality": "audio", "start_s": 2, "end_s": 3}]
    event_files.save_document(base.name, "proposed", doc, doc["revision"])
    propose_events.generate(base, model_call=model)
    after = event_files.load_document(base.name, "proposed", identity, 125)
    assert len(after["events"]) == 1
    assert after["events"][0]["status"] == "accepted"
    assert after["events"][0]["description"] == "A book recommendation is discussed"
    manual = event_files.load_document(base.name, "new", identity, 125)
    manual["events"] = [{"event_id": "H-1", "origin": "human", "status": "accepted", "certainty": "supported", "taxonomy_version": "1.0", "record_type": "atomic_event",
                         "facet": "activity", "description": "walks", "start_s": 5, "end_s": 6,
                         "evidence_modality": "video", "evidence": [{"modality": "video", "start_s": 5, "end_s": 6}]}]
    event_files.save_document(base.name, "new", manual, 0)
    assert [x["event_id"] for x in event_files.accepted_events(base.name, identity, 125)] == [event["event_id"], "H-1"]


def test_video_mismatch_and_bad_model_citation(tmp_path, monkeypatch):
    base, _ = participant_fixture(tmp_path, monkeypatch, video_duration=60)
    with pytest.raises(ValueError, match="beyond video duration"):
        propose_events.generate(base, validate_only=True)
    window = {"words": [{"id": "w0:0", "text": "hello", "start_s": 1, "end_s": 2}], "leads": []}
    with pytest.raises(ValueError, match="missing word citations"):
        propose_events.proposal_from_output({"source_word_ids": ["made-up"], "start_word_id": "w0:0",
                                             "end_word_id": "w0:0"}, window, "transcript.json", 10)


def test_participant_file_api_and_revision(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    client = TestClient(app.APP)
    body = {**identity, "duration_s": 125}
    loaded = client.post("/api/video-understanding/participant-events", json=body)
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["participant"] == base.name
    doc = loaded.json()["new"]
    doc["events"] = [{"event_id": "H-1", "origin": "human", "status": "accepted", "certainty": "supported", "taxonomy_version": "1.0", "record_type": "atomic_event",
                      "facet": "activity", "description": "walks", "start_s": 1, "end_s": 2,
                      "evidence_modality": "video", "evidence": [{"modality": "video", "start_s": 1, "end_s": 2}]}]
    assert client.put(f"/api/video-understanding/participant-events/{base.name}/new", json={**body, "new": doc}).json()["revision"] == 1
    assert client.put(f"/api/video-understanding/participant-events/{base.name}/new", json={**body, "new": doc}).status_code == 409
    assert client.post("/api/video-understanding/participant-events", json={**body, "size": 1}).status_code == 400
