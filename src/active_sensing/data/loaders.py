"""Loaders for a single participant's multimodal recording.

Conventions (verified against dataset/p1, see IMPROVEMENTS.md §0):
  * Glasses export CSVs use nanosecond, UTC timestamps in a ``timestamp [ns]`` column.
  * Watch parsed CSV uses millisecond timestamps in a ``timestamp`` column.
All loaders add a ``t_rel`` column: seconds since that stream's own first sample, so
downstream code never touches absolute clocks.

These are intentionally thin pandas wrappers. The big CSVs (imu ~250 MB, gaze ~114 MB)
should be read with column subsetting where possible.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..config import Config
from ..utils import estimate_rate_hz


@dataclass
class Participant:
    """Resolved paths for one participant directory (e.g. dataset/p1)."""
    root: Path
    cfg: Config

    @property
    def export_dir(self) -> Path:
        return self.root / self.cfg.paths.glasses_export_dir

    @property
    def watch_dir(self) -> Path:
        return self.root / self.cfg.paths.watch_dir

    def _one(self, directory: Path, pattern: str) -> Path:
        hits = sorted(directory.glob(pattern))
        if not hits:
            raise FileNotFoundError(f"No file matching {pattern!r} in {directory}")
        return hits[0]

    # ---- glasses (Pupil Labs) export ----------------------------------- #
    def glasses_imu_csv(self) -> Path:
        return self.export_dir / "imu.csv"

    def gaze_csv(self) -> Path:
        return self.export_dir / "gaze.csv"

    def fixations_csv(self) -> Path:
        return self.export_dir / "fixations.csv"

    def world_csv(self) -> Path:
        return self.export_dir / "world.csv"

    def events_csv(self) -> Path:
        return self.export_dir / "events.csv"

    # ---- watch / ring -------------------------------------------------- #
    def watch_csv(self) -> Path:
        return self._one(self.watch_dir, "*_parsed.csv")

    def watch_imu_wav(self) -> Path:
        return self._one(self.watch_dir, "*_imu_synced.wav")

    def labels_txt(self) -> Path | None:
        hits = sorted(self.watch_dir.glob("Labels*.txt"))
        return hits[0] if hits else None


def _add_t_rel(df, ts_col: str, unit: str):
    from ..utils import to_relative_seconds

    t0 = df[ts_col].min()
    df["t_rel"] = to_relative_seconds(df[ts_col].to_numpy(), t0, unit=unit)
    return df


def load_glasses_imu(p: Participant, columns: list[str] | None = None):
    """Load glasses IMU (~103 Hz). Adds ``t_rel`` (seconds since stream start)."""
    import pandas as pd

    df = pd.read_csv(p.glasses_imu_csv(), usecols=columns)
    return _add_t_rel(df, "timestamp [ns]", "ns")


def load_gaze(p: Participant, columns: list[str] | None = None):
    """Load gaze stream (~131 Hz)."""
    import pandas as pd

    df = pd.read_csv(p.gaze_csv(), usecols=columns)
    return _add_t_rel(df, "timestamp [ns]", "ns")


def load_fixations(p: Participant):
    """Load fixation events — the attention oracle (IMPROVEMENTS.md T5/T_attn)."""
    import pandas as pd

    df = pd.read_csv(p.fixations_csv())
    t0 = df["start timestamp [ns]"].min()
    from ..utils import to_relative_seconds

    df["start_t_rel"] = to_relative_seconds(df["start timestamp [ns]"].to_numpy(), t0, unit="ns")
    df["end_t_rel"] = to_relative_seconds(df["end timestamp [ns]"].to_numpy(), t0, unit="ns")
    return df


def load_world_frames(p: Participant):
    """Load world-camera frame index/timestamps (~30 fps)."""
    import pandas as pd

    df = pd.read_csv(p.world_csv())
    return _add_t_rel(df, "timestamp [ns]", "ns")


def load_watch(p: Participant, columns: list[str] | None = None):
    """Load watch IMU+PPG+temp (~25 Hz). Adds ``t_rel`` (seconds since stream start)."""
    import pandas as pd

    df = pd.read_csv(p.watch_csv(), usecols=columns)
    return _add_t_rel(df, "timestamp", "ms")


def summarize(p: Participant) -> dict:
    """Quick provenance/rate summary for one participant (sanity check helper)."""
    g = load_glasses_imu(p, columns=["timestamp [ns]"])
    w = load_watch(p, columns=["timestamp"])
    return {
        "glasses_imu_hz": estimate_rate_hz(g["t_rel"].to_numpy()),
        "glasses_dur_s": float(g["t_rel"].max()),
        "watch_hz": estimate_rate_hz(w["t_rel"].to_numpy()),
        "watch_dur_s": float(w["t_rel"].max()),
        "has_labels": p.labels_txt() is not None,
    }
