# EgoIntrospect Context Annotation & Grounded QA Benchmark

**Version:** 1.0 — implementation requirements (proposed research protocol)  
**Date:** 2026-12-02  
**Status:** Design specification; not an existing EgoIntrospect annotation format  
**Primary use:** Human-verifiable benchmark for privacy- and energy-aware selective multimodal sensing  
**Initial scope:** One 20–30-minute pilot recording; scale only after validating effort and annotation quality

---

## 1. Purpose and scientific boundaries

### 1.1 Objective

Construct a benchmark measuring **how much verifiable everyday contextual information** a sensing policy preserves when it selectively acquires visual and audio observations. The same benchmark must support comparisons with periodic, random, heuristic, ProAgent-style, and full-sensing conditions, together with privacy and energy measurements.

The benchmark must distinguish:

1. **Observable everyday context (observer-derived):** what independent annotators can verify from video/audio, irrespective of the wearer's reported interests.
2. **Participant-expressed relevance (participant-derived):** moments, objects, requests, memories, and feelings that the wearer explicitly annotated in EgoIntrospect.
3. **Verified factual content (common evaluation target):** individual, evidence-grounded facts and questions extracted from either source, including facts linked to both sources.

**Do not force the original participant annotations and new observer annotations into the same raw format.** Standardize their **derived facts, evidence references, and benchmark questions**, while preserving source-specific attributes and traceability.

### 1.2 Research questions

- **RQ1 — Context coverage:** How reliably can full-recording VLM/audio-assisted annotation produce accurate, complete event/fact references after human review?
- **RQ2 — Perspective complementarity:** What factual information is identified only by external observers, only through participant-marked moments, or by both?
- **RQ3 — Annotation efficiency:** Does model-assisted annotation reduce human effort without systematically omitting short interactions, ordinary activities, environmental changes, or speech topics?
- **RQ4 — Downstream sensing:** At matched sensing budgets, how well do selective sensing policies reconstruct the verified facts and answer grounded questions?

The annotation project is primarily responsible for RQ1–RQ3 and for delivering reference data for RQ4. The selective sensing controller itself is outside the annotation pipeline.

### 1.3 Non-goals

- No attempt to infer private intentions, emotions, motivations, or personal importance from video alone.
- No requirement to exhaustively caption every frame or annotate every visible object.
- No assumption that existing EgoIntrospect questions provide dense, general everyday-context ground truth.
- No use of full-video LLM-generated summaries as unquestioned ground truth.
- No scoring of participant-preferred responses as observable facts unless their underlying environmental claims are independently verified.
- No real-time on-device implementation in the annotation phase; offline cloud processing is permitted only with approved data access.

### 1.4 Foundational references

- EgoIntrospect paper, especially Appendix A (Tasks 1.1–3.2) and Appendix B (transcripts and commands): https://arxiv.org/html/2605.17262
- EgoIntrospect project: https://ego-introspect.github.io/
- Ego4D annotation guidelines: https://ego4d-data.org/docs/data/annotation-guidelines/
- Ego4D annotation schemas: https://ego4d-data.org/docs/data/annotations-schemas/
- Ego4D Hands and Objects: https://ego4d-data.org/docs/benchmarks/hands-and-objects/

**Implementation note:** Existing dataset exports must be inspected before implementing import adapters. The field names below are **our proposed normalized fields**, not a claim about literal raw EgoIntrospect JSON keys.

---

## 2. Overall process and data separation

```mermaid
flowchart TD
  RAW[Full synchronized recording: video + audio] --> VIS[Frame/clip preprocessing]
  RAW --> AUD[Timestamped speech + acoustic-event processing]
  VIS --> VLM[VLM visual candidate annotations]
  AUD --> AUDIO[Audio/topic candidate annotations]
  VLM --> OBS[Observer event proposals]
  AUDIO --> OBS
  OBS --> HR[Blind external-observer human review]
  HR --> SAL[Observer salience rating]

  ORIG[Original participant annotations: Tasks 1.1–3.2] --> ADAPT[Six task-specific extraction adapters]
  ADAPT --> PC[Participant-grounded candidate facts]

  SAL --> ALIGN[Evidence review + event alignment]
  PC --> ALIGN
  RAW --> ALIGN
  ALIGN --> FACT[Verified atomic contextual facts]
  FACT --> QGEN[Generate factual QA candidates]
  QGEN --> QAUDIT[Independent human QA audit]
  QAUDIT --> GOLD[Frozen reference: events + facts + QA + source tags]

  GOLD --> EVAL[Downstream selective-sensing evaluation]
```

### 2.1 Information firewall (mandatory)

- **Observer annotators** may see approved full video/audio and model proposals, but **must not see participant annotations, annotation-trigger lists, memory motivations, or participant-derived QAs** before completing observer event identification and salience ratings.
- **Participant conversion staff** may see original participant records and relevant recording evidence.
- **Alignment/adjudication staff** may see both sources, but only after the observer record is locked.
- **Sensing policies and downstream context interpreters** must never receive gold facts, QA answers, participant labels, annotation selection metadata, or unselected audio/video.
- Gold-question generation occurs **after** facts have been verified and frozen, and questions are not shown to sensing controllers during replay.
- Record which source and which human role accessed every annotation version.

---

## 3. Dataset preparation requirements

### Step 0 — Access, ethics, and recording manifest

**Inputs:** authorized EgoIntrospect raw recording(s), audio, participant annotations, existing speech transcript (if present), sync information.

**Requirements**

1. Confirm the dataset agreement and research ethics permission allow designated annotators, any cloud service, and long-/short-term storage of identifiable video and speech.
2. Store original participant annotations in a read-only directory. Keep checksums and source versions.
3. Assign pseudonymous `participant_id`, `session_id`, and `recording_id`; never expose names in evaluation exports.
4. Adopt one canonical time basis: **seconds from the start of the original full recording**. Record offsets, drift, dropped frames, and transcript alignment status.
5. Create a manifest specifying video/audio locations (secure URIs, not publicly shareable URLs), duration, FPS, video dimensions, audio sample rate, transcript availability, allowed modalities, split membership, and permitted processing region.
6. Select a 20–30-minute pilot containing a mix of stable activities, scene changes, object interactions, and audible interactions. If possible, select before consulting participant annotations to avoid a pilot biased toward marked moments.
7. Annotate the full pilot interval. For scaling, sample ordinary periods, transitions, and participant-marked intervals as separately reported strata.

**Output:** `manifests/recordings.jsonl`, `manifests/access_policy.json`.

**Acceptance checks:** unique IDs; valid media; audio/video synchronization checked manually at several points; every sample's source/split known; all source files untouched.

### Step 1 — Preprocess the raw media

**Visual:** create overlapping time windows (initial suggestion: 10–30 seconds) and timestamped frame samples (initial suggestion: ~1 FPS, with targeted denser inspection of short or ambiguous events). These are **pilot parameters, not optimal sampling rates**. Preserve exact original timestamps and frame identifiers. Do not equate annotation-time frame sampling with the downstream selective sensing policy.

**Audio:** use existing EgoIntrospect transcripts where trustworthy; otherwise run approved ASR. Retain word timestamps, language and speaker IDs where available; separately detect non-speech sounds if desired. Transcripts are auxiliary evidence, not proof that audio was processed by a selective policy.

**Outputs:** `preprocessed/frame_index.jsonl`, `preprocessed/audio_segments.jsonl`, `preprocessed/transcript.jsonl`.

**Acceptance checks:** every derived timestamp maps to the original recording; sampled media can be replayed in the review interface; transcript gaps and uncertainty recorded explicitly.

---

## 4. Standard annotation vocabulary and event rules

### 4.1 Hierarchy

| Record | Purpose | Temporal behavior | Example |
|---|---|---|---|
| `context_interval` | Stable situation | Lasts while situation remains valid | Working at a laptop in a café, 10:00–10:20 |
| `atomic_event` | Discrete action or meaningful change | Short or bounded interval, can overlap other records | Opens laptop, receives drink |
| `audio_event` | Audible change or sustained acoustic context | Independent of visual events | Conversation begins; music stops |
| `topic_interval` | Topic of permitted speech/content | May begin/end without any visual change | Discussion changes from research to travel |
| `fact` | One verifiable proposition about any above | Has its own evidence interval | Person opens laptop at 10:06 |
| `qa_item` | Verifiable evaluation query over fact(s) | One or more evidence intervals | What did they open at 10:06? |

**Do not merge overlapping events merely because they occur at the same time.** A participant can walk, talk, and manipulate a phone simultaneously.

### 4.2 Context facet taxonomy (controlled top-level categories)

| Facet | What is allowed | Example | Important exclusion |
|---|---|---|---|
| `activity` | Observable actions, postures, activities | walking; typing; eating | hidden goals and motives |
| `place` | Evidence-grounded place type | office; corridor; café | precise address inferred without evidence |
| `object` | Relevant objects; distinguish seen vs spoken-about | visible cup; mentioned book | 'visible' if only mentioned in speech |
| `interaction` | Verb–object/agent relation and state change | picks up cup; opens laptop | unobserved action |
| `environment` | Observable scene and ambient conditions | indoors; crowded; traffic noise | speculative conditions |
| `social` | Observable interaction with others | conversation with another person | social relationship unless confirmed |
| `acoustic` | Speech/non-speech sound types | conversation, music, alarm | transcript content by default |
| `semantic_topic` | Coarse topic supported by permitted audio/text | research discussion; travel planning | speculation about private intentions |
| `temporal` | Relations across events | before, after, overlapping, transition | chronology without evidence |

Use a **hierarchical vocabulary**: a small controlled top-level list (above), an extensible subtype label, and an optional free-text description. Maintain `taxonomy_version`. Do not require a fixed closed list of all everyday activities or topics in the pilot.

### 4.3 Special values (must not be conflated)

- `unknown`: evidence exists but does not permit a reliable label.
- `not_applicable`: facet does not apply to this event.
- `not_observed`: the recording does not contain evidence of the claimed property.
- `restricted`: privacy permissions forbid inspecting or recording that content.
- `pending`: candidate has not been human-reviewed.

For absent features, use `null` plus an explicit status field where needed. Never treat missing data as a negative observation.

### 4.4 Event creation and redundancy rules

Create a new annotation when at least one of the following is observed:

1. Activity begins, ends, or changes meaningfully.
2. Physical environment/location changes.
3. Relevant hand–object interaction or object-state change occurs.
4. A new social interaction starts/ends or changes participants.
5. A new acoustic event begins/ends.
6. Conversation topic changes substantially, or distinct factual information becomes audible (if permitted).
7. An otherwise brief, distinctive occurrence changes what an observer could later say about the recording.

Do **not** create repetitive events merely because every sampled frame depicts the same activity. However, **do** record content changes within visually static scenes, especially conversations. Cover ordinary activities as well as observer-salient events; salience is a separate rating, not a prerequisite for inclusion.

---

## 5. Branch A — New independent observer annotations

### Step A1 — VLM visual pre-annotation

**Input:** timestamped frame windows or video clips, with no participant annotation/intent metadata.

**Baseline model:** `Qwen3-VL-8B-Instruct` on Azure/Foundry or another version-locked model with validated endpoint support. A stronger VLM can be compared on the same windows. Document whether video is provided natively or as timestamped frames. Do not assume the managed endpoint supports all capabilities of the upstream model.

**VLM must propose:**

- Candidate `context_interval`s: visible activity, place type, environmental features.
- Candidate `atomic_event`s: actions, object interactions, short visual changes.
- Start/end bounds and evidence frame IDs/timestamps.
- Controlled facet labels plus concise, literal descriptions.
- `uncertainty_reason` and `needs_review` flag.

**VLM must not:** infer participant's emotions, attention, motivation, future intentions, family relationships, or conversation topics from visuals unless separately supported by explicit text/audio evidence; claim frame-perfect boundaries from sparse frame sampling; invent objects/actions between sampled frames.

**Output:** `candidates/visual_events.jsonl`.

**Operational requirements:** JSON schema validation, retries for malformed output, deterministic window indexing, temperature and model version logged, token/cost logging, no unbounded context accumulation across unrelated sessions.

### Step A2 — Audio and language pre-annotation

**Inputs:** permissioned raw audio, existing word-level transcript or approved ASR output, timestamp mappings.

**Audio workflow:**

1. Reuse existing transcript whenever adequate; otherwise run ASR and record the engine/version.
2. Identify speech intervals and speaker turns **if reliably recoverable**; use speaker IDs rather than real identities.
3. Detect relevant non-speech sound intervals with a separate audio event model or manual review.
4. Use a text LLM on **time-aligned permitted transcripts** to draft topic intervals and changes.
5. Mark uncertainty for unintelligible speech, overlapping speakers, or mixed topics.
6. Preserve coarse topic labels without retaining unnecessary verbatim sensitive speech in broad benchmark exports.

**Output:** `candidates/audio_events.jsonl`, `candidates/topic_intervals.jsonl`.

**Critical requirement:** Audio models and VLMs have distinct evidence paths. A vision-only model may output `acoustic=unknown`; it must not hallucinate a conversation from mouth movement alone.

### Step A3 — Temporal merging of model candidates

Merge/co-index candidate annotations into one reviewable timeline. Use temporal overlap and compatible event types to propose links; **do not collapse** independent audio/visual processes into one event if this destroys evidence or temporal detail.

**Output:** `candidates/observer_proposals.jsonl`.

### Step A4 — Human review of factual annotations

**Observer eligibility:** not a participant in the recording; trained on the codebook; blinded to original participant marks and explanations.

**UI requirements:** synchronized video/audio player, waveform/transcript navigation, original time ruler, independent tracks for intervals/actions/audio/topics, editable temporal boundaries, add/delete/split/merge, evidence-seeking shortcuts, provenance of model suggestions, explicit unknown/restricted statuses, and total annotation time logging.

**Review procedure:**

1. Review the complete assigned interval, not just model-suggested events.
2. Correct false labels and intervals.
3. Add missing mundane and short events.
4. Split events where topic/activity changes; merge genuine duplicates.
5. Verify object claims separately as `visually_seen`, `spoken_about`, or both.
6. Mark the evidence interval and modality for each retained factual claim.
7. Record exceptions and uncertainty.
8. Confirm all parts of the assigned interval have been inspected.

**Output:** `observer/verified_events.jsonl`, revision and time logs.

### Step A5 — Observer salience rating (separate pass)

Only after factual review is complete, the observer assigns **perceived usefulness for reconstructing the episode**, not 'objective importance'.

| Rating | Operational definition |
|---|---|
| `0` | Repetitive/background; adds little new contextual information |
| `1` | Minor distinct event or contextual detail |
| `2` | Material event/change useful to reconstruct the experience |
| `3` | Major transition, distinctive interaction, or substantial new information |

Add one or more reasons: `activity_change`, `place_change`, `object_interaction`, `social_change`, `acoustic_change`, `topic_change`, `distinctive_event`, `other`.

**Anti-bias rule:** Low-salience events remain in the observer fact repository. Salience can define an additional evaluation slice but must not delete ordinary-context ground truth.

**Output:** `observer/salience_ratings.jsonl`.

---

## 6. Branch B — Existing participant annotations: task-specific adapters

### Step B1 — Ingest without modifying source data

Read available annotations for Tasks 1.1–3.2 as distinct original record types. Build an importer only after inspecting the actual dataset export. Store raw records unchanged and normalized pointers in `participant/original_index.jsonl`.

### Step B2 — Convert each task to **candidate** observable targets

The following mapping is based on the EgoIntrospect paper's *annotation descriptions*, not asserted original JSON keys.

| Task | Paper-described annotation material | Candidate facts we MAY derive | Keep as subjective metadata / do NOT make factual gold directly |
|---|---|---|---|
| **1.1 Moment of Recording** | Participant-selected photo/video moments, free-text motivation; photo object boxes and expectation; video activity description, moment type, attention and planning | Visible target object/scene; verified activity; selected temporal event | Why recorded, aesthetic expectation, self-rated attention, degree of planning |
| **1.2 Emotion Analysis** | Emotion intervals, labels, intensity, stated reason, optional visible-trigger boxes | The independently visible/audible triggering person, object or occurrence | Emotion label/intensity and explanation as observer-verifiable truth |
| **2.1 User-Initiated Contextual Request** | Corrected request transcript/time; expected answer; optional referred-object boxes | Audible request; referenced object or observable situation; speech topic | Expected assistant answer, preferences, external knowledge claims not directly recorded |
| **2.2 Proactive Request Recommendations** | Non-interruptible intervals/reasons; accepted, edited, ranked, timed recommendations; optional object grounding | Potential observed event referenced by a proposed recommendation, only after full evidence verification | Recommendation occurrence, acceptability, or suitability as proof that an event actually happened |
| **3.1 Memory Recall Prediction** | High-level event setting, location, participants, activities, timestamped vivid details | Evidence-grounded activity/place/event/detail claims | Remembered impression, inaccurate recall, unobservable private interpretation |
| **3.2 Memory Intent Modeling** | Trigger timestamp, memory content, motivation, memory category and short/long-term horizon; optional target box | Verified object, conversation topic, event, or information explicitly targeted for memory | Reason, desired retention, personal importance, promised future behavior |

**Conservative extraction rules:**

- A participant's description suggests **where and what to verify**; it does not automatically establish truth.
- A future plan, wish, proposed recommendation, or expected response is not a past/ongoing observed event.
- A spoken command can be a visible/audible occurrence, but the command itself must not leak the benchmark target into downstream inference unfairly.
- If a participant mentions an object, distinguish `mentioned` from `visually_present`.
- Preserve the exact source task/type, timestamp, and optional original box reference for provenance.
- For memory annotations, mark factual claims conflicting with the recording as unverified, while preserving the original reported memory.

### Step B3 — LLM-assisted candidate extraction

Use a text LLM (not necessarily the VLM) to extract candidate `fact` records and source-specific metadata. Require JSON schema and a citation to the exact original annotation ID/field from which each candidate came. Never ask the LLM to infer missing source fields.

Statuses for every candidate:

- `pending_evidence_review`
- `verified`
- `partially_verified`
- `subjective_only`
- `unverifiable`
- `not_an_observed_event`
- `restricted`

### Step B4 — Evidence-ground every candidate

A reviewer inspects the necessary full-recording video/audio interval, confirms/verifies claims individually, and records the modality and exact interval supporting the accepted factual claim. A participant record may produce **zero, one, or multiple** accepted facts. Report the conversion yield by task.

**Output:** `participant/candidate_facts.jsonl`, `participant/conversion_audit.jsonl`.

---

## 7. Event alignment, verification, and the common reference

### Step C1 — Link independent sources *after* observer annotations are locked

1. Retrieve candidate observer events and participant-derived facts by shared recording/timestamp.
2. Propose matching links using event-type/semantic similarity and temporal overlap.
3. Human reviewer verifies every cross-source link used in gold QA.
4. Preserve many-to-one/one-to-many relations where needed (one participant memory may concern several observed events).
5. Record a link confidence and human decision, never silently merge ambiguous events.

**Source membership:** `observer_only`, `participant_only`, `both`. This denotes whether an event/fact was annotated by that pathway, **not** whether it was intrinsically observable.

### Step C2 — Decompose into atomic facts

A benchmark fact must express exactly one independently verifiable proposition (or one explicit relation), with a provenance path back to a real recording interval.

**Example:** For an illustrative café recording:

- F001: `activity = talking` at 615–660s, evidence audio.
- F002: `place = café` at 615–660s, evidence video.
- F003: `topic = book recommendation` at 622–635s, evidence permitted audio.
- F004: `visible_object = book` **only if** video actually shows a book.
- F005: `F003 before leaving_café` only if later departure is verified.

**Minimum fact record:** `fact_id`, `session_id`, `event_id`, `category`, `predicate`, `arguments/value`, `start_s`, `end_s`, `evidence[]`, `source_annotation_ids[]`, `source_membership`, `verification_status`, `reviewer_id`, `taxonomy_version`.

### Step C3 — Final gold verification

- Reviewer checks each accepted fact against source evidence; confidence alone is not sufficient.
- Mark facts `verified`, `unverifiable`, `restricted`, or `rejected` and require `verified` for the main benchmark.
- Preserve `unknown` as the gold value when no supported answer is possible, but do not convert it into an affirmative fact.
- Avoid over-specific labels (e.g., book title, exact venue, speaker identity) unsupported by the data.
- Retain event boundary uncertainty where precise start/end cannot be established.
- Track overlapping and conflicting candidate claims; adjudicate, never take majority of models as factual truth.

**Output:** `gold/verified_events.jsonl`, `gold/verified_facts.jsonl`, `gold/event_links.jsonl`.

---

## 8. Generate and audit grounded questions

### Step D1 — Automatic question generation

Generate zero or more candidate questions from **verified facts**, not raw unverified summaries or subjective reasons. Each question must have:

- A unique factual answer (or an explicitly defined answer set).
- A linked verified fact or relation.
- Evidence timestamps and required modality: `visual`, `audio`, `both`, or `either` (justify `either`).
- Contextual facet: activity, place, object, interaction, environment, social, acoustic, semantic topic, temporal.
- Reasoning demand: `single_observation`, `multi_observation`, or `temporal_relation`.
- Source membership: observer, participant, both.
- A difficulty label (pilot-defined) and risk of commonsense-only answering.

**Question quality restrictions**

- Avoid giving the answer away inside the question ("What book title was mentioned?" is acceptable; "Was *Book X* mentioned?" may be too easy).
- Avoid ambiguous references such as "that person" without time or context.
- Ensure the answer is available in authorized video/audio evidence.
- Do not require a VLM to guess an internal mental state or an unknown identity.
- Explicitly include questions requiring changes over time, not just single isolated frames.
- Avoid duplicated or trivially paraphrased questions overcounting one fact.
- Prefer natural questions answerable from retained episodic context, not arbitrary fine-grained trivia.

### Step D2 — Human QA audit

Two independent checks are required for an accepted QA item: (a) is the answer correct and evidence-sufficient? (b) is the question unambiguous and non-leaking? A second auditor should review a subset independently. Reject or rewrite any questionable item.

**Output:** `gold/verified_qa.jsonl`, `audits/qa_decisions.jsonl`.

### Step D3 — Evaluation slices

Freeze and report these independently:

1. `observer_general`: all verified observer facts/questions, including ordinary contexts.
2. `observer_salient`: observer facts/questions with specified salience threshold (e.g., 2–3).
3. `participant_marked`: verified facts/questions linked to participant source records.
4. `overlap`: shared observer/participant occurrences.
5. `combined_deduplicated`: union without counting linked duplicate facts twice.
6. Optional modality-specific: `visual_only`, `audio_required`, `audio_visual`, `temporal_multi_observation`.

**Scientific rule:** Comparing these slices is a **stratified evaluation**, not an algorithm ablation. An actual supervision ablation trains/optimizes the policy with observer-only vs participant-only vs combined targets, then tests all policies on the **same frozen evaluation set**.

---

## 9. Normalized data contracts (proposed examples)

All snippets below are **illustrative** and should be implemented as versioned JSON Schema contracts. Times use seconds from full-session start; use JSONL in production.

### 9.1 Observer event

```json
{
  "schema_version": "1.0",
  "event_id": "E042",
  "session_id": "S001",
  "record_type": "atomic_event",
  "start_s": 615.0,
  "end_s": 660.0,
  "description": "A person discusses a book recommendation",
  "facets": {
    "activity": ["talking"],
    "place": ["cafe"],
    "objects": [{"label": "book", "evidence_type": "spoken_about"}],
    "interactions": [],
    "environment": ["indoor"],
    "social": ["conversation"],
    "acoustic": ["speech"],
    "semantic_topic": ["book recommendation"]
  },
  "evidence": [
    {"modality": "audio", "start_s": 622.0, "end_s": 635.0}
  ],
  "observer_salience": 2,
  "salience_reasons": ["topic_change"],
  "verification": "verified",
  "reviewer_id": "R01"
}
```

### 9.2 Normalized participant record (an adapter output, NOT original EgoIntrospect JSON)

```json
{
  "schema_version": "1.0",
  "candidate_id": "PC017",
  "session_id": "S001",
  "source_task": "3.2",
  "original_annotation_id": "ORIGINAL_ID_017",
  "original_start_s": 622.0,
  "participant_relevance": {
    "kind": "memory_intent",
    "original_content": "Remember the name of the book",
    "original_reason": "Want to read it later"
  },
  "candidate_claims": [
    {"category": "semantic_topic", "claim": "A book was discussed"}
  ],
  "conversion_status": "pending_evidence_review",
  "linked_event_ids": []
}
```

### 9.3 Verified atomic fact

```json
{
  "schema_version": "1.0",
  "fact_id": "F003",
  "session_id": "S001",
  "event_ids": ["E042"],
  "category": "semantic_topic",
  "predicate": "conversation_topic",
  "arguments": {"topic": "book recommendation"},
  "start_s": 622.0,
  "end_s": 635.0,
  "evidence": [
    {"modality": "audio", "start_s": 622.0, "end_s": 635.0}
  ],
  "source_annotation_ids": ["E042", "ORIGINAL_ID_017"],
  "source_membership": "both",
  "verification_status": "verified",
  "reviewer_id": "R02"
}
```

### 9.4 Verified QA item

```json
{
  "schema_version": "1.0",
  "question_id": "Q042",
  "session_id": "S001",
  "question": "What was the conversation about around 10:16?",
  "accepted_answers": ["a book recommendation", "a recommended book"],
  "category": "semantic_topic",
  "gold_fact_ids": ["F003"],
  "event_ids": ["E042"],
  "source_membership": "both",
  "evidence": [
    {"modality": "audio", "start_s": 622.0, "end_s": 635.0}
  ],
  "required_modality": "audio",
  "reasoning_demand": "single_observation",
  "verified": true,
  "reviewer_id": "R03"
}
```

### 9.5 Mandatory referential-integrity checks

- Every `question.gold_fact_ids` references existing **verified** facts.
- Every `fact.event_ids` references existing events, or has an explicitly documented standalone-fact exemption.
- Every fact's evidence interval is valid and inside the original session duration.
- No duplicate `(fact_id, question_id, event_id)` keys.
- `source_membership = both` is backed by at least one observer and one participant source reference.
- No `restricted` fact is included in externally accessible gold outputs.
- Every QA item has at least one confirmed answer and supporting evidence.
- All time values are finite and `0 <= start_s <= end_s <= duration_s`.

---

## 10. Annotation quality assurance and scientific validation

### 10.1 Required human-only control

To measure potential automation bias, conduct a pilot on shared clips under three annotation settings:

- **Human-only:** independent observer produces annotations without VLM candidate suggestions.
- **VLM-only:** candidates without edits (for error analysis; never treated as gold).
- **VLM-assisted + human:** different observer verifies/corrects model proposals.

Use a separate adjudicated reference. Counterbalance participants/recordings and annotators where possible; do not compare a person's corrections against the same person's supposed reference as though it were independent.

### 10.2 Report annotation metrics

| Measurement | Definition / method |
|---|---|
| Event coverage | Boundary-tolerant event recall against adjudicated reference |
| False event rate | Unsupported model/human candidate events per annotated hour, plus precision |
| Facet accuracy | Correct activity/place/object/social/audio/topic labels per category |
| Boundary quality | Start/end absolute error and temporal IoU for matching intervals |
| Salience agreement | Weighted Cohen's kappa or Krippendorff's alpha on aligned event ratings |
| Human effort | Wall-clock active review minutes per recording minute; corrections per hour |
| Model assistance effect | Paired improvement in quality and human time versus human-only |
| Participant conversion yield | Verified usable facts/questions per task / original annotation |
| Cross-source overlap | Linked facts/events: observer-only, participant-only, both |
| QA audit failures | Rejected questions due to ambiguity, insufficient evidence, leakage, triviality |

Agreement on `importance` is not proof of objective importance. Set pilot success thresholds *after* measuring annotation variability and before full-scale annotation; do not fabricate target κ or recall values in the paper.

### 10.3 Error taxonomy to log

`missed_event`, `hallucinated_event`, `incorrect_object`, `object_mention_vs_visibility`, `wrong_activity`, `wrong_place`, `audio_misheard`, `speaker_error`, `topic_error`, `boundary_error`, `overmerged_events`, `oversplit_events`, `unsupported_subjective_inference`, `privacy_restriction`, `QA_leakage`, `ambiguous_question`, `time_sync_error`.

### 10.4 Avoid biased ground truth

- Use ordinary/randomly sampled windows alongside event-heavy and participant-marked windows; report each stratum separately.
- Audit whether VLM-assisted reviewers miss events absent from its suggestions.
- Participant annotations are sparse *positive indications*, not a complete list of all personally relevant events; unmarked periods are not automatically irrelevant.
- Include unknown/unobservable and explicit abstention handling; do not score uncheckable content as a hallucination unless evidence demonstrates it is false.
- Preserve participant-disjoint train/dev/test splits; keep the held-out test's gold answers away from utility-estimator training.

---

## 11. Downstream benchmark integration (requirements, not annotation implementation)

The annotation outputs must enable a separate evaluator to:

1. Replay each sensing policy on **complete** session timelines, not only the gold-annotated windows. The policy sees only the modalities and previously selected observations legally available at each decision time.
2. Send each policy's acquired data to the **same interpreter** and output either structured facts or a constrained context record; QA must be answered from the resulting retained evidence/context, not from inaccessible full video.
3. Compare predicted facts with `gold/verified_facts.jsonl` using semantic matching, temporal overlap, category-specific precision/recall/F1, and hallucination/unknown accounting.
4. Evaluate QA accuracy with the same questions on observer, participant, overlap, combined, audio-required, and temporal subsets.
5. Report energy and privacy separately: **sensitive content acquired** vs **sensitive content retained**, and empirically measured sensing/compute/transmission joules.
6. Compare equal visual/audio observation budgets **and** matched total energy; otherwise an approach can win by simply observing more or using free auxiliary sensors.
7. Hide participant marks, gold answers, and **annotation-trigger voice commands** where they would trivially reveal the test target. If commands are legitimately available to a method, report a clearly separated command-available condition.

**Primary performance target:** verifiable contextual fact recovery at matched sensing budget. QA accuracy is complementary; natural-language summaries are qualitative or secondary outputs.

---

## 12. Implementation and system requirements

### 12.1 Service interfaces

Implement pipeline stages as replaceable modules:

```text
manifest_loader(session) -> SourceStreams + Provenance
frame_sampler(video, config) -> TimestampedFrames
visual_annotator(frames, model_config) -> VisualCandidates
speech_loader_or_asr(audio, transcript_config) -> TimedTranscript
acoustic_annotator(audio, config) -> AudioCandidates
topic_segmenter(transcript, llm_config) -> TopicCandidates
observer_merge(candidates) -> ObserverDraftTimeline
participant_adapter(task_id, raw_annotation) -> CandidateFacts
human_review(draft, source_media) -> ReviewedEvents
source_aligner(observer, participant) -> AlignmentCandidates
fact_verifier(aligned, source_media) -> VerifiedFacts
qa_generator(verified_facts, config) -> QACandidates
qa_auditor(candidates) -> VerifiedQA
benchmark_export(gold) -> VersionedBenchmark
```

### 12.2 Model/deployment configuration

- **Vision:** Qwen3-VL-8B-Instruct is a candidate, not an irrevocable dependency. Pin exact model weights/endpoint revision; retain raw window inputs and prompt versions.
- **Text LLM:** use for transcript topics, participant adapters, question construction, and consistency checks. Pin model/version and JSON schema; human decision remains authoritative.
- **Speech:** reuse existing transcript or deploy ASR only where needed; add a separate non-speech classifier if acoustic labels are a desired result.
- **Cloud:** only approved Azure subscription/region/retention settings; configure access controls, job/usage logs, encryption, retry budgets and deletion rules.
- **Processing:** resumable per-window/per-task jobs; avoid recomputing previously validated outputs.
- **Prompts:** store versioned prompt templates and a small set of negative examples preventing hallucinated intent, missing audio, and invented timestamps.

### 12.3 Annotation UI minimum acceptance criteria

- Media player with synchronized original-timeline navigation, clip loop, and playback-speed controls.
- Multi-track event editor with object, activity, audio, and topic layers; overlapping events allowed.
- Add/edit/remove/split/merge events, change category/labels, and attach evidence timestamps.
- Separate **blind observer mode** and **participant alignment mode** with role-based access.
- Salience rating interface shown only after factual review, not during the initial identification pass.
- Reviewer ID, review status, revision history, and time-on-task recorded.
- JSONL import/export and schema validation with no silent dropping of records.
- Privacy-aware playback; restricted segments do not inadvertently leak through thumbnails or transcripts.

### 12.4 Suggested directory layout

```text
annotation-benchmark/
  README.md
  docs/
    annotation_codebook.md
    reviewer_training.md
    privacy_access_rules.md
    qa_generation_rules.md
  schemas/
    observer_event.schema.json
    participant_candidate.schema.json
    verified_fact.schema.json
    qa_item.schema.json
  manifests/
    recordings.jsonl
  participant_original/           # read-only, restricted
  preprocessed/                  # restricted
  candidates/
    visual_events.jsonl
    audio_events.jsonl
    topic_intervals.jsonl
    observer_proposals.jsonl
  observer/
    verified_events.jsonl
    salience_ratings.jsonl
  participant/
    original_index.jsonl
    candidate_facts.jsonl
    conversion_audit.jsonl
  gold/
    event_links.jsonl
    verified_events.jsonl
    verified_facts.jsonl
    verified_qa.jsonl
  audits/
    human_only_control.jsonl
    annotation_timing.jsonl
    reviewer_disagreements.jsonl
    qa_decisions.jsonl
  scripts/
  prompts/
  configs/
  reports/
```

Raw restricted media should live in an access-controlled storage location, not be copied into version-control or a public release.

---

## 13. Pilot runbook and deliverables

### 13.1 Pilot sequence (20–30-minute recording)

- [ ] **P0.** Approve data processing, register recording, verify synchronization.
- [ ] **P1.** Freeze codebook v1, status vocabulary, JSON contracts, and source access roles.
- [ ] **P2.** Extract timestamped visual windows and reuse/align speech transcript.
- [ ] **P3.** Run visual VLM, acoustic annotation, and transcript-topic segmentation.
- [ ] **P4.** Conduct blind human observer event review; capture omissions and correction times.
- [ ] **P5.** Rate observer salience only after event list is locked.
- [ ] **P6.** Import each original EgoIntrospect task's raw annotations read-only.
- [ ] **P7.** Convert all participant records using task-specific LLM adapters.
- [ ] **P8.** Independently verify candidate participant claims against source evidence.
- [ ] **P9.** Align source events and create atomic verified facts.
- [ ] **P10.** Generate fact-grounded questions and independently audit accepted answers.
- [ ] **P11.** Double-annotate a subset, measure agreement and automated-suggestion bias.
- [ ] **P12.** Export benchmark and run one sanity-check evaluation using full vs periodic sensing.
- [ ] **P13.** Report annotation yield, overlap, quality, cost, and human labor; decide whether to scale.

### 13.2 Pilot report template: required numbers

1. Recording duration, annotator count, consent/access setting.
2. Number of stable context intervals, atomic visual events, acoustic/topic events.
3. Number of observer facts by facet and salience rating.
4. Per-task EgoIntrospect annotation counts and fraction generating independently verified facts.
5. Observer-only, participant-only, both, combined-deduplicated counts.
6. Total candidate facts, accepted verified facts, rejected facts, ambiguous facts.
7. Total candidate questions, accepted questions, modality and temporal distribution.
8. VLM-only vs human-only vs VLM-assisted accuracy/coverage (on control subset).
9. Annotation hours, model calls/tokens, compute cost per annotated video hour.
10. Error analysis: short interactions, ordinary context, conversation topics, hallucinations and privacy exclusions.

### 13.3 Minimum project deliverables

- Annotation codebook and versioned schema contracts.
- Runnable, configurable VLM + audio + text LLM pre-annotation pipeline.
- Six task-specific participant annotation adapters (at least a documented prototype for each task present in the selected recording).
- Verified observer and participant conversion outputs with traceability.
- Evidence-grounded fact and QA exports with validation scripts.
- Pilot quality/efficiency report and at least one independent double-annotation comparison.
- Reproducible configuration, processing logs, and a clear separation of restricted source media from shareable benchmark metadata.

### 13.4 Scale-up decision

Expand beyond the pilot **only if**:

- Annotation protocol yields useful facts beyond existing participant-marked moments.
- Model-assisted review does not systematically suppress ordinary or short events.
- A second reviewer can apply the codebook with acceptable reliability.
- Question answers are evidence-grounded rather than inferred from generic knowledge.
- Privacy and data processing requirements are satisfied.
- Human annotation time and compute cost are measured and affordable.

If unsuccessful, simplify the taxonomy, constrain target events, improve review tooling, or prioritize the strongest participant tasks (1.1, 3.1, 3.2) before collecting more data.

---

## 14. Decisions still requiring pilot evidence

These are **deliberately not fixed in advance**:

- Whether VLM windows should be 10, 20, or 30 seconds; exact frame sampling density.
- Which Azure-hosted VLM/text model is most cost-effective on these recordings.
- Whether topic understanding is permitted for all recordings or only consented subsets.
- How frequently real context events occur, and what annotation workload follows.
- The inter-rater agreement and boundary-tolerance thresholds that are realistically achievable.
- The sampling weights for overall performance (ordinary/transition/participant-marked strata).
- Whether fine object boxes, diarization identities, or geographic detail are necessary for the initial benchmark.

All selected values must be written into a versioned experimental config before the definitive held-out evaluation.

---

## 15. Definition of done

The annotation phase is complete when **a blinded evaluator can retrieve a fact or QA item, open the exact authorized video/audio evidence supporting its answer, identify which original observer/participant annotations contributed to it, and score any sensing method without exposing the answer to that method**.

The shared evaluation output should be reproducible across annotations from EgoIntrospect and—after adapting dataset importers—potentially other datasets such as EgoLife. The raw participant source formats may remain heterogeneous.
