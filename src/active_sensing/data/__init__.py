"""Data layer: parsing, loading, cross-device sync, and aligned datasets."""
from .loaders import (
    Participant,
    load_glasses_imu,
    load_gaze,
    load_fixations,
    load_world_frames,
    load_watch,
    summarize,
)
from .parsers import parse_ring_bin, read_audacity_labels
from .sync import Alignment, estimate_offset
from .dataset import (
    AlignedRecording,
    ArrayTimestepDataset,
    build_aligned_recording,
    make_timestep_dataset,
)
from .synthetic import SyntheticSpec, generate_arrays, build_synthetic_dataset
from .materialize import materialize_arrays

__all__ = [
    "Participant",
    "load_glasses_imu",
    "load_gaze",
    "load_fixations",
    "load_world_frames",
    "load_watch",
    "summarize",
    "parse_ring_bin",
    "read_audacity_labels",
    "Alignment",
    "estimate_offset",
    "AlignedRecording",
    "ArrayTimestepDataset",
    "build_aligned_recording",
    "make_timestep_dataset",
    "SyntheticSpec",
    "generate_arrays",
    "build_synthetic_dataset",
    "materialize_arrays",
]
