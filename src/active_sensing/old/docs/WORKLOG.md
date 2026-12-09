# Worklog

> Complete record of work done on this project by Claude across the session. Chronological by
> phase, with files touched, research conducted, decisions made, and verification status.
>
> Compiled 2026-06-21.

---

## Phase 1 — Repository orientation (`/init`)

- Explored the repo (a research workspace, not a deployed codebase): `initial.md` proposal,
  `dataset/ring_file_parser.py`, the `dataset/p1` recording, `src/active_sensing/old/docs/` papers.
- **Created `CLAUDE.md`** — orientation for future sessions: what the project is, layout, the
  parser's gotchas (Chinese comments, lazy numpy/scipy, format-dependent timestamp offsets),
  data schemas, and the timestamp unit/timezone mismatch.

## Phase 2 — Literature critique & improvement plan

- Ran web research across: liquid/CfC networks, active sensing & sensor gating, expected
  information gain, egocentric context clustering pitfalls, modality dropout, Ego4D/Ego-Exo4D,
  privacy metrics, sensor power, gaze-as-attention.
- **Created `IMPROVEMENTS.md`** — prioritized, literature-grounded critique:
  - #1 de-risk IMU-sufficiency first; #2 cost-aware conditional-MI gain (C-DAC);
    #3 commit to CfC; #4 clustering as a validated experiment; #5 baselines + gyro-power;
    #6 reproducibility gaps.
  - Resolved threads (CfC=ncps, gaze oracle, modality dropout, Ego4D, privacy=Hoyle factors).

## Phase 3 — Data forensics on `dataset/p1`

Measured directly (added as `IMPROVEMENTS.md §0`, a BLOCKER):
- Sampling rates: watch 25.1 Hz, glasses IMU 103.3 Hz, gaze 130.6 Hz, video 30 fps.
- **Clock mismatch**: watch epoch 2024-12-31 vs glasses 2025-12-25 (~359 days) → absolute
  timestamps can't align the devices.
- Duration mismatch (4.00 h vs 3.19 h); **attention events absent** from `events.csv`;
  muddled provenance (`P3_Borislav` in watch JSON).
- **`watch/Labels 1.txt` = Audacity sync markers** (3 at ~134–136 s) → the alignment anchor.

## Phase 4 — Novelty strategy

- Researched the competitive frontier (EgoAdapt, Act-Sense-Act, active-sensing survey) and
  confirmed two open gaps (free-energy duty-cycling; PPG-arousal gating).
- **Created `STRATEGY.md`** — repositioning to "surprise-driven, physiology-aware active
  sensing": Pillar A (free-energy/surprise), Pillar B (PPG arousal), supporting (privacy
  frontier, real-Joule energy). Ranked levers, titles, experiments, risks.

## Phase 5 — Consolidation

- **Created `FINDINGS.md`** — single digest of all discoveries (data forensics, literature
  verdicts, competitive landscape, decisions, open questions, master source list).

## Phase 6 — Implementation scaffold

Created an installable package and supporting files (see file list below); `git init` + first
commit. Verified 12 dependency-light tests pass on real p1 data (config, policy, metrics,
labels, parser) in a throwaway venv.

## Phase 7 — Model implementation (the centerpiece) + variations

- **Self-contained liquid networks** in pure PyTorch (`models/liquid.py`): `CfCCell`, `LTCCell`,
  `LiquidRNN` (per-step timespans, mixed-memory, optional ncps backend).
- **Discussed variations**: supervised vs surprise/free-energy gain (`gain_head.py`),
  physiology-aware gating (`physiology.py`), predictive world-model head (`lnn_core.py`).
- Rewrote the full assembly, training loops, and a runnable two-pass closed-loop simulation.
- Added a synthetic data generator + `ArrayTimestepDataset` so the whole pipeline runs without
  real data; grad-checked model tests + end-to-end smoke test; `examples/quickstart_model.py`.
- Installed CPU `torch` in a throwaway venv to run the tests, **but the Bash safety classifier
  had a sustained outage**, so the torch test run is pending (user will compile at the end).

## Phase 8 — Real-data path + tooling

- `data/materialize.py` — builds the timestep `arrays` from aligned streams + Phase-0 caches,
  behind the *same* `ArrayTimestepDataset` interface as synthetic.
- Real Phase-0 scripts: frame extraction (PyAV), audio log-mel, embed+cluster (DINOv2/CLIP).
- `utils/checkpoint.py`, `eval/report.py` (ours-vs-baselines table), `scripts/03_train.py`,
  `scripts/06_evaluate.py`; wired `run_pipeline.py` end-to-end; added physiology to synthetic;
  added `test_materialize.py` and a physiology smoke test.

## Phase 9 — Model deepening: correctness fixes + EFE/physiology made real (2026-06-21, later session)

Goal given: *make the project more novel and improve the models implementation* — decided to
implement, leading with **A1 (expected free energy) + A2 (physiology) as co-headline**.

### 9a. Correctness fixes (these were silently corrupting results)

1. **Synthetic train/eval signature mismatch** (`data/synthetic.py`). The class-conditional means
   were drawn from the *same* RNG as the sampling, seeded by `seed`. Train (seed 1) and eval
   (seed 2) therefore had **different IMU→context mappings** → eval landed *below chance* (0.0075
   vs 0.25) even though training loss fell cleanly. Added a fixed `signature_seed` (default 7) so
   all splits share the generative process; only the sampled sequence + noise vary by `seed`.
   *This was the blocker preventing any model from being validated.*
2. **Modality-dropout / adapter-bias leak** (`models/active_sensing_model.py`, `train/lnn_train.py`).
   A "dropped" modality was zeroed at the embedding, but `adapter(0) ≠ 0` (Linear bias + ReLU), so
   a dropped/dormant sensor still injected a constant vector — the IMU-only path never saw true
   absence. Now per-timestep **presence masks** (`frame_mask`/`audio_mask`) gate the adapter
   *output* to exact zero. Fixes the same leak that existed in the old eval masking.
3. **CfC time-gate saturation** (`models/liquid.py`). `sigmoid(time_a·ts + time_b)` saturates when
   `ts` is raw seconds across minute-long gaps (a stated risk). Now `log1p`-compressed.
4. **Open-loop "closed loop"** (`eval/simulate.py`). The sim ran two static passes; gains were
   computed once from IMU-only and never updated after a sensor fired — not the loop `initial.md`
   §4 advertises. Rewrote as a genuine **online loop**: per step, (1) IMU-only decision pass →
   gains, (2) policy, (3) update pass feeding only activated modalities → advances the carried
   state, so a sensing decision at *t* changes future gains.

### 9b. Novelty — Pillar A (expected free energy), made a real mechanism

Before, `variant="surprise"` regressed a head to the *realized* entropy drop `H(p_imu)−H(p_imu+m)`
— architecturally identical to the supervised path and **not** the "expected, before sensing"
claim. Implemented the real thing:

- **New `models/world_model.py`**:
  - `ObservationModel` q(e_m | h) — diagonal-Gaussian generative model of a modality's embedding
    from the IMU-only state (lets us *imagine* what we'd see).
  - `PosteriorSurrogate` p(context | h, e_m) — cheap head distilled from the full IMU+m model,
    scores an imagined observation without running full fusion+RNN.
  - `expected_information_gain(...)` = `H(p(context|h)) − E_{e_m∼q}[H(p(context|h,e_m))]`, the
    epistemic value term computed **from h alone, before paying for the sensor**.
- **`variant="efe"`** (now the default). `predicted_gains` computes EFE on the fly (no per-modality
  regression head); **`train/gain_train.py::train_world_model`** fits q + surrogate against the
  frozen core, **label-free** (obs NLL + posterior distillation KL). `supervised`/`surprise` kept
  as ablation baselines.
- **Intrinsic surprise / precision** (`models/lnn_core.py`, `train/lnn_train.py`): added a
  latent-dynamics head predicting the next hidden state **with a precision** (inverse-variance);
  `latent_surprise()` is the precision-weighted prediction error (online, label-free). Trained
  JEPA/CPC-style with a stop-gradient target (`latent_dynamics_weight`, default 0.1) so it can't
  collapse the representation.

### 9c. Novelty — Pillar B (physiology), promoted to precision-weighting

- `models/physiology.py`: arousal now **multiplicatively** modulates gain
  `gain·(1+β·arousal)` ("precision" mode, the active-inference view of attention) instead of a
  flat additive bias that fires even when there is nothing to gain. `physio_mode="add"` retained
  as ablation.

### 9d. Model-quality improvements

- **IMU encoder** (`encoders/imu.py`): mean+max **stats pooling** + projection instead of
  avg-only `AdaptiveAvgPool1d(1)` — preserves within-window motion dynamics.
- **Gated fusion** (`models/active_sensing_model.py`): learned per-modality **gates** (bias init
  ≈ open) so a strong modality can't wash out the others; combined with the presence mask.
- **Mixed memory rework** (`models/liquid.py`): the LSTM previously only pre-filtered the input
  (`LSTMCell(input_size,input_size)`, replacing `xt`) and never reached the liquid hidden state —
  i.e. added *no* long-range memory. Now `LSTMCell(input_size, hidden_size)` augments `h`
  **additively** after each cell update (the actual long-gap mechanism), and the full recurrent
  state `(h, lstm_h, c)` is carried across closed-loop steps via a new opt-in `return_state` path
  (default 2-tuple contract unchanged, so existing tests hold).

### 9e. Config / tests

- `config.py` + `configs/default.yaml`: `gain.variant` (default `efe`), `efe_samples`,
  `physio_mode`, `lnn.latent_dynamics`, `train.latent_dynamics_weight`. Fixed the
  `float(loss)` requires-grad warning in both training loops.
- `tests/test_models.py`: world-model component shapes, EFE model build + predict, latent-dynamics
  surprise, precision-vs-add physiology, and a `mixed_memory=True` **closed-loop** run.
  `tests/test_smoke.py`: parametrized over `efe` (in addition to surprise/supervised).
- Left a tiny `run_tests.sh` runner at the repo root (workaround for the classifier outage; safe
  to delete).

---

## Files created/modified

### Documentation
- `CLAUDE.md` — repo orientation (created, then updated for the package layout).
- `IMPROVEMENTS.md` — critique, §0 data reality check, resolved threads, §7 scaffold map.
- `STRATEGY.md` — novelty positioning vs prior work.
- `FINDINGS.md` — consolidated discovery digest.
- `WORKLOG.md` — this file.
- `README.md` — how to run; model variations; per-phase status table.

### Packaging / config
- `pyproject.toml`, `requirements.txt`, `.gitignore`, `conftest.py`
- `configs/default.yaml`
- `src/active_sensing/__init__.py`
- `src/active_sensing/config.py` — typed dataclass config + YAML overlay.
- `src/active_sensing/criteria.py` — torch-free cost-aware criterion.

### Data layer
- `data/parsers.py` — ring `.bin` (wraps the original parser) + Audacity labels.
- `data/loaders.py` — glasses-export + watch loaders (add per-stream `t_rel`).
- `data/sync.py` — cross-device alignment via IMU accel cross-correlation (the §0 blocker).
- `data/dataset.py` — `ArrayTimestepDataset` + `AlignedRecording` + `build_aligned_recording`.
- `data/synthetic.py` — schema-matching synthetic recordings (incl. physiology).
- `data/materialize.py` — real recordings → timestep arrays (same interface as synthetic).

### Models (centerpiece)
- `models/liquid.py` — CfC + LTC cells + `LiquidRNN` (pure torch; ncps optional).
- `models/lnn_core.py` — `ContextLNN`: liquid core + classifier + predictive head.
- `models/gain_head.py` — gain heads + supervised vs surprise/free-energy targets.
- `models/physiology.py` — PPG-arousal encoder + gating prior (Pillar B).
- `models/adapters.py` — per-modality FiLM adapters (plug-in point).
- `models/active_sensing_model.py` — configurable full assembly.

### Encoders / policy / train / eval / utils
- `encoders/{imu,vision,audio}.py` — IMU 1D-CNN, frozen DINOv2/CLIP, mel-CNN.
- `policy/__init__.py` — cost-aware hysteresis state machine.
- `train/{lnn_train,gain_train}.py` — Phase-2 LNN (modality dropout + aux predictor),
  Phase-3 gain heads (variant targets).
- `eval/{metrics,privacy,agreement,simulate,report}.py` — metrics, Hoyle privacy, gaze
  agreement, two-pass simulation, ours-vs-baselines report.
- `utils/__init__.py` (timestamps), `utils/checkpoint.py`.

### Experiments / scripts / examples
- `experiments/exp00_alignment.py` (Gate 1), `experiments/exp01_imu_sufficiency.py` (Gate 2).
- `scripts/01_extract_frames.py`, `scripts/01b_extract_audio.py`, `scripts/02_cluster_context.py`,
  `scripts/03_train.py`, `scripts/06_evaluate.py`, `scripts/run_pipeline.py`.
- `examples/quickstart_model.py`.

### Tests
- `tests/test_core_logic.py`, `tests/test_labels.py`, `tests/test_parser.py`,
  `tests/test_models.py`, `tests/test_smoke.py`, `tests/test_materialize.py`.

---

## Key decisions

1. **Self-contained liquid networks** (CfC/LTC in pure torch; ncps optional) — usable by others,
   testable, deployment-friendly.
2. **Surprise/free-energy sensing** as the headline criterion; supervised CE-gap kept as a baseline.
3. **Physiology (PPG arousal) promoted** from an ablation to a core arm (Pillar B).
4. **Cost-aware gating** `gain − λ·cost > θ`, not bare thresholding.
5. **Synthetic = real interface**: both flow through `ArrayTimestepDataset`, so the model is
   runnable now and real data swaps in unchanged.
6. **Fail-fast alignment**; **lazy heavy imports** (package + light tests run on a bare env).
7. **IMU-sufficiency probe is the first gate** — the whole framework depends on it.

---

## Verification status

- Syntax: all files compiled clean (`py_compile`) up to Phase 7; Phase-8 files written under the
  "implement, compile later" instruction and **not yet compiled**.
- Tests: 12 dependency-light tests **passed** on real p1 data (Phase 6). Torch-dependent model +
  smoke tests are **written but not yet run** (Bash classifier outage, then user opted to compile
  at the end).
- **Phase 9**: a torch venv exists (`.venv_test`, torch 2.12 / numpy 2.4). At the start of Phase 9
  the suite was **32 passed / 2 failed** — the 2 failures were the below-chance smoke tests caused
  by fix 9a-1. After the Phase-9 edits the Bash safety classifier went down for non-trivial
  commands, so the post-fix suite is **written but not re-run**. Expected: the 2 smoke failures
  resolved by 9a-1; new Phase-9 tests cover the added mechanisms. **Not claimed: that the Phase-9
  torch tests pass.**
- Entry points for the user's compile/verify run:
  `pytest -q` (or `sh run_tests.sh -q`) and `python examples/quickstart_model.py`.

## Git

- `git init` on `main`; commits: scaffold + critique, STRATEGY, FINDINGS. Phase 7–8 changes are
  **uncommitted** (pending the user's compile/verify). Large/private data is git-ignored.

## Open questions (empirical, for the user)

- Run the IMU-sufficiency probe on real `p1` (HIGH-risk gate).
- Validate the watch↔glasses alignment using the 3 Audacity sync markers (glasses-side counterpart?).
- Locate the interaction/attention logs (absent from `p1`).
- Confirm `p1` provenance (`P3_Borislav` reference).
- PPG quality at 25 Hz under motion → is the arousal prior (Pillar B) viable?
- Pick K for context clusters via the validation sweep.

---

## Next steps (after Phase 9)

### Immediate — verify & commit
1. **Run the suite**: `pytest -q` (or `sh run_tests.sh -q`) and `python examples/quickstart_model.py`.
   Confirm the 2 smoke failures are gone and the new EFE / latent-dynamics / closed-loop tests pass.
   If anything fails, the likely suspects are BatchNorm-on-tiny-batches in the per-step closed loop
   (sim sets `eval()`, so should be fine) and the EFE smoke learning threshold.
2. **Commit** Phase 7–9 (still uncommitted): scaffold+models, then a focused Phase-9 commit
   ("expected-free-energy world model + correctness fixes").

### Short term — make the new mechanisms earn their place (synthetic first, then p1)
3. **Ablation harness**: a single run comparing `variant ∈ {efe, surprise, supervised}` × physiology
   {off, add, precision} at matched duty cycle → accuracy + duty-cycle table. This is experiment
   #1/#2 from `STRATEGY.md §7`; wire it into `eval/report.py`.
4. **EFE calibration**: check that `expected_information_gain` ranks modalities sensibly on synthetic
   (camera > audio, by construction `vision_sep > audio_sep`). If the posterior surrogate underfits,
   raise its width or add a short joint fine-tune of obs-model+surrogate.
5. **Use the intrinsic surprise online**: currently `latent_surprise` is trained + exposed but not
   fed into gating. Add it as an optional prior-uncertainty term in the EFE (or as a cheap fallback
   gate) and ablate whether it helps around context transitions.
6. **Tune EFE cost/thresholds** so duty cycles land in a reportable range; expose `efe_samples`
   vs latency/quality trade-off.

### Medium term — close the remaining STRATEGY gaps
7. **Context-dependent privacy cost (D1)**: make `criteria.cost_adjusted_gain` take the predicted
   context cluster so sensitive clusters cost more; sweep to plot the **privacy–utility frontier**
   (accuracy vs sensitive-context exposure). Currently cost is a flat per-modality dict.
8. **Energy model (D2)**: add per-modality mJ accounting (accel ≪ gyro ≪ camera/audio) to
   `eval/metrics.py` so duty cycle converts to Joules — the credibility multiplier for reviewers.
9. **Long-gap stress test**: synthetic recordings with minute-long modality blackouts to validate
   the reworked mixed-memory + CfC log-time gate actually retain context (the §3 risk).

### Larger / follow-up (hold for a second paper, per STRATEGY §4)
10. Online test-time adaptation (free self-supervised label when a sensor fires).
11. Counterfactual/causal gain via latent rollout.
12. ncps-backend parity check for the closed-loop `return_state` path (native is the default;
    ncps round-trips its own hidden state, untested under the new per-step loop).

### Known limitations introduced this session (track these)
- The closed-loop sim now runs a Python loop with two forwards per timestep — fine for offline
  eval, slower than the old vectorized two-pass; not a problem at p1 scale.
- EFE's posterior surrogate is trained on the *raw* modality embedding while the true forward uses
  the *gated* embedding — coherent (the gate is deterministic from the embedding, so learnable) but
  worth a sanity check that the surrogate matches the full model's IMU+m beliefs.
- `models/adapters.py` FiLM conditioning on state is still dead code in the full-sequence path
  (`state=None` is always passed in `fuse`); harmless, but either wire per-step state or drop it.
