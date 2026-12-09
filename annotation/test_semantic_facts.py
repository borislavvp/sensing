import json

import pytest
from fastapi.testclient import TestClient

from annotation.platform import context_state, event_files, observation_interpreter, semantic_facts, training_export
from annotation.test_event_generation import participant_fixture
import annotation.platform.app as app


def prepared(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    doc = event_files.load_document(base.name, "new", identity, 125)
    doc["events"] = [{"event_id": "H-1", "origin": "human", "status": "accepted",
                      "certainty": "supported", "taxonomy_version": "1.0",
                      "record_type": "atomic_event", "facet": "interaction",
                      "description": "Participant opens a nail polish bottle.",
                      "start_s": 2, "end_s": 3, "evidence_modality": "video",
                      "evidence": [{"modality": "video", "start_s": 2, "end_s": 3}]}]
    event_files.save_document(base.name, "new", doc, 0)
    return base, identity


def proposed(event):
    return ([{"subject": "camera_wearer", "relation": "performs", "value": "open",
              "object": "nail_polish_bottle", "facet": "interaction",
              "evidence_excerpt": "opens a nail polish bottle"},
             {"subject": "nail_polish_bottle", "relation": "has_state", "value": "open",
              "object": None, "facet": "object",
              "evidence_excerpt": "opens a nail polish bottle"}], {"total_tokens": 7})


def test_extraction_review_rerun_and_timeline(tmp_path, monkeypatch):
    base, identity = prepared(tmp_path, monkeypatch)
    assert semantic_facts.extract(base.name, identity, 125, model_call=proposed, limit=30)["facts"] == 2
    assert semantic_facts.extract(base.name, identity, 125, model_call=proposed, limit=30)["facts"] == 2
    doc = semantic_facts.load(base.name, identity, 125)
    assert all(row["status"] == "pending" for row in doc["facts"])
    for row in doc["facts"]:
        row["status"] = "verified"
    semantic_facts.save(base.name, doc, doc["revision"], identity, 125)
    facts, changes = training_export.semantic_rows(base.name, identity, 125)
    assert len(facts) == 2
    assert all(row["previous_value"] == "unknown" for row in changes)
    assert all(row["change_type"] == "introduced" for row in changes)


def test_changed_event_masks_old_facts(tmp_path, monkeypatch):
    base, identity = prepared(tmp_path, monkeypatch)
    semantic_facts.extract(base.name, identity, 125, model_call=proposed)
    fact_doc = semantic_facts.load(base.name, identity, 125)
    fact_doc["facts"][0]["status"] = "verified"
    semantic_facts.save(base.name, fact_doc, fact_doc["revision"], identity, 125)
    event_doc = event_files.load_document(base.name, "new", identity, 125)
    event_doc["events"][0]["description"] = "Participant handles a nail polish bottle."
    event_files.save_document(base.name, "new", event_doc, event_doc["revision"])
    assert training_export.semantic_rows(base.name, identity, 125) == ([], [])
    with pytest.raises(ValueError, match="re-extraction"):
        semantic_facts.save(base.name, fact_doc, fact_doc["revision"] + 1, identity, 125)


def test_fact_api_and_observation_provenance(tmp_path, monkeypatch):
    base, identity = prepared(tmp_path, monkeypatch)
    client = TestClient(app.APP)
    loaded = client.post("/api/video-understanding/facts", json={**identity, "duration_s": 125})
    assert loaded.status_code == 200
    state = context_state.ingest_observation({}, {
        "observation_time_s": 5, "source": "camera", "model": "example",
        "facts": [{"subject": "nail_polish_bottle", "relation": "has_state", "value": "open",
                   "confidence": 0.8}]})
    assert next(iter(state.values()))["status"] == "observation"


def test_observation_contract_keeps_sensor_uncertainty():
    raw = {"facts": [{"subject": "nail_polish_bottle", "relation": "has_state",
                      "value": "open", "object": None, "facet": "object",
                      "evidence_excerpt": "open bottle", "confidence": 0.7}]}
    observation = observation_interpreter.normalize(raw, source="camera", time_s=5, model="vlm-v1")
    assert observation["facts"][0]["confidence"] == 0.7
    assert observation["source"] == "camera"
    with pytest.raises(ValueError):
        observation_interpreter.normalize({**raw, "facts": [{**raw["facts"][0], "confidence": 1.2}]},
                                          source="camera", time_s=5, model="vlm-v1")
