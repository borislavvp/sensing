# Findings Digest

> Single consolidated record of everything material discovered this session. The executive
> summary; deeper treatment lives in `IMPROVEMENTS.md` (plan) and `STRATEGY.md` (novelty).
>
> Compiled 2026-06-21.

---

## A. Data forensics — facts measured directly from `dataset/p1`

These were measured from the files, not assumed. They change the plan.

### Sampling rates & durations
| Stream | File | Rate | Count | Duration | Clock |
|---|---|---|---|---|---|
| Watch IMU+PPG | `watch/..._parsed.csv` | 25.1 Hz | 361,355 | 4.00 h | ms, epoch **2024-12-31** |
| Glasses IMU | `export/imu.csv` | 103.3 Hz | 1,185,208 | 3.19 h | ns, epoch **2025-12-25** |
| Gaze | `export/gaze.csv` | 130.6 Hz | 1,497,715 | 3.19 h | ns |
| World video | `export/world.csv` | 30 fps | 343,951 | 3.19 h | ns |
| Fixations | `export/fixations.csv` | — | 25,432 | — | ns |
| Saccades | `export/saccades.csv` | — | 25,431 | — | ns |

### Critical problems uncovered
1. **Clock mismatch = BLOCKER.** Watch and glasses RTCs are **~359 days apart** and both are
   placeholder wall-clocks. **Absolute timestamps cannot align the two devices.** Alignment must
   come from a shared-motion anchor. → fail-fast `data/sync.py` (IMU accel cross-correlation).
2. **Duration mismatch.** Watch 4.00 h vs glasses 3.19 h → only the overlap (~3.19 h) is usable.
3. **Attention events are absent.** `events.csv` has only `recording.begin`/`recording.end` —
   none of the "~20 photo/video/query events per session" the proposal's agreement analysis
   relies on. → fall back to **gaze fixations** (25k events) as the attention oracle.
4. **Provenance is muddled.** The watch JSON's internal `file_path` references
   `P3_Borislav_raw_data` — a different participant label than `p1`. Confirm with the data owner.
5. **`watch/Labels 1.txt` = Audacity sync markers.** TSV `start⇥end⇥label`; 3 zero-width markers
   at **134.54 / 135.28 / 136.10 s** over the 6-ch IMU WAV (100 Hz, 14395 s = watch duration).
   Almost certainly the **manual cross-device alignment anchor** — the key to fixing problem #1.

### Environment
Python 3.13; **none of numpy/scipy/pandas/sklearn/torch installed** (only `pyyaml`). → package
written to import lazily; tests run on a bare env. A proper venv + `requirements.txt` is needed.

---

## B. Literature verdicts (what's settled, one line each)

| Topic | Verdict | Anchor |
|---|---|---|
| **CfC backbone** | Use the mature `ncps` library; `mixed_memory=True` targets the long-gap risk. Don't implement the model. | Hasani et al. 2106.13898; mlech26l/ncps |
| **Long sensor gaps** | CfC's time-gated memory natively handles irregular sampling + missing *values*; **whole-modality** dropout for continuous-time models is **unvalidated** → a novelty edge + a risk. | CfC paper; missing-modality survey 2409.07825 |
| **Modality dropout** | Standard, validated technique — so §5.3 is sound, but **not novel**; cite it. Excess dropout causes "modality bias." | modality-dropout overview; TPAMI 2310.03986 |
| **Gain formulation** | The CE-gap = an estimator of conditional mutual information. Better framed as such, and made **cost-aware** (`gain − λ·cost > θ`), not bare thresholding. | C-DAC PMC4253738 (already in `src/active_sensing/old/docs/`); RL info-gain 2010.04112 |
| **Context clustering** | Treat as a *validated experiment*: off-the-shelf DINO/CLIP can lock onto background not hand-object interactions; temporal smoothing collapses contexts; gate on silhouette/CH; pin K by stability. | egocentric repr 2603.13912; temporal-coherence pitfalls 1801.08100; DINOv3/V-JEPA2 2509.21595 |
| **Gaze as attention oracle** | Defensible *correlate* of information-seeking (not ground truth); information value of fixations is quantifiable. | scanpath AIS 2012.11447; PNAS FEM 2416266122 |
| **Privacy metric** | No standard scalar exists; build one from Hoyle frame-sensitivity factors (people/objects/location/time/activity); PrivacEye is the system precedent. | Hoyle et al.; Mind the Gap CHI'26 2603.04930; PrivacEye 1801.04457 |
| **Sensor power** | Accelerometer can be ultra-low-power but **gyroscope draws ~processor/radio-level power** — "always-on IMU is cheap" must distinguish the two. | on-board wearable classification PMC7146308 |
| **External datasets** | Ego4D (daily-life) + Ego-Exo4D (Aria, time-aligned) for external validity / IMU pretraining; **MMG-Ego4D** does missing-modality on exactly video+audio+IMU. | ego4d-data.org; Ego-Exo4D 2311.18259 |

---

## C. Competitive landscape & the novelty problem

- **The plain idea is no longer novel.** **EgoAdapt** (2506.21080, 2025) already learns a policy
  to switch egocentric modalities on/off for efficiency. "Active sensing for egocentric
  efficiency" is a crowded 2025–26 lane (also Act-Sense-Act 2602.04600).
- **Two verified open gaps** (searched twice each, none found):
  1. **No one applies active inference / free-energy to wearable sensor duty-cycling.**
  2. **No active-sensing-for-context work gates on physiological arousal (PPG).**
- **Recommended reframing** (→ `STRATEGY.md`): *"surprise-driven, physiology-aware active
  sensing"* — a predictive world-model that senses on **expected free energy**, primed by a
  **PPG-arousal prior**, suppressed by a **context-dependent privacy cost**, with energy reported
  in **milliJoules on real hardware**. Keep the supervised contrastive gain as an ablation.
- **Caveats:** free-energy framings must be operationally rigorous (define surprise as
  entropy/prediction error); PPG at ~25 Hz under motion is noisy and only a *subset* has it.

---

## D. Key technical decisions taken

1. **Alignment is fail-fast** — downstream refuses to build on an untrusted offset (a bad offset
   silently corrupts every label).
2. **Everything is gated on the IMU-sufficiency probe** (`exp01`) — run before building Phase 2.
   The entire framework (and the world-model reframing) depends on IMU carrying context signal.
3. **CfC via `ncps`**, not a hand-rolled LNN; lead the paper with the *sensing principle*, not the
   backbone (avoids "why not a Transformer?").
4. **Clustering validated, not assumed** (silhouette gate + K sweep).
5. **Lazy heavy imports** so the package + tests run on a bare environment.
6. **Privacy in the objective**, not just measured post-hoc (context-dependent cost).

---

## E. What was built (committed on `main`)

- `IMPROVEMENTS.md` — critique + prioritized plan + §0 data reality check + scaffold map.
- `STRATEGY.md` — novelty positioning vs EgoAdapt; the free-energy + physiology reframing.
- **Self-contained liquid networks** (`models/liquid.py`): CfC + LTC cells + LiquidRNN in pure
  PyTorch (ncps optional), with per-step timespans and mixed-memory. The reusable centerpiece.
- **Model variations implemented**: supervised CE-gap vs surprise/free-energy gain
  (`models/gain_head.py`), physiology-aware PPG-arousal gating (`models/physiology.py`),
  predictive world-model head (`models/lnn_core.py`), cost-aware hysteresis policy.
- **Runs end-to-end with no real data**: `data/synthetic.py` (schema-matching generator) +
  `ArrayTimestepDataset`; training loops; two-pass closed-loop `eval/simulate.py`; metrics /
  privacy / agreement / report table. Demo: `examples/quickstart_model.py`.
- **Real-data path implemented too**: `scripts/01_extract_frames.py` (PyAV),
  `scripts/01b_extract_audio.py`, `scripts/02_cluster_context.py` (DINOv2/CLIP + validation),
  `data/materialize.py` (same `ArrayTimestepDataset` interface), `scripts/03_train.py`,
  `scripts/06_evaluate.py`, checkpointing.
- Two decision-gate experiments (`exp00` alignment, `exp01` IMU-sufficiency) + orchestrator.
- Tests written: logic, labels, parser, **grad-checked model tests**, **end-to-end smoke**,
  materialize helpers. (12 light tests previously verified; torch tests pending a compile/run.)
- `git init` + commits; large/private data git-ignored.

---

## F. Open questions still outstanding

- [ ] Does IMU alone carry context signal? (run `exp01` — HIGH-risk gate for everything).
- [ ] Does a glasses-side counterpart exist for the 3 watch sync markers? (needed to validate alignment).
- [ ] Where are the interaction/attention logs? (absent from `p1`; request from data owner).
- [ ] Provenance: why does the watch JSON reference `P3_Borislav`? Is `p1` one person or merged?
- [ ] PPG quality at 25 Hz under free motion — is the arousal-prior (Pillar B) viable on this data?
- [ ] How many context clusters K are meaningful? (clustering validation experiment).

---

## G. Master source list

Data/methods: HAR survey 2508.12213 · HAR tutorial 2411.14452 · ncps github.com/mlech26l/ncps ·
CfC 2106.13898 · missing-modality survey 2409.07825 · TPAMI adaptation 2310.03986 ·
C-DAC PMC4253738 · RL info-gain 2010.04112 · active-sensing edge 2501.06262 ·
egocentric repr 2603.13912 · temporal-coherence 1801.08100 · DINOv3/V-JEPA2 2509.21595 ·
scanpath AIS 2012.11447 · PNAS FEM 2416266122 · Hoyle lifeloggers · Mind the Gap 2603.04930 ·
PrivacEye 1801.04457 · on-board wearable PMC7146308 · Ego4D ego4d-data.org · Ego-Exo4D 2311.18259.
Strategy: EgoAdapt 2506.21080 · Act-Sense-Act 2602.04600 · active-sensing survey (emergentmind) ·
real-world RL active perception 2512.01188 · predictive coding 2107.12979 · world models 2301.05832 ·
deep active inference 2003.03220 · stress-context PMC9571684 · ASRA edge HAR 2602.00152 ·
ASPEN 2508.11689 · Causal-JEPA 2602.11389 · causal contrastive regression 2406.00535.
(Full URLs in `IMPROVEMENTS.md` and `STRATEGY.md`.)
