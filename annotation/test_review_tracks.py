import pytest

from annotation.platform import counterfactual_replay, event_files, review_tracks, training_export
from annotation.test_event_generation import participant_fixture
from fastapi.testclient import TestClient
import annotation.platform.app as app


def test_coverage_masks_negatives_and_uncertain_events(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    doc = event_files.load_document(base.name, "new", identity, 125)
    doc["events"] = [
        {"event_id": "H-1", "origin": "human", "status": "accepted", "certainty": "supported",
         "taxonomy_version": "1.0", "record_type": "atomic_event", "facet": "interaction",
         "description": "Opens a bottle", "start_s": 2, "end_s": 3,
         "evidence_modality": "video", "evidence": [{"modality": "video", "start_s": 2, "end_s": 3}],
         "labels": {"action": "open", "target_object": "nail_polish_bottle"}},
        {"event_id": "H-2", "origin": "human", "status": "accepted", "certainty": "uncertain",
         "taxonomy_version": "1.0", "record_type": "atomic_event", "facet": "interaction",
         "description": "Possibly touches bottle", "start_s": 4, "end_s": 5,
         "evidence_modality": "video", "evidence": [{"modality": "video", "start_s": 4, "end_s": 5}]},
    ]
    event_files.save_document(base.name, "new", doc, 0)
    coverage = review_tracks.load(base.name, "coverage", identity, 125)
    coverage["intervals"] = [{"id": "C-1", "start_s": 0, "end_s": 6,
                              "reviewed_modalities": ["video"], "complete_facets": ["interaction"],
                              "annotation_complete": True}]
    review_tracks.save(base.name, "coverage", coverage, 0, identity, 125)
    rows = training_export.temporal_rows(base.name, identity, 125)
    assert rows[2]["labels"]["interaction"]["target"] == 1
    assert rows[3]["labels"]["interaction"]["target"] == 0
    assert rows[4]["labels"]["interaction"]["target"] is None
    assert rows[8]["labels"]["interaction"]["target"] is None
    assert rows[2]["labels"]["semantic_topic"]["target"] is None


def test_coverage_requires_suitable_modality_and_revision(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    doc = review_tracks.load(base.name, "coverage", identity, 125)
    doc["intervals"] = [{"id": "C-1", "start_s": 0, "end_s": 10,
                         "reviewed_modalities": ["video"], "complete_facets": ["semantic_topic"],
                         "annotation_complete": True}]
    with pytest.raises(ValueError, match="topic coverage"):
        review_tracks.save(base.name, "coverage", doc, 0, identity, 125)
    doc["intervals"][0]["reviewed_modalities"] = ["transcript"]
    with pytest.raises(ValueError, match="verified transcript"):
        review_tracks.save(base.name, "coverage", doc, 0, identity, 125)
    doc["intervals"][0]["transcript_verified"] = True
    review_tracks.save(base.name, "coverage", doc, 0, identity, 125)
    with pytest.raises(RuntimeError, match="another tab"):
        review_tracks.save(base.name, "coverage", doc, 0, identity, 125)


def test_unclassified_human_event_does_not_create_false_facet_targets(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    doc = event_files.load_document(base.name, "new", identity, 125)
    doc["events"] = [{"event_id": "H-1", "origin": "human", "status": "accepted",
                      "certainty": "supported", "taxonomy_version": "1.0",
                      "record_type": "atomic_event", "facet": "unclassified",
                      "description": "Opens a bottle", "start_s": 2, "end_s": 3,
                      "evidence_modality": "video",
                      "evidence": [{"modality": "video", "start_s": 2, "end_s": 3}]}]
    event_files.save_document(base.name, "new", doc, 0)
    coverage = review_tracks.load(base.name, "coverage", identity, 125)
    coverage["intervals"] = [{"id": "C-1", "start_s": 0, "end_s": 6,
                              "reviewed_modalities": ["video"],
                              "complete_facets": ["activity", "interaction"],
                              "annotation_complete": True}]
    review_tracks.save(base.name, "coverage", coverage, 0, identity, 125)
    rows = training_export.temporal_rows(base.name, identity, 125)
    assert rows[2]["labels"]["activity"]["target"] is None
    assert rows[2]["labels"]["interaction"]["target"] is None
    assert rows[4]["labels"]["interaction"]["target"] == 0


def test_counterfactual_gain_requires_shared_state():
    trial = {"history_id": "history-1", "time_s": 2, "action": "camera", "state_hash": "abc",
             "target_id": "context-1", "cost": 0.2,
             "baseline": {"reference_id": "gold-1", "state_hash": "abc", "loss": 0.5},
             "after": {"reference_id": "gold-1", "state_hash": "abc", "loss": 0.2}}
    assert training_export.utility_rows([trial])[0]["realized_gain"] == pytest.approx(0.3)
    trial["after"]["state_hash"] = "different"
    with pytest.raises(ValueError, match="share reference"):
        training_export.utility_rows([trial])


def test_review_track_api(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    body = {**identity, "duration_s": 125}
    client = TestClient(app.APP)
    loaded = client.post("/api/video-understanding/participant-events", json=body)
    assert loaded.status_code == 200
    doc = loaded.json()["coverage"]
    doc["intervals"] = [{"id": "C-1", "start_s": 0, "end_s": 10,
                         "reviewed_modalities": ["video"], "complete_facets": ["interaction"],
                         "annotation_complete": True}]
    url = f"/api/video-understanding/review-track/{base.name}/coverage"
    assert client.put(url, json={**body, "coverage": doc}).json()["revision"] == 1
    assert client.put(url, json={**body, "coverage": doc}).status_code == 409


def test_replay_uses_multiple_past_histories_without_future_leakage():
    observations = [
        {"id": "imu0", "modality": "imu", "available_s": 0, "value": 0},
        {"id": "past-camera", "modality": "camera", "available_s": 3, "value": 1},
        {"id": "future-audio", "modality": "audio", "available_s": 7, "value": 2},
        {"id": "camera-at-decision", "modality": "camera", "available_s": 5, "value": 3},
    ]
    decision = {"time_s": 5, "evaluation_s": 7, "target_id": "activity",
                "reference": {"id": "verified-1", "eligible": True},
                "candidates": {"camera": "camera-at-decision", "audio": "future-audio"},
                "costs": {"camera": 1, "audio": 2}}
    seen = []

    def predict(history, candidate):
        seen.append(([item["id"] for item in history], candidate["id"] if candidate else None))
        return 0.2 if candidate else 0

    def loss(prediction, reference):
        assert reference["id"] == "verified-1"
        return 1.0 - prediction

    trials = counterfactual_replay.replay_trials(
        observations=observations, decisions=[decision],
        schedules={"empty": [], "previous_capture": ["past-camera"]}, predict=predict, loss=loss)
    assert len(trials) == 4
    assert {row["history_id"] for row in trials} == {"empty", "previous_capture"}
    assert all(row["after"]["loss"] == pytest.approx(0.8) for row in trials)
    assert all("future-audio" not in history and "camera-at-decision" not in history
               for history, _ in seen)
    with pytest.raises(ValueError, match="future observation"):
        counterfactual_replay.build_histories(observations, 5, {"bad": ["future-audio"]})
    with pytest.raises(ValueError, match="already present"):
        counterfactual_replay.replay_trials(
            observations=observations, decisions=[decision],
            schedules={"bad": ["camera-at-decision"]}, predict=predict, loss=loss)


def test_privacy_targets_need_category_specific_coverage(tmp_path, monkeypatch):
    base, video = participant_fixture(tmp_path, monkeypatch)
    identity = event_files.video_identity(video)
    exposures = review_tracks.load(base.name, "privacy", identity, 125)
    exposures["intervals"] = [{"id": "R-1", "start_s": 2, "end_s": 3,
                               "category": "face_visible", "evidence_modality": "video"}]
    review_tracks.save(base.name, "privacy", exposures, 0, identity, 125)
    coverage = review_tracks.load(base.name, "privacy_coverage", identity, 125)
    coverage["intervals"] = [{"id": "PC-1", "start_s": 0, "end_s": 5,
                              "reviewed_modalities": ["video"], "complete_categories": ["face_visible"],
                              "annotation_complete": True}]
    review_tracks.save(base.name, "privacy_coverage", coverage, 0, identity, 125)
    rows = training_export.privacy_target_rows(base.name, identity, 125)
    assert rows[2]["labels"]["face_visible"]["target"] == 1
    assert rows[4]["labels"]["face_visible"]["target"] == 0
    assert rows[6]["labels"]["face_visible"]["target"] is None
    assert rows[4]["labels"]["private_speech"]["target"] is None
