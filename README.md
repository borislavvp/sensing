# Active Sensing

**Modular Active Sensing for Wearable Context Understanding** — an IMU-driven framework
that maintains a continuous context belief from an always-on IMU and selectively activates
expensive/privacy-sensitive sensors (camera, audio) only when the expected information gain
justifies the cost.

See `initial.md` for the full proposal and `IMPROVEMENTS.md` for the literature-grounded
critique and the prioritized plan this scaffold implements.

## Status

Early-stage research scaffold. The **architecture, contracts, data layer, policy, metrics,
and the two decision-gate experiments are implemented and tested**; the heavy ML steps
(frame extraction, embedding loop, per-timestep dataset materialization, training/eval
execution) are wired with clear `NotImplementedError` stubs marking exactly what to fill in.

## The two gates (do these first)

The project's viability hinges on two checks (IMPROVEMENTS.md §0 and §1). Both are runnable:

```bash
# Gate 1 — cross-device time alignment (watch <-> glasses).
# The device clocks are ~359 days apart, so this must succeed before any multimodal work.
python experiments/exp00_alignment.py dataset/p1 --config configs/default.yaml

# Gate 2 — does IMU alone carry context signal? (needs Phase-0 context labels first)
python experiments/exp01_imu_sufficiency.py dataset/p1 --config configs/default.yaml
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
python scripts/run_pipeline.py dataset/p1 --config configs/default.yaml
```

which runs, in order and stopping at failed gates:

| Phase | Step | Entry point | Status |
|---|---|---|---|
| Gate 1 | Cross-device alignment | `experiments/exp00_alignment.py` | ✅ implemented |
| 0 | Frame extraction | `scripts/01_extract_frames.py` | 🟡 stub (decode loop) |
| 0 | Embed + cluster contexts | `scripts/02_cluster_context.py` | 🟡 stub (embed loop); clustering+validation ✅ |
| Gate 2 | IMU-sufficiency probe | `experiments/exp01_imu_sufficiency.py` | ✅ implemented |
| 2 | Train LNN context model | `src/.../train/lnn_train.py` | 🟡 loop ✅, needs dataset |
| 3 | Train gain heads | `src/.../train/gain_train.py` | 🟡 loop ✅, needs dataset |
| 4 | Offline simulation + metrics | `src/.../eval/` | 🟡 control flow ✅, needs dataset |

## Package layout

```
src/active_sensing/
  config.py            Typed config (dataclasses) + YAML overlay.  [tested]
  data/
    parsers.py         Ring .bin (wraps dataset/ring_file_parser) + Audacity labels. [tested]
    loaders.py         Glasses-export + watch loaders; adds t_rel (per-stream seconds).
    sync.py            Cross-device alignment via IMU accel cross-correlation.  [§0 BLOCKER]
    dataset.py         Aligned per-timestep Dataset contract + master grid.
  context/__init__.py  Unsupervised context clustering + silhouette/CH validation. [§4]
  encoders/            IMU (1D-CNN), vision (frozen DINOv2/CLIP), audio (mel-CNN).
  models/
    lnn_core.py        CfC core via `ncps` (mixed_memory for long gaps).  [§3]
    gain_head.py       Contrastive info-gain head + cost-aware criterion.  [§2]
    adapters.py        Per-modality FiLM adapters (the plug-in point).
    active_sensing_model.py   Full assembly; IMU-only vs full forward paths.
  policy/__init__.py   Hysteresis sensing state machine (cost-aware).  [tested]
  train/               LNN (modality-dropout) + gain-head training loops.
  eval/                metrics, privacy (Hoyle factors), agreement (gaze), simulate.  [tested]
  utils/               Timestamp/unit helpers (ns/ms/CST -> relative seconds).
experiments/           exp00 alignment, exp01 IMU-sufficiency (the two gates).
scripts/               01 extract frames, 02 cluster, run_pipeline orchestrator.
tests/                 Logic, label, and parser golden tests (run on real p1 data).
configs/default.yaml   All tunables; mirrors config.py, fail-fast on unknown keys.
```

## Key design decisions (why, not just what)

- **CfC over generic LNN** (`ncps` library): native irregular-sampling + long-gap memory,
  far faster to train, deployment-friendly. IMPROVEMENTS.md §3.
- **Cost-aware gain** `gain − λ·cost > θ`, not bare thresholding: principled sensing/energy
  trade-off (C-DAC). IMPROVEMENTS.md §2.
- **Clustering is a validated experiment**, not preprocessing: silhouette gate, K sweep.
  IMPROVEMENTS.md §4.
- **Alignment is fail-fast**: downstream refuses to build on an untrusted offset, because a
  bad offset silently corrupts every label. IMPROVEMENTS.md §0.
- **Lazy heavy imports**: the package + tests run on a bare environment.

## Data

`dataset/p1/` is one real participant (~3–4 h): glasses export (IMU 103 Hz, gaze 131 Hz,
video 30 fps, fixations/saccades) + watch/ring (IMU+PPG+temp 25 Hz) + the Audacity sync
markers in `watch/Labels 1.txt`. Raw data is large and git-ignored; structure is tracked.
See `IMPROVEMENTS.md §0` for the measured rates and the clock-mismatch caveat.
