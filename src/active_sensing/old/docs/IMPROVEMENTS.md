# Project Improvement Notes

> Living document. Critique of the *Modular Active Sensing* proposal (`initial.md`) against
> current best practices and literature, with concrete improvements. Updated as investigation
> continues.
>
> Last updated: 2026-06-21 (rev 4 — resolved final two data-provenance threads; added §7 scaffold map)

## How to read this

Each section is an improvement area, ordered by impact. Each carries: the problem, the
evidence from literature, and a concrete change. The **single highest-leverage move** is #1.

> **See also `STRATEGY.md`** — this file fixes the *plan* (de-risking, methodology, engineering).
> `STRATEGY.md` strengthens the *idea* (novelty/positioning vs EgoAdapt; the free-energy +
> physiology reframing). Read both: a sound plan executing an incremental idea still gets rejected.

---

## 0. Data reality check on `dataset/p1` (BLOCKER — found 2026-06-21)

Measured directly from the files, not assumed. **There is a clock problem that breaks
multimodal alignment, plus the sparse "attention events" the proposal depends on are absent in
this sample.**

### Measured sampling rates & durations

| Stream | File | Rate | Count | Duration | Clock |
|---|---|---|---|---|---|
| Watch IMU+PPG | `watch/..._parsed.csv` | **25.1 Hz** | 361,355 | **4.00 h** | ms, epoch **2024-12-31** |
| Glasses IMU | `export/imu.csv` | **103.3 Hz** | 1,185,208 | **3.19 h** | ns, epoch **2025-12-25** |
| Gaze | `export/gaze.csv` | **130.6 Hz** | 1,497,715 | 3.19 h | ns, same as glasses |
| World video | `export/world.csv` | **30 fps** | 343,951 | 3.19 h | ns, same as glasses |
| Fixations | `export/fixations.csv` | — | 25,432 | — | ns |
| Saccades | `export/saccades.csv` | — | 25,431 | — | ns |

### Problems this surfaces

1. **The two devices' clocks are ~359 days apart** (watch starts 2024-12-31, glasses start
   2025-12-25). Both are clearly *wrong wall-clock* placeholders, not a real simultaneous
   recording offset. **Timestamp-based cross-device alignment is impossible without an anchor.**
   The watch `.bin` even carries a different person's path (`P3_Borislav_raw_data`) in its JSON —
   provenance is muddled. → A synchronization protocol (shared event, clap, shake, or a recorded
   offset) is **mandatory** and must be designed into data collection. For `p1`, alignment will
   need a manual anchor (e.g. cross-correlate the two IMU magnitude signals during a shared
   motion). This is exactly what `Labels 1.txt` (3 lines, values ~134–136 — looks like seconds
   into the recording) may be for; confirm.

2. **Durations differ: watch 4.00 h vs glasses 3.19 h.** Only the overlapping window is usable;
   ~0.8 h of watch data has no glasses counterpart. Plan for partial overlap.

3. **`events.csv` contains only `recording.begin` / `recording.end`** — none of the "sparse
   attention labels (~20 photo/video/query events per session)" the proposal leans on (§6.1,
   §7.4 agreement analysis). For this participant that ground-truth channel **does not exist in
   the export**. Either it lives elsewhere (interaction logs not yet included) or the agreement
   analysis must fall back to **gaze fixations/saccades** (25k events — plentiful) as the human-
   attention proxy. The gaze-as-attention-oracle literature (see resolved thread T5) supports this.

4. **Rate mismatch is large** (25 / 103 / 130 / 30 Hz). The CfC's irregular-sampling strength is
   genuinely needed here; a fixed common grid would waste the watch stream or oversample video.

### Action

- Treat **temporal alignment as experiment #0**, before the IMU-sufficiency probe — the probe
  needs aligned (IMU, context-label) pairs and the labels come from video on the *glasses* clock.
- Add a `sync/` utility: cross-correlate glasses-IMU vs watch-IMU acceleration magnitude to
  estimate the offset, validate on a known shared motion, emit a single `offset_ns` per device.
- Clarify with the data owner: what is `Labels 1.txt`? Where are the interaction/attention logs?

---

## 1. De-risk the central assumption *first* (HIGH priority)

**Problem.** `initial.md` §11 flags as High risk: *"Does IMU contain sufficient signal for
context prediction?"* The whole framework collapses if it doesn't — yet the phase plan spends
4–6 weeks building encoders/LNN/gain-heads before answering it.

**Change.** Insert a **Phase −1 probe**. Using the one participant already present
(`dataset/p1/`): cluster the video frames into context labels, then train a *dumb* IMU→context
classifier (1D-CNN or gradient-boosted window features). If IMU-only top-1 is near chance, the
project needs rescoping in days, not weeks.

**Evidence.** HAR survey literature gives strong, simple baselines so "sufficient signal" is
well-defined:
- Towards Generalizable HAR: A Survey (2025) — https://arxiv.org/html/2508.12213v1
- HAR Using Wearables, surveying tutorial (arXiv:2411.14452) — https://arxiv.org/pdf/2411.14452

---

## 2. The gain formulation has a known better form — and a known failure mode (HIGH)

**Problem.** The contrastive gain `gain_m(t) = CE_A(t) − CE_B(t)` is essentially **expected
information gain / conditional mutual information** between modality *m* and the context label,
estimated via a loss gap. Two issues: (a) it's not framed in the established theory, (b) the
activation rule `gain_m > θ_high` ignores sensing cost.

**Change.**
- Frame the gain head as estimating **conditional MI** `I(context ; obs_m | history)` — cleaner
  story, connects to citable theory.
- Make activation cost-aware: `gain_m(t) − λ·cost_m > θ`, where `cost_m` reflects energy/privacy.
  Turns hand-tuned thresholds into a principled trade-off knob.

**Evidence.**
- Information-Driven Adaptive Sensing via Deep RL (Fisher-information reward) —
  https://arxiv.org/pdf/2010.04112
- Smart & adaptive agents for active sensing on edge (active inference, conditional MI) —
  https://arxiv.org/pdf/2501.06262
- **C-DAC** — cost-sensitive Bayesian control in human active sensing. This *is* the NIPS-2013
  paper already in `src/active_sensing/old/docs/`. It minimizes *info gain minus behavioral/energy cost*, explicitly
  arguing pure Infomax is suboptimal once costs are real —
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4253738/

---

## 3. Use a CfC explicitly — it directly answers the "long sensor gap" risk (MEDIUM)

**Problem.** `initial.md` §11 worries whether the LNN holds context across minutes-long gaps,
and uses generic "LNN" language.

**Change.** Specify the **closed-form continuous-time (CfC)** variant. Time-gated memory
retention based on elapsed time between observations; 1–5 orders of magnitude faster to train
than ODE-solver LNNs → the deployment-friendly choice for the phone-inference goal.

**Honest caveat to record.** Literature confirms CfCs handle irregular sampling and *missing
values/phases* well, but I found **no work validating CfCs for whole-modality dropout** —
exactly this use case (camera/audio entirely absent for long stretches). That is both a novelty
angle *and* a risk. The modality-dropout training (§5.3) is the right mitigation; make it a
first-class measured result.

**Evidence.**
- Closed-form Continuous-time Neural Networks (Hasani et al., arXiv:2106.13898) —
  https://arxiv.org/pdf/2106.13898

---

## 4. Unsupervised context labels are a hidden single point of failure (MEDIUM-HIGH)

**Problem.** Everything downstream — labels, gain ground-truth, every metric — depends on the
CLIP/HDBSCAN clusters being meaningful. Treated as a preprocessing step, not an experiment.

**Change.** Validate clustering as its own experiment: try DINOv2 vs CLIP, report cluster-quality
metrics (Silhouette, Calinski-Harabasz), hand-label a sample of clusters to confirm semantic
coherence, and pin K via stability analysis. Addresses the "how many K" Medium risk directly.

**Evidence / pitfalls.**
- Off-the-shelf DINO/CLIP features lock onto large background structures (dashboards, walls, sky)
  rather than hand-object interactions that define egocentric context — clusters may encode
  "indoor vs outdoor lighting," not "cooking vs meeting." https://arxiv.org/pdf/2603.13912
- Naive temporal smoothing collapses distinct contexts together — relevant because the
  "fragmentation score" metric implicitly rewards smoothness.
  https://arxiv.org/pdf/1801.08100 ; https://arxiv.org/html/2506.21785
- Unsupervised cluster-quality metrics (Silhouette, Calinski-Harabasz) —
  https://arxiv.org/html/2509.21595v1

---

## 5. Don't reinvent baselines — and fix the gyroscope-power assumption (MEDIUM)

**Problem.** The "always-on IMU is cheap" framing is too coarse, and learned-policy baselines
are missing.

**Change.**
- Distinguish accelerometer (can be ultra-low-power) from gyroscope (**power comparable to a
  processor/radio**). Keeps the energy motivation credible.
- Add learned-policy baselines (RL / active-inference) so reviewers don't ask "why not RL?"

**Evidence.**
- Sensor power asymmetry; cheap-sensor-triggers-expensive-sensor gating —
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7146308/
- Learned-policy comparators — https://arxiv.org/pdf/2010.04112 ;
  https://arxiv.org/pdf/2501.06262

---

## 6. Engineering / reproducibility gaps (cheap, high credibility payoff)

- **No dependency manifest / env spec.** Add `requirements.txt` / `environment.yml` (numpy,
  scipy, torch, CLIP, HDBSCAN). The parser currently hides numpy/scipy behind lazy imports to
  survive missing deps — pin them instead.
- **No version control.** No `.git` here yet — `git init` so proposal + code are tracked.
- **No data alignment utility.** Biggest Phase-0 engineering risk is the timestamp mismatch:
  glasses are **ns/UTC**, watch is **ms/CST**, and there are two independent IMU streams. Write
  and test the alignment function early — it underlies every multimodal sample.
- **No parser tests.** It silently returns `[]` on unrecognized formats. One golden-file test
  against `dataset/p1` would catch regressions.

---

## Recommended sequence

1. (#1) IMU-sufficiency probe on `p1` — a few days, green-lights or kills the framework.
2. (#6) Alignment helper + env manifest + git init — unblocks all multimodal work.
3. (#4) Validate clustering pipeline as an experiment.
4. (#2, #3) Refine gain formulation (cost-aware MI) and commit to CfC.
5. (#5) Round out baselines.

Everything after #1 is only worth doing if #1 passes.

---

## 7. Implementation scaffold (built 2026-06-21)

A runnable skeleton now implements this plan. Status: contracts + data layer + policy +
metrics + the two decision gates are **implemented and tested** (12 tests pass on real p1
data); heavy ML steps are wired stubs marked with `NotImplementedError`.

| Area | Module | State |
|---|---|---|
| Config (typed + YAML) | `src/active_sensing/config.py` | ✅ tested |
| Ring/label parsing | `data/parsers.py` | ✅ tested |
| Stream loaders (+ `t_rel`) | `data/loaders.py` | ✅ |
| **Cross-device sync (§0)** | `data/sync.py` | ✅ accel cross-correlation |
| Aligned Dataset contract | `data/dataset.py` | ✅ `ArrayTimestepDataset` (synthetic now / cached later) |
| Synthetic data path | `data/synthetic.py` | ✅ schema-matching; runs the whole pipeline w/o real data |
| **Context clustering (§4)** | `context/__init__.py` | ✅ clustering + silhouette gate + K sweep |
| Encoders | `encoders/{imu,vision,audio}.py` | ✅ modules; vision frozen DINOv2/CLIP |
| **Liquid core (§3)** | `models/liquid.py` | ✅ self-contained CfC + LTC + LiquidRNN (pure torch; ncps optional) |
| Context core + world model | `models/lnn_core.py` | ✅ ContextLNN: classifier + predictive head |
| **Gain variants (§2, Pillar A)** | `models/gain_head.py` | ✅ supervised CE-gap + surprise/free-energy targets |
| **Physiology gate (Pillar B)** | `models/physiology.py` | ✅ PPG-arousal encoder + prior |
| Adapters / full model | `models/{adapters,active_sensing_model}.py` | ✅ configurable assembly |
| Hysteresis policy (§4.1) | `policy/__init__.py` | ✅ tested |
| Training loops | `train/{lnn,gain}_train.py` | ✅ runnable (modality dropout + aux predictor; variant targets) |
| Metrics / privacy / agreement | `eval/{metrics,privacy,agreement}.py` | ✅ tested |
| Offline simulation (§7.1) | `eval/simulate.py` | ✅ runnable two-pass closed-loop + baselines |
| Gate experiments | `experiments/exp00_alignment.py`, `exp01_imu_sufficiency.py` | ✅ runnable |
| Usage example | `examples/quickstart_model.py` | ✅ standalone demo |
| Orchestrator | `scripts/run_pipeline.py` | ✅ gated |

The model is now fully implemented with the discussed variations (CfC/LTC, supervised vs
surprise/free-energy sensing, physiology gating) and runs end-to-end on synthetic data
(`examples/quickstart_model.py`). The **real-data path is also implemented**: frame extraction
(`scripts/01_extract_frames.py`, PyAV), optional audio (`scripts/01b_extract_audio.py`),
embedding+clustering (`scripts/02_cluster_context.py`), and `data/materialize.py` which builds the
timestep arrays from aligned streams + Phase-0 caches behind the *same* `ArrayTimestepDataset`
interface as synthetic. Train/evaluate entry points: `scripts/03_train.py` (`--synthetic` or
`--participant`) and `scripts/06_evaluate.py` (ours vs baselines table). Nothing is left stubbed;
remaining work is empirical (run the gates on real `p1`, tune K/thresholds), not structural.

---

## Resolved threads (investigation log)

**T3 — CfC implementation is off-the-shelf and mature.** Use the **`ncps`** library
(`pip install ncps`, v1.0.1; PyTorch + Keras), maintained by the original LTC/CfC authors
(mlech26l). It exposes `ncps.torch.CfC(input_size, units, ...)` as a drop-in `nn.Module` RNN, plus
LTC and sparse `AutoNCP` wirings. Relevant knobs for this project:
- `mixed_memory=True` — augments with an LSTM-style memory cell for **long-term dependencies**
  (directly relevant to the long-sensor-gap risk, §3).
- `batch_first`, `return_sequences`, `proj_size` (built-in output projection).
- `backbone_units` / `backbone_layers` — the shared backbone before the f/g/h heads.
Reference research code: `github.com/raminmh/CfC` (incl. `train_physio.py` on PhysioNet 2012, a
good template since it's irregularly-sampled clinical time series). Docs: `ncps.readthedocs.io`.
→ **No need to implement the core model.** Effort goes into the input adapters, gain heads, and
the modality-dropout training loop. Add `ncps` to the dependency manifest (§6).
Sources: https://github.com/mlech26l/ncps · https://github.com/raminmh/CfC · https://ncps.readthedocs.io/en/latest/api/torch.html

**T5 — Gaze is a defensible "free" attention oracle, with theory behind it.** Fixations are
information-seeking actions, not passive snapshots, and the information *value* of a fixation can
be quantified information-theoretically (active information storage / mutual information over
scanpaths). This supports using gaze fixation/dwell as the human-attention signal for the
agreement analysis (§7.4) — especially important given §0.3, where the explicit photo/video
events are missing from `p1`. Caveat: gaze reflects *foveal attention*, which is related to but
not identical to *information gain for context*; frame it as a correlate, not ground truth.
Sources: scanpath predictability via active information storage —
https://arxiv.org/pdf/2012.11447 · fixational eye movements as active sensing —
https://www.pnas.org/doi/10.1073/pnas.2416266122 · fixation-guided active perception in robotics —
https://arxiv.org/html/2606.20491v1

**T_missing — Whole-modality dropout is a well-studied robustness technique; the novelty is the
continuous-time + active-sensing combination.** Plain modality dropout (randomly excluding
modalities during training) is the standard, validated way to make a model degrade gracefully
when a sensor is absent — so §5.3 of the proposal rests on solid ground. But it has a documented
trade-off: **excessive dropout induces "modality bias"** (over-relying on the cheap modality,
hurting full-data performance), mitigated by knowledge distillation or modulated adapters. Two
direct hits for this project:
- **MMG-Ego4D** studies *missing-modality* generalization on exactly **video + audio + IMU** from
  Ego4D — a near-perfect external benchmark and baseline source for the modality-dropout claims.
- A 2024 survey ("Deep Multimodal Learning with Missing Modality", 315 papers) is the entry point.
What I did *not* find: published validation of continuous-time/CfC models under **whole-modality**
dropout (vs. missing values within a stream). So the novelty claim narrows usefully to: *"active,
cost-aware sensor gating on top of a continuous-time backbone trained with modality dropout"* —
the gating policy is the contribution, not the dropout itself. Set expectations accordingly and
cite the dropout literature rather than claiming it as novel.
Sources: modality-dropout overview — https://www.emergentmind.com/topics/modality-dropout ·
missing-modality survey — https://arxiv.org/html/2409.07825v3 · parameter-efficient adaptation
(TPAMI 2024) — https://arxiv.org/html/2310.03986v3

**T_ego — Ego4D / Ego-Exo4D are the external-validity anchors (and a pretraining source).** Both
are multimodal egocentric (video + audio + IMU + gaze) at scale. **Ego4D** = 3,670 h unscripted
*daily-life* activity, 931 participants — the right match for "context understanding" and the
parent of MMG-Ego4D. **Ego-Exo4D** = skilled-activity, ego+exo, Aria glasses with 7-channel
audio + IMU + gaze — richer sync but narrower domain. Use these to (a) sanity-check that the
private dataset's modalities/rates are conventional, (b) optionally pretrain the IMU encoder, and
(c) provide a public benchmark so results aren't solely on an unreleased dataset (mitigates the
"dataset under review" timing risk in `initial.md` §6.3). Note Ego4D/Aria provide *time-aligned*
streams — a reminder that the §0 clock mismatch in `p1` is a fixable collection issue, not inherent.
Sources: Ego4D — https://ego4d-data.org/ · Ego-Exo4D — https://arxiv.org/abs/2311.18259

**T_privacy — Operationalize the privacy metric with the Hoyle frame-sensitivity factors.** No
single named scalar "privacy exposure" metric exists in the literature, so the proposal's
"sensitive context exposure" (§7.2) needs a concrete definition. The standard feature set for
scoring a first-person frame's sensitivity (Hoyle et al., lifeloggers) is: **presence/number of
people, sensitive objects (screens, documents, cards), location, time, and activity**. Build the
metric as: fraction of camera-active time whose frames score "sensitive" on these factors —
ideally cross-referenced to context clusters that map to sensitive locations (bathroom, bedroom).
Recent CHI 2026 work ("Mind the Gap") frames exposure as a wearer–bystander gap and finds 65–90%
of bystanders want *automatic* protection in sensitive contexts (gyms, changing rooms) — strong
motivation framing. PrivacEye is the closest system precedent (auto camera shutter on
privacy-sensitive context detection) and an obvious related-work citation / baseline.
Sources: Mind the Gap (CHI 2026) — https://arxiv.org/abs/2603.04930 · lifelogger privacy factors
(Hoyle et al.) — https://www.researchgate.net/publication/287193309 · PrivacEye —
https://arxiv.org/pdf/1801.04457

---

## Open threads still to investigate

- [x] ~~Concrete CfC implementation options~~ → **T3 resolved**: use `ncps` library.
- [x] ~~Whole-modality dropout with continuous-time models (novelty check)~~ → **T_missing resolved**: dropout is standard; novelty = the cost-aware gating, not the dropout. MMG-Ego4D is the benchmark.
- [x] ~~Standard egocentric datasets/benchmarks~~ → **T_ego resolved**: Ego4D (daily-life) + Ego-Exo4D (Aria, time-aligned) for external validity / IMU pretraining.
- [x] ~~Privacy-metric precedent~~ → **T_privacy resolved**: use Hoyle frame-sensitivity factors; PrivacEye as system precedent.
- [x] ~~Gaze as a "free" attention oracle~~ → **T5 resolved**: defensible correlate, theory exists.
- [x] ~~Sampling-rate reality check~~ → **resolved in §0**: 25/103/130/30 Hz; clock-mismatch BLOCKER found.
- [x] ~~What is `watch/Labels 1.txt`~~ → **T_labels resolved**: it's an **Audacity label track** (TSV `start⇥end⇥label`) over the 6-ch IMU WAV (100 Hz, 14395 s = watch duration). Three zero-width markers at 134.54 / 135.28 / 136.10 s — almost certainly **manual sync-event markers** (the cross-device alignment anchor §0 said was mandatory). → primary candidate anchor for watch↔glasses alignment; confirm a matching event exists on the glasses side.
- [x] ~~Where are the interaction/attention logs?~~ → **T_attn resolved (negative)**: nowhere in the repo. Only files present are the glasses `export/*` and watch `*parsed*` + labels. `events.csv` = begin/end only. → attention ground-truth must come from **gaze** (T5) for now; request logs from data owner.
- [ ] PPG utility: does the watch PPG/temp stream add context signal, or is it only for the physiology ablation (A5)?
- [ ] PPG utility: does the watch PPG/temp stream add context signal, or is it only for the physiology ablation (A5)?

## Sources (master list)

- Generalizable HAR survey (2025) — https://arxiv.org/html/2508.12213v1
- HAR wearables tutorial — https://arxiv.org/pdf/2411.14452
- Awesome-IMU-Sensing — https://github.com/rh20624/Awesome-IMU-Sensing
- Info-driven adaptive sensing (RL) — https://arxiv.org/pdf/2010.04112
- Active sensing on edge devices — https://arxiv.org/pdf/2501.06262
- C-DAC cost-sensitive active sensing — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4253738/
- CfC neural networks — https://arxiv.org/pdf/2106.13898
- Stable egocentric representations — https://arxiv.org/pdf/2603.13912
- DINOv3 vs V-JEPA2 clustering — https://arxiv.org/html/2509.21595v1
- Temporal coherence pitfalls — https://arxiv.org/pdf/1801.08100
- TAC-SUM egocentric clustering — https://arxiv.org/html/2506.21785
- On-board wearable classification / power — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7146308/
- ncps library (LTC/CfC, PyTorch) — https://github.com/mlech26l/ncps
- CfC reference research code — https://github.com/raminmh/CfC
- Modality dropout overview — https://www.emergentmind.com/topics/modality-dropout
- Missing-modality survey (2024, 315 papers) — https://arxiv.org/html/2409.07825v3
- Robust multimodal via parameter-efficient adaptation (TPAMI 2024) — https://arxiv.org/html/2310.03986v3
- Ego4D — https://ego4d-data.org/
- Ego-Exo4D — https://arxiv.org/abs/2311.18259
- Scanpath predictability / active information storage — https://arxiv.org/pdf/2012.11447
- Fixational eye movements as active sensing (PNAS) — https://www.pnas.org/doi/10.1073/pnas.2416266122
- Fixation-guided active perception in robotics — https://arxiv.org/html/2606.20491v1
- Mind the Gap, camera-glasses privacy (CHI 2026) — https://arxiv.org/abs/2603.04930
- Lifelogger privacy factors (Hoyle et al.) — https://www.researchgate.net/publication/287193309
- PrivacEye — https://arxiv.org/pdf/1801.04457
