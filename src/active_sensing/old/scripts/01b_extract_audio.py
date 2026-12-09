#!/usr/bin/env python3
"""Phase 0 (optional): extract audio log-mel windows aligned to the master clock.

Reads the recording's audio (from the egocentric video or a wav), computes a log-mel window per
master-grid timestep, and writes:
    outputs/<p>/audio_feat.npz   audio_t_rel (N,), feat (N, 1, n_mels, frames)
consumed by data/materialize.py when include_audio=True (and by the audio encoder).

Run:
    python src/active_sensing/old/scripts/01b_extract_audio.py dataset/p1 --config configs/default.yaml
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from active_sensing.config import Config                  # noqa: E402
from active_sensing.data.loaders import Participant        # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("participant_dir")
    ap.add_argument("--config", default=None)
    ap.add_argument("--audio", default=None, help="audio/video file (defaults to participant mp4)")
    ap.add_argument("--n-mels", type=int, default=64)
    ap.add_argument("--frames", type=int, default=16, help="time frames per log-mel window")
    args = ap.parse_args(argv)

    import librosa
    import numpy as np

    cfg = Config.load(args.config)
    p = Participant(root=Path(args.participant_dir), cfg=cfg)
    src = Path(args.audio) if args.audio else next(p.root.glob("*.mp4"))

    # librosa.load decodes audio from video/wav and resamples to a common sr.
    y, sr = librosa.load(str(src), sr=16000, mono=True)
    total_s = len(y) / sr

    grid = np.arange(0.0, total_s, 1.0 / cfg.timestep_hz)
    half = cfg.encoders.audio_window_seconds / 2
    feats = []
    for c in grid:
        lo = max(0, int((c - half) * sr))
        hi = min(len(y), int((c + half) * sr))
        seg = y[lo:hi] if hi > lo else np.zeros(int(2 * half * sr), dtype="float32")
        mel = librosa.feature.melspectrogram(y=seg, sr=sr, n_mels=args.n_mels)
        logmel = librosa.power_to_db(mel)
        # fixed time length
        if logmel.shape[1] >= args.frames:
            logmel = logmel[:, :args.frames]
        else:
            pad = args.frames - logmel.shape[1]
            logmel = np.pad(logmel, ((0, 0), (0, pad)))
        feats.append(logmel[None].astype("float32"))     # (1, n_mels, frames)

    feat = np.stack(feats, axis=0)                        # (N, 1, n_mels, frames)
    out = Path(cfg.paths.outputs_root) / p.root.name / "audio_feat.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out, audio_t_rel=grid.astype("float64"), feat=feat)
    print(f"Wrote {out}  feat shape {feat.shape}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
