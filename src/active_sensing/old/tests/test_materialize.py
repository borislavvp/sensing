"""Tests for the real-data materialization helpers (numpy-only; no real data needed)."""
import numpy as np
import pytest

from active_sensing.data.materialize import _window_resample, _nearest_index


def test_nearest_index_picks_closest():
    src = np.array([0.0, 1.0, 2.0, 3.0])
    q = np.array([0.1, 1.6, 2.49, 2.51, 5.0])
    idx = _nearest_index(src, q)
    assert list(idx) == [0, 2, 2, 3, 3]


def test_window_resample_shape_and_interpolation():
    # constant signal -> resampled window is constant
    times = np.linspace(0, 10, 1000)
    values = np.stack([np.ones_like(times) * 3.0, times], axis=1)  # (N, 2)
    centers = np.array([2.0, 5.0, 8.0])
    out = _window_resample(times, values, centers, half_window=0.5, n_out=8)
    assert out.shape == (3, 2, 8)
    assert np.allclose(out[:, 0, :], 3.0, atol=1e-5)        # constant channel
    # ramp channel near center 5.0 should be ~5.0 on average
    assert abs(out[1, 1, :].mean() - 5.0) < 0.1
