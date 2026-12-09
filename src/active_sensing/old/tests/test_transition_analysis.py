import numpy as np
import pytest

from active_sensing.eval.transitions import (
    context_shift_score,
    event_capture,
    imu_change_score,
    make_trigger_baselines,
    select_peak_indices,
    top_fraction_mask,
    visual_change_score,
)


def test_visual_change_cosine_distance_identifies_opposite_embedding():
    scores = visual_change_score(np.asarray([[1, 0], [1, 0], [-1, 0]], dtype=float))
    np.testing.assert_allclose(scores, [0.0, 2.0])


def test_imu_change_score_returns_one_score_per_adjacent_window():
    features = np.asarray([[0, 0], [0, 0], [10, 0], [10, 0]], dtype=float)
    scores = imu_change_score(features)
    assert scores.shape == (3,)
    assert scores[1] > scores[0]
    assert scores[1] > scores[2]


def test_sparse_peak_selection_keeps_prominent_peaks_and_separates_them():
    scores = np.asarray([0, 1, 0, 10, 0, 9, 0, 0, 8, 0], dtype=float)
    peaks = select_peak_indices(scores, percentile=70, min_separation_bins=3)
    assert peaks.tolist() == [3, 8]


def test_context_shift_score_detects_sustained_embedding_state_change():
    embeddings = np.asarray([[1.0, 0.0]] * 6 + [[0.0, 1.0]] * 6)
    scores = context_shift_score(embeddings, window_frames=3)
    assert np.nanargmax(scores) == 6
    assert scores[6] > 0.9


def test_top_fraction_has_fixed_count_and_stable_tie_handling():
    mask = top_fraction_mask(np.asarray([1.0, 2.0, 2.0, np.nan]), 0.5)
    assert mask.sum() == 2
    assert mask.tolist() == [False, True, True, False]


def test_event_capture_matches_each_event_at_most_once_with_tolerance():
    result = event_capture(np.asarray([0, 1, 0, 1, 0], bool),
                           np.asarray([0, 1, 1, 0, 0], bool), tolerance_bins=1)
    assert result == {"events": 2, "triggers": 2, "hits": 2,
                      "precision": 1.0, "recall": 1.0, "f1": 1.0}


def test_random_and_periodic_baselines_have_exact_same_budget():
    periodic, random_masks = make_trigger_baselines(101, 0.1, seed=9, random_repeats=7)
    assert periodic.sum() == 11
    assert all(mask.sum() == 11 for mask in random_masks)
    assert len(random_masks) == 7


@pytest.mark.parametrize("fraction", [0, -0.1, 1.1])
def test_top_fraction_rejects_invalid_budget(fraction):
    with pytest.raises(ValueError):
        top_fraction_mask(np.arange(5), fraction)
