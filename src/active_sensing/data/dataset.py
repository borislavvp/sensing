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
    arrays: dict | None = None      # materialized timestep arrays (synthetic now / cached later)


def build_aligned_recording(
    participant: Participant,
    alignment: Alignment,
    cfg: Config,
    *,
    materialize: bool = False,
    include_audio: bool = False,
) -> AlignedRecording:
    """Assemble an AlignedRecording (loads metadata + cache handles).

    Raises if the alignment is not confident enough to trust (fail-fast: bad alignment
    silently corrupts every downstream label). When ``materialize=True``, builds the timestep
    ``arrays`` from real streams + Phase-0 caches (see data/materialize.py) and attaches them,
    so the recording is immediately usable by ArrayTimestepDataset / training / simulate.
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
    if materialize:
        from .materialize import materialize_arrays

        rec.arrays = materialize_arrays(
            participant, alignment, cfg, include_audio=include_audio)
    return rec


def _torch_dataset_base():
    """Return torch.utils.data.Dataset (lazy import keeps the package import-light)."""
    from torch.utils.data import Dataset

    return Dataset


def ArrayTimestepDataset(arrays: dict, *, seq_len: int, train: bool, cfg=None):
    """Build a torch Dataset of fixed-length sequences from in-memory arrays.

    This is the single materialization path used by BOTH the synthetic generator (now) and the
    real cached pipeline (later) — only the source of ``arrays`` differs. Expected keys match
    the sample contract in this module's docstring (``imu``, ``frame_emb``, ``audio_feat``,
    ``timespans``, ``context``, optional ``gaze_dwell`` / ``phys``).

    Each item is a dict of tensors for one length-``seq_len`` window; the default DataLoader
    collate stacks them to (B, seq_len, ...).
    """
    import numpy as np
    import torch

    Dataset = _torch_dataset_base()

    class _ArrayDS(Dataset):  # type: ignore[misc, valid-type]
        def __init__(self) -> None:
            self.arrays = arrays
            self.seq_len = seq_len
            self.train = train
            self.T = len(arrays["context"])
            self.n = max(0, self.T // seq_len)

        def __len__(self) -> int:
            return self.n

        def _slice(self, key, lo, hi):
            v = self.arrays.get(key)
            return None if v is None else np.asarray(v[lo:hi])

        def __getitem__(self, i: int):
            lo, hi = i * self.seq_len, (i + 1) * self.seq_len
            item = {
                "imu": torch.as_tensor(self._slice("imu", lo, hi), dtype=torch.float32),
                "timespans": torch.as_tensor(self._slice("timespans", lo, hi), dtype=torch.float32),
                "context": torch.as_tensor(self._slice("context", lo, hi), dtype=torch.long),
            }
            for key in ("frame_emb", "audio_feat", "gaze_dwell", "phys"):
                v = self._slice(key, lo, hi)
                if v is not None:
                    item[key] = torch.as_tensor(v, dtype=torch.float32)
            return item

    return _ArrayDS()


def make_timestep_dataset(rec: AlignedRecording, *, train: bool):
    """Factory for a torch Dataset of aligned timesteps from a real recording.

    When ``rec`` carries materialized in-memory arrays (``rec.arrays``), wraps them with
    ArrayTimestepDataset. Otherwise raises until the Phase-0/2 caching is wired (real data).
    """
    arrays = getattr(rec, "arrays", None)
    if arrays is not None:
        return ArrayTimestepDataset(arrays, seq_len=rec.cfg.train.seq_len, train=train, cfg=rec.cfg)
    raise NotImplementedError(
        "Real-recording materialization not wired yet: attach cached arrays to "
        "AlignedRecording.arrays (Phase 0/2), or use data.synthetic for end-to-end runs."
    )

