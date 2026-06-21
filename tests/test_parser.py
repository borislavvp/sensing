"""Golden-file test for the ring/watch .bin parser.

The parser silently returns [] on unrecognized formats (IMPROVEMENTS.md §6), so this
guards against regressions by parsing the real p1 .bin and checking the known shape.
Skips cleanly if the (large, git-ignored) data file is absent.
"""
from pathlib import Path

import pytest

from active_sensing.data import parse_ring_bin

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "dataset" / "p1" / "010203040506_2025_01_01_00_15_35_7.bin"


@pytest.mark.skipif(not BIN.exists(), reason="p1 .bin not present (large/private data)")
def test_parse_ring_bin_p1():
    res = parse_ring_bin(BIN)
    assert res["success"] is True
    assert res["format_type"] in {"hex_text", "pure_binary", "mixed"}
    pts = res["data_points"]
    assert len(pts) > 100_000          # p1 has ~361k points
    p0 = pts[0]
    for key in ("timestamp", "green", "red", "ir",
                "acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z"):
        assert key in p0
    # Sampling rate sanity: ~25 Hz for the ring (IMPROVEMENTS.md §0).
    assert 15.0 < res["metadata"]["data_rate_hz"] < 40.0
