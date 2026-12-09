# Video understanding annotation protocol

This README defines the participant event files, how to label semantic changes, and how reviewed labels can support model training. Use it with the [codebook](../codebook.md), [JSON schema](event_file.schema.json), and [platform guide](../README.md). An event file is a reviewed timeline, not proof that every second was inspected.

## Participant folder and files

```text
annotation/data/<ParticipantName>/
  participant.json                  # participant_name, optional participant_code
  video/<matching video file>      # original recording
  transcripts/*.json               # original transcripts, if available
  annotations/*.json               # original EgoIntrospect task files, if available
  events/proposed_events.json       # LLM candidates and human decisions
  events/new_events.json            # human-created events
  events/structured_facts.json       # LLM-normalized facts and human fact review
  events/review_coverage.json        # inspected modalities and complete facets
  events/privacy_events.json         # positive privacy exposure intervals
  events/privacy_coverage.json       # reviewed privacy categories and modalities
```

Open the video from this folder in Vidat. The platform matches its name, byte size, and modification time. A file opened elsewhere may save as a local draft. Keep the original media, transcripts, and task files unchanged. The proposed and new event files use the [event schema](event_file.schema.json); coverage and privacy files use the [review-track schema](review_track.schema.json).

## What to annotate

Inspect the **entire assigned range**, including quiet and repetitive periods. Annotate when a distinct, verifiable contextual fact is introduced, changed, or concluded. Write one independently verifiable occurrence per description. Do not duplicate unchanged activity, topic, or object state. Overlapping activities, sounds, and speech topics may each have their own event. Human annotators do not assign facets; structured fact extraction proposes them for later review.

| `record_type` | Boundary rule | Example |
| --- | --- | --- |
| `context_interval` | A stable activity, place type, or environment persists. End it when that context changes. | “Seated at a desk using nail tools.” |
| `atomic_event` | A distinct action, interaction, or state change occurs. | “Opens a polish bottle.” |
| `audio_event` | A distinctive non-speech sound begins, ends, or changes. | “An alarm sounds.” |
| `topic_interval` | Speech has a coherent topic, explicit request, or factual detail. End it at a topic change. | “Asks for nail-care advice.” |

| Primary `facet` | Use for |
| --- | --- |
| `activity` | What a person is doing over time. |
| `place` | Observable location or place type. |
| `object` | An object visible in video or explicitly named in speech; say which. |
| `interaction` | A person–object or person–person action. |
| `environment` | Observable surroundings or conditions. |
| `social` | Observable participants, roles, or exchanges. |
| `acoustic` | Distinctive sounds or audible conditions. |
| `semantic_topic` | The content of speech. |
| `temporal` | An observable sequence or transition. |

Group repeated motions within a stable context interval; add an atomic event when a change would otherwise be lost. Name objects only as specifically as evidence allows. Distinguish an object **seen** from one merely **spoken about** in the description and evidence. Use anonymous IDs or observable roles for other people. Do not infer identity, relationship, motive, emotion, intention, or an unseen action. Transcripts and existing task annotations are leads for review, not proof of visual content.

## Timing and evidence

- `start_s` and `end_s` are seconds from the **start of the actual full video**, not wall-clock time or a transcript chunk offset. Every event and evidence interval must satisfy `0 <= start_s < end_s <= duration_s`.
- `evidence` contains one or more intervals on that same video clock, each marked `video`, `audio`, or `transcript`. `evidence_modality` summarizes the reviewed source as `video`, `audio`, `both`, or `transcript`.
- Replay and adjust both cut edges before accepting a proposal. Accepted events require recording evidence; `evidence_modality: "transcript"` is disallowed for an accepted event.
- Proposal generation assumes normalized transcript timestamps align with video time zero. Check alignment after trimming, concatenation, or synchronization changes. Never silently apply an assumed offset.

## Event fields

| Field | Meaning and downstream use |
| --- | --- |
| `event_id` | Stable unique ID within the file. It links reviews to proposals and supports later references. |
| `origin` | `llm` in proposed events; `human` in new events. Provenance, not evidence quality. |
| `status` | Proposed: `pending`, `accepted`, or `rejected`. New: `accepted`. Only accepted events enter the current training view. Rejected proposals remain for audit. |
| `certainty` | `pending`, `supported`, `uncertain`, `unknown`, or `restricted`. Separate from status; accepted events cannot remain pending. |
| `taxonomy_version` | Currently `1.0`; records the label vocabulary used by an export. |
| `record_type`, `facet` | Legacy or proposal metadata. New manual events use `atomic_event` and `unclassified`; annotators do not choose these fields. Verified structured facts supply training dimensions. |
| `subtype` | Optional short detail within the facet. Prefer consistent names across recordings. |
| `description` | Short, literal statement that the evidence can verify. |
| `start_s`, `end_s` | Event interval in full-video seconds; basis for temporal targets. |
| `evidence_modality`, `evidence` | Source modality and supporting intervals; enable review and modality-specific analysis. |
| `source_refs` | On LLM proposals, cited transcript word IDs, excerpts, and possible task leads. These are candidate provenance, not verified gold evidence. |
| `proposal` | Immutable original LLM candidate. Reviewers edit the current fields while preserving this snapshot. |
| `reviewed_at` | Optional review timestamp; no annotator identity is recorded. |

The file envelope contains `schema_version`, `participant_name`, optional `participant_code`, `video` (`name`, `size`, `last_modified`), `duration_s`, `kind`, `revision`, and `events`. `revision` detects conflicting saves. The proposed file may also contain prompt version, model, input hashes, and token usage. Keep video identity and duration consistent across both files. The [schema](event_file.schema.json) describes JSON shape; the platform additionally checks unique IDs, intervals, allowed statuses by file, and accepted-event evidence.

## Review and save

1. Generate transcript candidates if available. They start in `proposed_events.json` with `origin: "llm"`, `status: "pending"`, and `certainty: "pending"`.
2. Inspect the recording, replay each cut, correct its boundaries, facet, and factual sentence, then **accept** or **reject**. Accept only a statement supported by video or audio. A rejected proposal remains in the file but is excluded from training.
3. Add missed events directly in Vidat. They go to `new_events.json` with `origin: "human"`, `status: "accepted"`, and recording evidence.
4. Continue through the assigned range even when the proposal queue is empty. An empty queue does not establish complete coverage.

Re-running proposal generation preserves existing human decisions and edits. Back up the `events/` folder before bulk processing or manual JSON edits.

## Use in model training

`annotation.platform.event_files.accepted_events(...)` combines accepted records from both files and sorts them by video time. Derive targets from the **reviewed current fields**, not the immutable `proposal` or source excerpts. Preserve IDs, provenance, taxonomy version, evidence modality, and video identity in a derived dataset.

| Training use | Derivation and guardrail |
| --- | --- |
| Context and event prediction | Align accepted intervals to windows. Keep all overlapping facets or record types; the tracks are not exclusive. Atomic events can provide transition and boundary targets. |
| IMU-only context backbone | Synchronize the accepted video timeline with the wearable IMU clock. Use IMU features as input and annotations as targets. |
| Camera/audio gain heads | Compare IMU-only prediction with prediction after adding a modality against the same reviewed targets. **Measured prediction improvement** supplies contrastive information-gain targets. Status, certainty, and subjective importance are not information gain. |
| Error analysis | Slice performance by record type, facet, certainty, evidence modality, participant, and origin. Keep uncertain or restricted cases distinct from clean labels. |

Keep all windows from a participant or recording together when splitting data so adjacent windows cannot leak across train and test. Do not feed transcripts, task annotations, or proposal text into a run presented as IMU-only. The [project proposal](../../initial.md) also uses unsupervised video context clusters; these manual event labels are a complementary reference, not an implicit replacement for that path.

**Missing events are not negative labels by default.** An empty span could be quiet, unreviewed, or a missed event. Use the separate coverage track below before generating negatives or full-range recall metrics. The codebook also calls for a later 0–3 salience pass and linked checkable facts/QA; structured facts require their own review. Do not derive fact or QA supervision from event descriptions alone.

## Derived facts and review tracks

The participant files retain older optional structured and change fields for compatibility. The current Vidat form does not ask humans to fill them. Human-reviewed natural-language events are the source for automatic fact proposals in `structured_facts.json`; only individually verified, source-current facts enter semantic-change exports.

### Structured labels and event links

Verified facts map to six training dimensions: `activity` (including actions, interactions, and object states), `place`, `environment` (including non-speech sounds), `social`, `semantic_content`, and `temporal`. The extractor may assign multiple facts and dimensions to one human event. The narrower `facet` on each fact remains for compatibility and detailed analysis.

Retain the literal `description` as the human source. The extractor proposes one or more atomic `subject`–`relation`–`value` facts per event, with optional object and exact source excerpt. Reviewers correct and verify these in the fact queue. A spoken mention of a bottle and a visible bottle remain distinct through evidence modality and relation. Version the controlled relations and prompt for reproducibility.

Older records may contain `parent_event_id` and `related_event_ids`. The current form does not require these links; the derived timeline groups facts by event ID and time. A future hierarchy pass can link atomic events to stable contexts after evidence review.

### Facet-specific inspected coverage

Use `events/review_coverage.json` with video identity, schema version, revision, and reviewed intervals. Each interval contains `start_s`, `end_s`, `reviewed_modalities`, `complete_facets`, and `annotation_complete`. A facet is complete only when the reviewer deliberately checked for its presence **and absence** over that interval using sufficient media. For example, video review can establish interaction coverage but cannot establish speech-topic coverage without audio or an independently verified transcript. The editor permits partial intervals and facet subsets.

For training, a positive label requires a reviewed event that meets that target's eligibility rules. A negative label requires complete coverage for the target facet and no overlapping positive event. Every other window receives an **unlabeled mask**. Coverage also defines the denominator for recall. Independently annotate a subset without seeing LLM proposals to estimate proposal omissions.

### Change labels, uncertainty, and privacy

Semantic changes are derived from verified facts in time order as `introduced`, `updated`, `ended`, or `reconfirmed`. Unknown prior states stay unknown; the first observation time does not prove when the state became true. Legacy event-level `change_type` and `new_information` fields are retained for older files but are not semantic-change training targets. A semantic change is **not** a sensor's expected information gain.

Separate review acceptance from training eligibility. An accepted but `uncertain`, `unknown`, or `restricted` event may remain in the reference for audit while its target is masked by the current exporter. The existing `review_outcome` field controls event training use. The platform does not track reviewer identity, per the project's annotation workflow.

Use a separate restricted-access privacy track for time intervals such as `face_visible`, `screen_content`, `readable_text`, and policy-defined `private_speech` or `restricted_location`. A region/object reference can be added when needed. Mark reviewed **absence** by category in `privacy_coverage.json`; without it, a missing privacy event is unlabeled. Define these categories against the study's consent, ethics approval, and threat model. A speech topic alone does not establish that speech is private. The pre-capture risk predictor must use only information available before activating the sensitive sensor.

### Derive training tables, not raw-JSON training

Produce versioned, participant-disjoint derived datasets from the reviewed reference. Never train the sensing controller directly on raw event JSON. Keep source hashes, synchronization parameters, taxonomy version, coverage mask, eligibility decision, and split assignment with each derived row.

| Derived dataset | Inputs available to model | Targets |
| --- | --- | --- |
| Temporal context | IMU and permitted prior state | Coarse context, transitions, and uncertainty, with coverage/eligibility masks |
| Sensor utility | Low-cost signals and **past** observations/state at decision time | Offline camera/audio loss improvement for each allowed action |
| Privacy risk | Pre-capture signals and permitted prior state | Restricted privacy exposure labels or calibrated risk |
| Benchmark | Recorded sensor streams and fixed reference | Context reconstruction, temporal accuracy, fact recovery, grounded QA, sensing/energy cost, privacy exposure |

For action `a` at time `t`, use the same verified target and loss on both replay branches:

```text
gain_a(t) = loss(prediction_without_new_observation, reference)
          - loss(prediction_after_observation_a, reference)
```

Run both branches from the **same state immediately before `t`**. The second branch may consume only the simulated camera or audio observation available under that action and its defined capture latency. Use a fixed semantic interpreter across candidate actions. Generate targets under multiple legal sensing histories and record the history, action, cost, target mask, and realized gain. The controller never receives realized gain at decision time; it predicts gain from pre-decision information. Balance stable and changing windows so long quiet periods do not dominate.

Evaluate on held-out participants with frozen prompts, model selection, utility-label generation, and policy thresholds. Compare matched sensing and energy budgets against random, periodic, and heuristic policies, with privacy exposure reported separately. Exact conversation topics may be unpredictable from IMU alone; use coarse context and calibrated uncertainty instead of forcing an IMU-only exact-topic label.

The implemented temporal exporter runs from the repository root:

```bash
python3 -m annotation.platform.training_export <ParticipantName> --step-s 1 --output /path/to/derived
```

It writes `temporal_context.jsonl`, `verified_facts.jsonl`, `semantic_changes.jsonl`, `privacy_exposure.jsonl`, `privacy_targets.jsonl`, and a source-hash `manifest.json`. For each facet/window, it emits a positive target for eligible accepted events, a negative target only inside complete coverage with no unresolved or ineligible overlapping event, and otherwise a null target with a false mask. Privacy negatives likewise require complete category-specific privacy coverage. The current context eligibility rule requires `status: accepted`, `certainty: supported`, and `review_outcome: verified`. A later training job must still align these video-time rows to IMU and apply participant-disjoint splits.

`counterfactual_replay.replay_trials(...)` generates paired losses from a fixed prediction adapter under multiple sensing histories. Its observation records contain `id`, `modality` (`imu`, `camera`, `audio`), and `available_s`; each decision supplies `time_s`, `evaluation_s`, an eligible verified `reference`, candidate observation IDs, action costs, and a target ID. A schedule lists IDs of **past optional observations**. IMU observations are always included. `predict(history, candidate)` receives the same pre-decision history for both branches and **never sees the reference**. `loss(prediction, reference)` scores them separately. The runner rejects future history observations and candidates already present in history. `training_export.utility_rows(...)` then validates shared state/reference and computes loss difference. The export CLI accepts `--trials paired_trials.json` and writes `sensor_utility.jsonl`.

With a trusted adapter module that implements both functions, the replay CLI is:

```bash
python3 -m annotation.platform.counterfactual_replay \
  --observations observations.json --decisions decisions.json \
  --schedules schedules.json --predict my_adapter:predict \
  --loss my_adapter:loss --output paired_trials.json
```

**A fixed trained semantic interpreter and real camera/audio observations are still required** before replay outputs represent empirical utility targets. The replay module does not implement the project's CfC model, extract media features, or align IMU to video. Privacy targets are now masked by category coverage, but a pre-capture privacy predictor has not been trained. There is no reviewer identity tracking, in line with the platform's local workflow.

## Checks before export

- Confirm video identity, duration, transcript alignment, and IMU/video synchronization.
- Confirm accepted descriptions and cut boundaries against recording evidence.
- Review overlap, duplicate IDs, broad inferred claims, and transcript-only accepted labels.
- Exclude pending and rejected proposals from training while retaining them for provenance and proposal-quality analysis.
- Restrict negative sampling and coverage-based metrics to ranges whose inspection has been recorded separately.
