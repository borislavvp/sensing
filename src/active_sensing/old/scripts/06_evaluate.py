#!/usr/bin/env python3
"""Phase 4: evaluate a trained model — policy comparison + ablation metrics table.

Loads a checkpoint and a recording (real via materialize, or synthetic), then prints the
ours-vs-baselines table (context accuracy, fragmentation, duty cycle, privacy exposure).

Run:
    python src/active_sensing/old/scripts/06_evaluate.py --synthetic --checkpoint outputs/synthetic/model.pt
    python src/active_sensing/old/scripts/06_evaluate.py --participant dataset/p1 --checkpoint outputs/p1/model.pt
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from active_sensing.utils.checkpoint import load_checkpoint     # noqa: E402
from active_sensing.eval import run_report, format_report       # noqa: E402
from active_sensing.eval.privacy import PrivacyConfig           # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--participant", default=None)
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--trace", default=None, help="write time-aligned JSONL context trace")
    ap.add_argument("--privacy-level", choices=["strict", "balanced", "research"], default="balanced")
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
    if args.trace:
        from active_sensing.eval.simulate import simulate
        result = simulate(model, arrays, cfg, privacy_level=args.privacy_level)
        trace = Path(args.trace)
        trace.parent.mkdir(parents=True, exist_ok=True)
        trace.write_text("".join(json.dumps(row) + "\n" for row in result.retained))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
