#!/usr/bin/env python3
"""Phase 4: evaluate a trained model — policy comparison + ablation metrics table.

Loads a checkpoint and a recording (real via materialize, or synthetic), then prints the
ours-vs-baselines table (context accuracy, fragmentation, duty cycle, privacy exposure).

Run:
    python scripts/06_evaluate.py --synthetic --checkpoint outputs/synthetic/model.pt
    python scripts/06_evaluate.py --participant dataset/p1 --checkpoint outputs/p1/model.pt
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from active_sensing.utils.checkpoint import load_checkpoint     # noqa: E402
from active_sensing.eval import run_report, format_report       # noqa: E402
from active_sensing.eval.privacy import PrivacyConfig           # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--participant", default=None)
    ap.add_argument("--synthetic", action="store_true")
    args = ap.parse_args(argv)

    model, cfg, dims = load_checkpoint(args.checkpoint)
    model.eval()

    if args.synthetic or args.participant is None:
        from active_sensing.data.synthetic import SyntheticSpec, generate_arrays
        spec = SyntheticSpec(n_steps=400, n_contexts=dims.n_contexts,
                             vision_dim=dims.vision_in_dim, seed=99)
        arrays = generate_arrays(cfg, spec)
    else:
        from active_sensing.data import Participant, Alignment, materialize_arrays
        p = Participant(root=Path(args.participant), cfg=cfg)
        al = Alignment(**json.loads(
            (Path(cfg.paths.outputs_root) / p.root.name / "alignment.json").read_text()))
        arrays = materialize_arrays(p, al, cfg)

    privacy = PrivacyConfig(sensitive_clusters=set())  # fill with known sensitive clusters
    reports = run_report(model, arrays, cfg, n_contexts=dims.n_contexts, privacy=privacy)
    print(format_report(reports))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
