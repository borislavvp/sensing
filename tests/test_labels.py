"""Tests for the Audacity label parser against the real p1 sync markers."""
from pathlib import Path

import pytest

from active_sensing.data import read_audacity_labels

REPO = Path(__file__).resolve().parents[1]
LABELS = REPO / "dataset" / "p1" / "watch" / "Labels 1.txt"


@pytest.mark.skipif(not LABELS.exists(), reason="p1 labels not present")
def test_read_p1_labels():
    labels = read_audacity_labels(LABELS)
    assert len(labels) == 3                       # three sync markers in p1
    starts = [l["start"] for l in labels]
    # markers at ~134.5 / 135.3 / 136.1 s (IMPROVEMENTS.md T_labels)
    assert all(130 < s < 140 for s in starts)
    assert starts == sorted(starts)               # monotonic
    # point labels: start == end
    for l in labels:
        assert l["start"] == l["end"]


def test_read_labels_tmp(tmp_path):
    f = tmp_path / "Labels.txt"
    f.write_text("1.5\t1.5\tsync\n2.0\t3.0\tspan\n\n")
    labels = read_audacity_labels(f)
    assert labels[0] == {"start": 1.5, "end": 1.5, "label": "sync"}
    assert labels[1] == {"start": 2.0, "end": 3.0, "label": "span"}
