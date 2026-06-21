"""Aligned multimodal timestep Dataset.

Produces, per master-clock timestep t (at cfg.timestep_hz on the glasses timeline):

    {
      "t":           float,                    # seconds on glasses timeline
      "imu":         FloatTensor[W, C_imu],    # always present (window of IMU)
      "frame_emb":   FloatTensor[D_vis] | None,# present if a video frame covers t
      "audio_emb":   FloatTensor[D_aud] | None,# present if audio covers t
      "watch":       FloatTensor[W, C_watch] | None,  # ring physiology (subset)
      "context":     long,                     # context cluster id (label)
      "fixation":    float,                    # gaze dwell / attention proxy
      "attention":   float,                    # sparse event marker (0/1)
    }

The optional modalities are what the sensing policy decides whether to "activate"
during offline simulation. Modality dropout (cfg.train.dropout) is applied here at
train time so the LNN learns to run with gaps (initial.md §5.3, IMPROVEMENTS.md T_missing).

This file wires the contract; the per-window featurization calls into encoders/. The
heavy precompute (frame embeddings, context labels) is produced once by the Phase-0
scripts and cached under outputs/<participant>/.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..config import Config
from .loaders import Participant
from .sync import Alignment


@dataclass
class AlignedRecording:
    """Everything needed to materialize timesteps for one participant.

    Built by :func:`build_aligned_recording`, which loads streams, applies the
    cross-device ``Alignment``, and attaches cached context labels + frame embeddings.
    """
    participant: Participant
    alignment: Alignment
    cfg: Config
    # Lazily-held handles / cached arrays (set during build):
    context_labels: object = None   # (T,) int array on the master grid
    frame_index: object = None      # mapping master-t -> cached frame embedding row
    cache_dir: Path | None = None


def build_aligned_recording(
    participant: Participant,
    alignment: Alignment,
    cfg: Config,
) -> AlignedRecording:
    """Assemble an AlignedRecording (loads metadata + cache handles, not all raw data).

    Raises if the alignment is not confident enough to trust (fail-fast: bad alignment
    silently corrupts every downstream label).
    """
    if not alignment.is_confident(cfg.sync.min_corr):
        raise ValueError(
            f"Alignment correlation {alignment.correlation:.3f} < min_corr "
            f"{cfg.sync.min_corr}. Refusing to build dataset on an untrusted offset "
            f"(see IMPROVEMENTS.md §0)."
        )
    cache = Path(cfg.paths.outputs_root) / participant.root.name
    rec = AlignedRecording(
        participant=participant, alignment=alignment, cfg=cfg, cache_dir=cache
    )
    # TODO(phase0): load cached context_labels.npy and frame embedding memmap from
    # `cache`, produced by context.clustering + scripts/01_extract_frames.
    return rec


def _torch_dataset_base():
    """Return torch.utils.data.Dataset (lazy import keeps the package import-light)."""
    from torch.utils.data import Dataset

    return Dataset


def make_timestep_dataset(rec: AlignedRecording, *, train: bool):
    """Factory for a torch Dataset of aligned timesteps.

    Defined as a closure so torch is only required when actually building tensors.
    """
    Dataset = _torch_dataset_base()
    cfg = rec.cfg

    class _TimestepDataset(Dataset):  # type: ignore[misc, valid-type]
        def __init__(self) -> None:
            self.rec = rec
            self.train = train
            # Master grid in seconds on the glasses timeline.
            import numpy as np

            # NOTE: end time = overlapping window between devices.
            t_end = rec.alignment.n_overlap_s
            self.grid = np.arange(0.0, t_end, 1.0 / cfg.timestep_hz)

        def __len__(self) -> int:
            return len(self.grid)

        def __getitem__(self, i: int):
            # TODO(phase2): slice IMU window, look up cached frame/audio embeddings,
            # apply modality dropout when self.train, attach context label + gaze.
            raise NotImplementedError(
                "Timestep materialization is implemented in Phase 2; the contract and "
                "grid are defined here. See module docstring for the sample schema."
            )

    return _TimestepDataset()
