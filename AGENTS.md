# AGENTS.md

Guidance for working in this repository.

## What this is

A **research project** (not a deployed software product yet): *Modular Active Sensing for
Wearable Context Understanding*. The goal is a framework where an always-on IMU backbone
drives a Liquid Neural Network (LNN) context model, and per-modality "gain heads" decide
*when* to activate expensive/privacy-sensitive sensors (camera, audio) based on **contrastive
information gain** (the measured prediction improvement from adding a modality).

`initial.md` is the authoritative concept/proposal document — read it first. It defines the
architecture, methodology phases (0–5), dataset, evaluation metrics, ablations, and open risks.
The single biggest open question is empirical: *does IMU alone carry enough signal for context
prediction?* (High risk, see `initial.md` §11.)

Target venue: IMWUT, submitted after the (under-review) dataset paper is published.

## Repository layout

- `initial.md` — project proposal and design spec (the source of truth for intent).
- `src/active_sensing/old/docs/IMPROVEMENTS.md` — literature-grounded critique + prioritized plan + scaffold map (living doc).
- `src/active_sensing/old/docs/STRATEGY.md` — novelty/positioning: how to make the idea innovative vs prior work (living doc).
- `src/active_sensing/old/docs/FINDINGS.md` — consolidated digest of everything material discovered (data forensics, lit verdicts, decisions).
- `src/active_sensing/old/docs/WORKLOG.md` — complete record of work done across the session (phases, files, decisions, status).
- `README.md` — how to run the pipeline; per-phase status table.
- `src/active_sensing/` — the implementation package (see "Package" below).
- `src/active_sensing/old/experiments/` — the two decision gates: `exp00_alignment.py`, `exp01_imu_sufficiency.py`.
- `src/active_sensing/old/scripts/` — Phase-0 frame/cluster steps + `run_pipeline.py` orchestrator.
- `src/active_sensing/old/tests/` — logic, label, and parser golden tests (run on real p1 data; 12 pass).
- `src/active_sensing/old/configs/default.yaml` — all tunables; mirrors `config.py`, fail-fast on unknown keys.
- `dataset/alignment/ring_file_parser.py` — original watch/ring `.bin` parser (wrapped by `data/parsers.py`).
- `dataset/p1/` — one example participant's multimodal recording (~2–3 hr).
  - `export/` — Pupil Labs egocentric glasses export (see schemas below).
  - `watch/` — ring/watch physiology: parsed CSV/JSON + IMU-synced WAV + Audacity sync labels.
  - `*.bin`, `concate_compressed_video.mp4` — raw watch capture and egocentric video.
- `src/active_sensing/old/docs/` — background papers (Liquid Networks; NIPS-2013 context-sensitive active sensing).

## Package (`src/active_sensing/`)

`pip install -e .` (minimal) or `pip install -r requirements.txt` (full ML stack). The
package imports cleanly **without** torch/ncps/sklearn — every heavy dependency is imported
lazily inside the function that uses it, mirroring `ring_file_parser.py`'s defensive style.
Keep it that way so `pytest` and `config` run on a bare environment.

- `config.py` typed dataclass config + YAML overlay (fail-fast on unknown keys).
- `data/` parsers, stream loaders (add `t_rel` = per-stream seconds), `sync.py` (cross-device
  alignment — the §0 blocker), aligned-timestep `dataset.py`.
- `context/` unsupervised context clustering + silhouette/CH validation gate.
- `encoders/` IMU 1D-CNN, frozen DINOv2/CLIP vision, mel-CNN audio.
- `models/` CfC core via `ncps`, contrastive gain head, FiLM adapters, full assembly.
- `policy/` cost-aware hysteresis state machine (pure logic, deployment path).
- `train/`, `eval/` training loops; offline simulation + metrics/privacy/agreement.

Run tests with `pytest -q`. Data-dependent tests skip if `dataset/p1` files are absent.

There is **no build system beyond `pyproject.toml`/`requirements.txt` and no CI yet.**

## The parser (`dataset/alignment/ring_file_parser.py`)

Run it as:

```bash
python dataset/alignment/ring_file_parser.py <path/to/file.bin> [output_dir]
```

It auto-detects the `.bin` format (`hex_text`, `pure_binary`, or `mixed`), parses 30-byte
sensor points (PPG green/red/ir, 3-axis accel, 3-axis gyro, 3 temps), and writes
`<name>_parsed.csv`, `<name>_parsed.json`, and an IMU→`<name>_parsed_imu_synced.wav`
(6-channel IMU resampled to 100 Hz, used for annotation/alignment).

Notes when editing it:
- Comments and console output are in **Chinese** — match that style if extending it.
- `numpy`/`scipy` are **optional, lazily imported** inside the WAV step on purpose (top-level
  import of the C extensions was observed to crash some environments). Keep them lazy; the code
  has numpy-linear-interp and stdlib-`wave` fallbacks when scipy is absent.
- Frame detection keys on the `00 XX 36 11` header; timestamp offset differs by format
  (175-byte new/English = offset 17; 179-byte old/Chinese = offset 21).

## Data schemas (per participant)

**Glasses export** (`dataset/p1/export/`, timestamps in **ns**):
- `imu.csv` — gyro (deg/s), acceleration (G), quaternion, roll/pitch/yaw. Large (~250 MB).
- `gaze.csv` — gaze x/y px, worn flag, fixation/blink ids, azimuth/elevation.
- `fixations.csv`, `saccades.csv` — derived gaze events with durations/velocities.
- `world.csv` — world-camera frame timestamps + offsets.
- `events.csv` — sparse named events; `template.json` — recording notes template.

**Watch/ring** (`dataset/p1/watch/`, timestamps in **ms**, China/CST): `_parsed.csv` is the
canonical tabular form (PPG + IMU + temp). `Labels 1.txt` holds sparse time-range labels.

Mind the **timestamp unit and timezone mismatch** (glasses ns/UTC vs watch ms/CST) and the two
independent IMU sources (glasses vs watch) whenever aligning streams — alignment is Phase 0 work.

## Working norms

- Data files are large (hundreds of MB); never `cat` them. Use `head`/`wc`/column-targeted reads.
- The `dataset/p1/` files are real recorded research data — do not regenerate, move, or overwrite
  them without asking.
- When implementing pipeline phases, follow the phase structure and terminology in `initial.md`
  (encoders → LNN core → gain heads + adapters → offline-simulation evaluation) so code stays
  legible against the proposal.
