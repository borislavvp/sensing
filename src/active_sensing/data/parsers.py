"""Parsing helpers: watch/ring .bin files and Audacity label tracks.

The heavy lifting for the ring `.bin` format already exists in
``dataset/ring_file_parser.py``. Rather than duplicate it, we import it lazily so the
canonical parser stays the single source of truth.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

# Repo root = three levels up from this file: src/active_sensing/data/parsers.py
_REPO_ROOT = Path(__file__).resolve().parents[3]
_RING_PARSER_PATH = _REPO_ROOT / "dataset" / "alignment" / "ring_file_parser.py"


def _load_ring_parser_module():
    """Import dataset/ring_file_parser.py as a module (it is not on the path)."""
    spec = importlib.util.spec_from_file_location("ring_file_parser", _RING_PARSER_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load ring parser at {_RING_PARSER_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def parse_ring_bin(bin_path: str | Path) -> dict[str, Any]:
    """Parse a watch/ring .bin into the SmartBinParser result dict.

    Returns the dict described in ring_file_parser.SmartBinParser.parse_file, with
    ``data_points`` carrying PPG (green/red/ir), accel, gyro and temperature per sample.
    """
    mod = _load_ring_parser_module()
    parser = mod.SmartBinParser()
    return parser.parse_file(str(bin_path))


def read_audacity_labels(path: str | Path) -> list[dict[str, float | str]]:
    """Read an Audacity label track (``start<TAB>end<TAB>label``).

    Used for ``watch/Labels*.txt`` — the manual sync-event markers over the IMU WAV
    (see IMPROVEMENTS.md T_labels). Point labels have start == end. Times are seconds
    relative to the start of the WAV (which equals the watch recording start).

    Returns a list of ``{"start": float, "end": float, "label": str}``.
    """
    out: list[dict[str, float | str]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            if not line.strip():
                continue
            parts = line.split("\t")
            try:
                start = float(parts[0])
                end = float(parts[1]) if len(parts) > 1 and parts[1] != "" else start
            except (ValueError, IndexError):
                continue
            label = parts[2] if len(parts) > 2 else ""
            out.append({"start": start, "end": end, "label": label})
    return out
