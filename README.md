# Active Sensing

The current human-reviewed video annotation platform is in [annotation](annotation/README.md).
Earlier model experiments, runners, configuration, and research papers are grouped in
[src/active_sensing/old](src/active_sensing/old/README.md). Shared model and data modules
remain in `src/active_sensing/`; generated experiment outputs remain in the ignored root
`outputs/` directory.

**Modular Active Sensing for Wearable Context Understanding** — an IMU-driven framework
that maintains a continuous context belief from an always-on IMU and selectively activates
expensive/privacy-sensitive sensors (camera, audio) only when the expected information gain
justifies the cost.

See `initial.md` for the full proposal and `src/active_sensing/old/docs/IMPROVEMENTS.md` for the literature-grounded
critique and the prioritized plan this scaffold implements.

The two runnable model assemblies and their current limits are described in
`src/active_sensing/old/docs/ARCHITECTURES.md`. Set `architecture: contrastive_gain` (default) or
`architecture: system_proposal` in the YAML config. Both use the same training and
offline replay commands; `src/active_sensing/old/scripts/06_evaluate.py --trace <path>` writes a time-aligned
context and sensing trace for later summary comparison.

## Status

Early-stage research scaffold. The **architecture, contracts, data layer, policy, metrics,
and the two decision-gate experiments are implemented and tested**; the heavy ML steps
(frame extraction, embedding loop, per-timestep dataset materialization, training/eval
execution) are wired with clear `NotImplementedError` stubs marking exactly what to fill in.

## The two gates (do these first)

The project's viability hinges on two checks (src/active_sensing/old/docs/IMPROVEMENTS.md §0 and §1). Both are runnable:

```bash
# Gate 1 — cross-device time alignment (watch <-> glasses).
# The device clocks are ~359 days apart, so this must succeed before any multimodal work.
python src/active_sensing/old/experiments/exp00_alignment.py dataset/p1 --config src/active_sensing/old/configs/default.yaml

# Gate 2 — does IMU alone carry context signal? (needs Phase-0 context labels first)
python src/active_sensing/old/experiments/exp01_imu_sufficiency.py dataset/p1 --config src/active_sensing/old/configs/default.yaml
```

If Gate 1's correlation is low or Gate 2's lift over the majority-class baseline is < 0.05,
**stop and rescope** — that is the cheap, weeks-saving finding.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # full stack (torch, ncps, open_clip, ...)
# or, minimal (lets unit tests + config run):
pip install -e .
pytest -q                                # logic + parser tests (skip if data absent)
```

The package imports cleanly without the heavy ML stack — every heavy dependency is imported
lazily inside the function that needs it.

## Pipeline (one participant)

```bash
python src/active_sensing/old/scripts/run_pipeline.py dataset/p1 --config src/active_sensing/old/configs/default.yaml
```

which runs, in order and stopping at failed gates:

| Phase | Step | Entry point | Status |
|---|---|---|---|
| Gate 1 | Cross-device alignment | `src/active_sensing/old/experiments/exp00_alignment.py` | ✅ implemented |
| 0 | Frame extraction | `src/active_sensing/old/scripts/01_extract_frames.py` | ✅ implemented (PyAV) |
| 0 | Embed + cluster contexts | `src/active_sensing/old/scripts/02_cluster_context.py` | ✅ implemented (DINOv2/CLIP + validation) |
| Gate 2 | IMU-sufficiency probe | `src/active_sensing/old/experiments/exp01_imu_sufficiency.py` | ✅ implemented |
| 2+3 | Train LNN + gain heads | `src/active_sensing/old/scripts/03_train.py` | ✅ implemented (real + `--synthetic`) |
| 4 | Offline sim + metrics table | `src/active_sensing/old/scripts/06_evaluate.py` | ✅ implemented (ours vs baselines) |

Real recordings and synthetic data flow through the **same** `ArrayTimestepDataset`
interface: `data/materialize.py` builds the timestep arrays from aligned streams + Phase-0
caches; `data/synthetic.py` produces the identical schema for dry runs. So
`python src/active_sensing/old/scripts/03_train.py --synthetic` trains and `src/active_sensing/old/scripts/06_evaluate.py --synthetic`
evaluates the whole stack with no real data.

## Package layout

```
src/active_sensing/
  config.py            Typed config (dataclasses) + YAML overlay.  [tested]
  data/
    parsers.py         Ring .bin (wraps dataset/ring_file_parser) + Audacity labels. [tested]
    loaders.py         Glasses-export + watch loaders; adds t_rel (per-stream seconds).
    sync.py            Cross-device alignment via IMU accel cross-correlation.  [§0 BLOCKER]
    dataset.py         ArrayTimestepDataset materialization (synthetic now / cached later). [tested]
    synthetic.py       Schema-matching synthetic recordings -> run the whole pipeline now. [tested]
  context/__init__.py  Unsupervised context clustering + silhouette/CH validation. [§4]
  encoders/            IMU (1D-CNN), vision (frozen DINOv2/CLIP), audio (mel-CNN).
  models/
    liquid.py          Self-contained CfC + LTC cells & LiquidRNN (pure torch; ncps optional). [tested]
    lnn_core.py        ContextLNN: liquid core + classifier + predictive world-model head. [tested]
    gain_head.py       Gain heads + supervised vs surprise/free-energy targets (§2, Pillar A). [tested]
    physiology.py      PPG-arousal encoder + gating prior (Pillar B). [tested]
    adapters.py        Per-modality FiLM adapters (the plug-in point).
    active_sensing_model.py   Configurable full assembly (cell / variant / physiology). [tested]
  policy/__init__.py   Hysteresis sensing state machine (cost-aware).  [tested]
  train/               LNN (modality-dropout + aux predictor) + gain-head training. [tested]
  eval/                metrics, privacy (Hoyle), agreement (gaze), simulate (runnable). [tested]
  utils/               Timestamp/unit helpers (ns/ms/CST -> relative seconds).
src/active_sensing/old/examples/quickstart_model.py   Standalone usage demo (liquid RNN + full pipeline).
src/active_sensing/old/experiments/           exp00 alignment, exp01 IMU-sufficiency (the two gates).
src/active_sensing/old/scripts/               01 extract frames, 02 cluster, run_pipeline orchestrator.
src/active_sensing/old/tests/                 Logic, label, parser, model (grad-checked), and smoke tests.
src/active_sensing/old/configs/default.yaml   All tunables; mirrors config.py, fail-fast on unknown keys.
```

## The model and its variations

The liquid network is the centerpiece and is **self-contained** — `models/liquid.py` implements
CfC and LTC cells in pure PyTorch, so it works with only `torch` installed (`ncps` is an optional
backend). Use it standalone:

```python
from active_sensing.models import LiquidRNN
import torch
rnn = LiquidRNN(input_size=10, hidden_size=32, cell_type="cfc", mixed_memory=True)
seq, h_last = rnn(torch.randn(4, 20, 10), timespans=torch.rand(4, 20) + 0.1)
```

The full model is configured through `config.py`; the discussed variations are switches:

| Variation | Config | Options |
|---|---|---|
| Liquid cell | `lnn.cell_type` | `cfc` (default), `ltc` |
| Backend | `lnn.backend` | `native` (default), `ncps` |
| Long-gap memory | `lnn.mixed_memory` | `true` / `false` |
| Sensing criterion | `gain.variant` | `surprise` (Pillar A, label-free), `supervised` (CE-gap baseline) |
| Physiology prior | `gain.use_physiology` | `true` (Pillar B, PPG arousal) / `false` |

Run the standalone demo (trains + simulates on synthetic data, no real dataset):

```bash
python src/active_sensing/old/examples/quickstart_model.py
```

## Key design decisions (why, not just what)

- **Self-contained liquid networks** (CfC/LTC in pure torch; `ncps` optional): usable by others,
  fully testable, deployment-friendly; native irregular-sampling + long-gap memory. src/active_sensing/old/docs/IMPROVEMENTS.md §3.
- **Surprise / free-energy sensing** as the headline criterion (label-free entropy reduction),
  with the supervised CE-gap kept as a baseline ablation. src/active_sensing/old/docs/STRATEGY.md Pillar A.
- **Physiology-aware gating** (PPG arousal as a soft prior). src/active_sensing/old/docs/STRATEGY.md Pillar B.
- **Cost-aware gain** `gain − λ·cost > θ`, not bare thresholding: principled sensing/energy
  trade-off (C-DAC). src/active_sensing/old/docs/IMPROVEMENTS.md §2.
- **Synthetic data path** mirrors the real schema, so training/simulation run and are tested now;
  real data swaps in behind the same `ArrayTimestepDataset` interface.
- **Clustering is a validated experiment**, not preprocessing: silhouette gate, K sweep. §4.
- **Alignment is fail-fast**: downstream refuses to build on an untrusted offset. §0.
- **Lazy heavy imports**: the package + light tests run on a bare environment.

## Data

`dataset/p1/` is one real participant (~3–4 h): glasses export (IMU 103 Hz, gaze 131 Hz,
video 30 fps, fixations/saccades) + watch/ring (IMU+PPG+temp 25 Hz) + the Audacity sync
markers in `watch/Labels 1.txt`. Raw data is large and git-ignored; structure is tracked.
See `src/active_sensing/old/docs/IMPROVEMENTS.md §0` for the measured rates and the clock-mismatch caveat.
