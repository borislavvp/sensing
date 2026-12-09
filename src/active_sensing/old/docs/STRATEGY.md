# Research Strategy: Strengthening the Contribution

> Companion to `IMPROVEMENTS.md` (which fixes the *plan*). This doc is about the *idea* —
> how to make it novel and defensible at a top venue (IMWUT/UbiComp), given what already
> exists. Living document.
>
> Created 2026-06-21.

## TL;DR — the one-line repositioning

The current pitch — *"IMU-driven active sensing that turns the camera on only when an
information-gain head says it's worth it"* — is **no longer novel on its own**: a 2025 paper
(**EgoAdapt**) already learns a policy to switch egocentric modalities on/off for efficiency.
To be a contribution rather than a re-implementation, move from an **engineering policy** to a
**principled, self-supervised theory of when a wearable should attend**, and exploit a data
asset nobody else uses (PPG/physiology). Proposed reframing:

> **Surprise-driven, physiology-aware active sensing** — a wearable maintains a continuous
> *predictive world-model* of context from always-on cheap signals (IMU **+ PPG**), and
> activates expensive/private sensors when the *expected reduction in prediction error*
> (expected free energy) exceeds a **context-dependent privacy cost**.

Two genuinely novel pillars + two supporting contributions, detailed below.

---

## 1. Competitive landscape (what we're up against)

| Work | What it does | Why it threatens / differs |
|---|---|---|
| **EgoAdapt** (2506.21080) | Learned policy (TeMPLe) + cross-modal distillation that switches egocentric modalities on/off for efficiency; saliency-driven switching; tasks: active-speaker, action recog, anticipation. | **Closest competitor.** Already "learned when/what to sense, efficiently, egocentric." Our efficiency-only story is subsumed. Must differentiate on *objective* and *signals*, not on "we gate sensors." |
| **Act, Sense, Act** (2602.04600) | Non-Markovian active-perception strategies learned from large-scale egocentric human data; sensing to resolve uncertainty. | Stakes the "active perception from egocentric human data" ground. We differ by being on-body/energy-constrained and physiology-aware, not manipulation-focused. |
| Adaptive sampling-rate (ASRA; power patents) | Coarse activity → switch IMU rate (10/25/50 Hz). | These are exactly our **rule-based baseline (B2)** — hand-crafted, not learned info-gain. Cite as baseline, not competitor. |
| C-DAC (NIPS-2013, already in `src/active_sensing/old/docs/`) | Cost-sensitive Bayesian active sensing in *humans* — info gain minus behavioral cost. | Our theoretical ancestor; gives biological-plausibility framing for the cost-aware objective. |
| HAR foundation models / UniMTS | Strong IMU representations. | Encoder backbone, not a sensing policy. Use, don't compete. |

**Conclusion:** "active sensing for efficiency on egocentric multimodal" is now a crowded
2025–26 lane. We need a sharper axis of novelty.

---

## 2. The open gap (verified by search, twice)

- **No work applies active inference / the free-energy principle to adaptive duty-cycling of
  wearable sensors** (IMWUT/UbiComp or elsewhere). Predictive coding is rich in neuroscience
  and robotics but **not** connected to wearable sensing. → open theoretical lane.
- **No active-sensing-for-context work gates on physiological arousal (PPG).** Everyone gates
  on motion (IMU) or task saliency. Arousal as a sensing prior is unclaimed. → open empirical lane.
- The Multimodal Active Sensing survey explicitly names **adaptive modality selection + online
  edge learning** as open challenges. → room for a test-time-adaptation contribution.

These three gaps are the raw material for the reframing.

---

## 3. The strengthened contribution

### Pillar A — Surprise/free-energy sensing (theory; replaces the supervised gain head)

Reframe the gain head from *supervised regression to a CE-gap* into an *expected-free-energy*
criterion over a predictive world model:

- The CfC core is trained as a **predictive world model** (CPC/JEPA-style: predict the next
  latent context state from cheap signals). Its **prediction error / posterior entropy** is the
  intrinsic "surprise."
- Activate modality m when its **expected free energy** — anticipated surprise reduction minus
  cost — is high. This is the formal version of "look when you're about to be surprised."

Why this is stronger than the current formulation:
1. **Unifies sensing + prediction in one objective** (free energy), vs EgoAdapt's separate
   task-saliency policy.
2. **Self-supervised**: no need to train Model A and Model B and label CE-gaps; surprise is
   computed from the model's own predictions. Removes a brittle, expensive labeling step.
3. **Principled & citable**: precision-weighting = attention; expected free energy = explore/
   exploit. Maps onto C-DAC (already in `src/active_sensing/old/docs/`) for a biological-plausibility narrative.
4. **Novel for wearables** (confirmed gap).

Keep the supervised contrastive gain (current §5.4) as an **ablation/baseline** — show the
free-energy version matches or beats it without labels. That makes the claim safe.

### Pillar B — Physiology-aware gating (empirical; uses the unique ring/watch data)

Use **PPG-derived arousal as an always-on, cheap, privacy-preserving prior on information
gain.** Humans orient attention when salience triggers a physiological response; a wearable can
do the same. Concretely, arousal raises the prior probability that sensing is worthwhile.

- **Novelty:** prior art triggers camera on *motion*; triggering on *arousal* (disambiguated by
  IMU/context) is new and intuitive.
- **Uses the dataset's differentiator:** the ring/watch PPG subset becomes a **core arm**, not
  the optional "A5 physiology ablation." This turns a data quirk into a contribution.
- **Handles the known caveat:** arousal is ambiguous (exercise vs. stress vs. salience); the
  multimodal world-model disambiguates using IMU + context — which is precisely what we already
  build. So the caveat becomes a motivation for the architecture.

### Supporting C — Online test-time adaptation (hits a named open problem)

When the policy *does* sense, it gets a free self-supervised label (the actual observation).
Use that to **update the world model / gain online, per user, with no annotation.** Addresses the
survey's "online edge learning" open challenge and the personalization gap. Strong systems story.

### Supporting D — Privacy as an optimized objective + real energy (credibility)

- Make `cost_m` **context-dependent**: cost of looking is higher in sensitive contexts
  (bathroom/bedroom). The policy then *learns not to look* where it matters, producing a tunable
  **privacy–utility frontier** — connecting to the CHI'26 finding that people want *automatic*
  protection in sensitive contexts.
- Report **energy in milliJoules on real hardware** (the proposed ESP32-S3), not just duty
  cycle/FLOPs. Measured Joules are disproportionately convincing to wearable reviewers and let
  us beat EgoAdapt on the axis it only approximates.

---

## 4. Innovation levers, ranked

| # | Lever | Novelty | Effort | Risk | Evidence/anchor |
|---|---|---|---|---|---|
| A | Free-energy / surprise sensing objective | **High** (open gap) | High | Med (must be rigorous, not hand-wavy) | predictive-coding lit; C-DAC; CPC/JEPA |
| B | PPG-arousal gating prior | **High** (unclaimed) | Med | Med (PPG noisy at 25 Hz under motion; subset only) | stress/arousal-context lit |
| C | Online test-time adaptation | Med-High (named open) | Med | Med | active-sensing survey; fast-adaptation paper |
| D1 | Context-dependent privacy cost (learned frontier) | Med | Low | Low | CHI'26 Mind the Gap; PrivacEye |
| D2 | Real-hardware Joule reporting | Med (rare, credible) | Low-Med | Low | ASPEN <1 mW framing |
| — | Causal/counterfactual gain (latent rollout) | Med | High | High | Causal-JEPA; causal contrastive regression |

**Recommended scope for one paper:** **A + B + D1 + D2.** A and B are the headline novelty; D1
and D2 are cheap credibility multipliers. Hold C (online adaptation) and the causal-gain
variant as follow-up work — they add scope and risk without changing the core story.

---

## 5. Recommended narrative & titles

Story arc: *Always-on cameras are a privacy/energy problem → humans don't look constantly; they
look when surprised and aroused → give a wearable the same instinct: a predictive world-model
that senses on expected surprise, primed by physiology, and suppressed in private contexts →
result: large duty-cycle/energy cut at maintained accuracy, with sensing that aligns with human
attention and avoids sensitive moments.*

Candidate titles:
- *"Look When Surprised: Free-Energy Active Sensing for Privacy-Preserving Wearables"*
- *"Physiology-Aware Active Perception: When Should a Wearable Open Its Eyes?"*
- *"Sensing on Surprise: Predictive-Coding Duty-Cycling for Egocentric Wearables"*

Positioning sentence for the intro (vs EgoAdapt): *"Unlike learned task-saliency policies that
select modalities to maximize task accuracy under a budget, we derive sensing from a single
self-supervised principle — minimize expected free energy — and show that an always-on
physiological prior (PPG arousal) and a context-dependent privacy cost make the resulting policy
both more efficient and more aligned with human attention."*

---

## 6. What to de-emphasize or cut

- **Drop "novel" claims on modality dropout** — it's standard (IMPROVEMENTS.md T_missing). Cite it.
- **Don't lead with "LNN/CfC."** CfC is the right backbone but it's a *means*; leading with it
  invites "why not a Transformer?" Lead with the sensing principle; justify CfC on irregular
  sampling + energy.
- **Demote the live deployment** to a small validation of the energy claim, not a core result.
- **Reframe A5 (physiology ablation) into Pillar B** — promote it from afterthought to headline.

---

## 7. Experiments that would prove the strengthened claims

1. **Free-energy vs supervised gain (Pillar A):** same backbone, swap the activation criterion;
   show free-energy ≥ supervised CE-gap *without labels*, at equal duty cycle.
2. **Physiology ablation (Pillar B):** IMU-only gating vs IMU+PPG gating; measure duty-cycle at
   fixed accuracy and attention-event/gaze alignment. Expect PPG to help most around salient
   events.
3. **Privacy frontier (D1):** sweep the sensitive-context cost; plot accuracy vs
   sensitive-context exposure — show a Pareto improvement over EgoAdapt-style budget-only gating.
4. **Energy (D2):** mJ per hour on ESP32-S3 for always-on vs ours vs rule-based (B2).
5. **Human-alignment:** correlation of activations with gaze fixations (T5) and, if logs arrive,
   capture events — does the policy look when the human looked?

---

## 8. Risks & honest caveats

- **Pillar A rigor:** free-energy framings read as hand-wavy if the math/eval is loose. Mitigate:
  keep the supervised gain as a concrete baseline; define surprise operationally
  (entropy/prediction error); don't over-claim biological realism.
- **Pillar B data:** PPG at ~25 Hz on a finger/wrist during free motion is noisy, and only a
  *subset* of participants have ring data. Mitigate: validate on the subset, report SNR/quality,
  and treat PPG as a *prior* (soft) not a hard trigger.
- **Everything still gates on IMU sufficiency** (IMPROVEMENTS.md §1) — run that probe first; the
  predictive-world-model claim also depends on IMU carrying signal.
- **Scope creep:** A+B+D is already a full paper. Resist adding C and causal-gain now.

---

## Sources

- EgoAdapt (adaptive multisensory distillation + policy) — https://arxiv.org/pdf/2506.21080
- Act, Sense, Act (active perception from egocentric human data) — https://arxiv.org/pdf/2602.04600
- Multimodal Active Sensing (survey/overview) — https://www.emergentmind.com/topics/multimodal-active-sensing
- Real-World RL of Active Perception — https://arxiv.org/pdf/2512.01188
- Predictive coding (review) — https://arxiv.org/pdf/2107.12979
- World models & predictive coding for robotics — https://arxiv.org/pdf/2301.05832
- Deep active inference for navigation (EFE planning) — https://arxiv.org/pdf/2003.03220
- Context improves stress/arousal detection from wearables — https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9571684/
- Adaptive sampling-rate HAR on edge (ASRA; = baseline B2) — https://arxiv.org/pdf/2602.00152
- ASPEN neuromorphic always-on <1 mW framing — https://arxiv.org/pdf/2508.11689
- Causal-JEPA (counterfactual latent interventions) — https://arxiv.org/pdf/2602.11389
- Causal contrastive learning for counterfactual regression over time — https://arxiv.org/pdf/2406.00535
