# EgoIntrospect local annotation pilot

This is a human-first annotation workflow. The original EgoIntrospect records and media are read only. Model outputs are candidates or review flags; a human verifies every gold fact.

## Launch

Install the Python dependencies with `pip install -e '.[annotation]'`, and have Node/npm and ffmpeg/ffprobe available. From the repository root run:

```bash
python3 -m annotation.platform.app
```

Open `http://127.0.0.1:8766/#/`. On a clean checkout the command installs and builds the vendored Vidat UI first. There is no sign-in, account setup, or recording ID. In Vidat's task selector, choose **Video Understanding Annotation**, then click **Open video** and select a local video. The browser opens the file directly without uploading or copying it. The original Vidat tasks remain available in the same menu.

Use the timeline slider to seek through the recording and **Space** to play or pause. Clicking the video marks the beginning of a cut without pausing it. Press **M** (or **End & annotate**) to stop and open the event form. In the popup, drag either edge of the cut to adjust its start or end, or use the numeric fields for precise times. **Replay cut** plays only the adjusted interval; Space also pauses or replays it. Write one directly observable occurrence, select video or audio evidence, and save. The event form does not require a category or record type. Saved events appear beside the slider and in the scrollable event list; click one to edit or delete it. Shortcuts are listed under the player. Drafts save automatically on the local server using the file name, size, and modification time; no video is uploaded. Click **Export JSON** for a portable backup, and **Load annotations** to restore one.

Runtime records live in `annotation/runtime/` (ignored by Git). The server binds to loopback only. Use a trusted machine; without accounts, anyone with local access to the server can read and edit annotations. Do not expose this server to a network.

## Review order

1. Open the participant video in Vidat and choose **Video Understanding Annotation**.
2. Review AI proposals against the recording, adjust cuts, and accept or reject them. Add missed events manually.
3. Mark context and privacy inspection ranges in **Review tracks**. See the [data protocol](data/README.md) for complete-facet and training-mask rules.

The event form now asks for one factual occurrence in natural language; annotators do not fill structured labels or before/after states. After review, run `python3 -m annotation.platform.semantic_facts <ParticipantName> --limit 30` for a first pilot of up to 30 accepted events. It writes pending proposals to `events/structured_facts.json`. Reopen the video and use **Structured facts** in the review panel to correct, verify, or reject each proposal against recording evidence. Reruns preserve existing fact reviews. The exporter writes only source-current, verified facts and derived semantic changes to separate files. The model needs Azure Foundry text credentials; no live model call is made when annotating manually.

The older session-based fact/QA and Azure audit pilot is retained separately in [legacy](legacy/README.md). Its records do not feed the participant event export.

## Azure text model

Set `AZURE_FOUNDRY_ENDPOINT`, `AZURE_FOUNDRY_TEXT_DEPLOYMENT`, and `AZURE_FOUNDRY_API_KEY` before transcript proposal generation. The text deployment must support structured JSON Schema output. Confirm permission, region, and retention settings before sending participant transcripts. Prompt version and token usage are saved with proposal outputs. The older video-audit setup is documented in [legacy](legacy/README.md).

## Transcript event proposals

Use `annotation/data/<ParticipantName>/` with `participant.json`, one video in `video/`, transcript JSON in `transcripts/`, original EgoIntrospect task files in `annotations/`, and generated/reviewed files in `events/`. `BorislavPavlov` is the canonical P3 participant folder; the duplicate `annotation/data/P3` copy was removed. Put the matching video in `BorislavPavlov/video/` and open that same file in Vidat. The browser matches the selected video to its participant folder by file name, size, and modification time.

From the repository root, validate timing before using Azure:

```bash
python3 -m annotation.platform.propose_events annotation/data/BorislavPavlov --validate-only
```

The command requires exactly one video in the participant's `video/` folder and blocks if the normalized transcript extends beyond its duration. It assumes transcript and video start times are aligned. After validation, set the Foundry text environment variables above and run the same command without `--validate-only`. The deployment must support structured JSON Schema output. The model receives transcript windows plus nearby command/task leads, but only cited transcript words can support proposals. It writes `events/proposed_events.json`; re-runs preserve all human decisions and edits.

Vidat automatically loads `proposed_events.json` and `new_events.json` when the opened video matches the participant folder. AI events start `pending`. The review queue beside the player supports text search, status and facet filters, ten-minute recording sections, a ±5-minute filter around the playhead, and **Next pending**. Press `/` to focus search and `J`/`K` to move through visible events. The queue uses virtual scrolling so long recordings can contain many events; the recording slider shows a compact event density overview. Open an event, replay and adjust the cut, then explicitly **Accept** or **Reject** it; the decision updates `proposed_events.json`. New manual events are accepted on save and go to `new_events.json`. Only accepted events are returned by `annotation.platform.event_files.accepted_events()` for later training export. No annotator identity is recorded. Existing local manual drafts migrate to `new_events.json` when possible.

Each event stores a stable ID, `record_type`, one primary `facet`, optional `subtype`, a literal description, `start_s`/`end_s` on the video's seconds axis, evidence interval and modality, origin, and status. AI events also retain exact transcript word IDs, an excerpt, any task leads, and an immutable original proposal. The human-reviewed fields stay separate from that proposal snapshot. The event files record video identity, duration, schema version, prompt version, model, input hashes, and token usage. See [the event contract](data/README.md).

Older event files may contain facet-specific labels, context links, and change fields. New manual events use an internal `unclassified` facet until structured fact extraction assigns their contextual categories. The **Review tracks** panel saves inspected facet/modality ranges to `events/review_coverage.json`, privacy exposure intervals to `events/privacy_events.json`, and category-specific privacy inspection to `events/privacy_coverage.json`. Mark a range complete only after checking both presence and absence for every selected category.

For a participant with one matching video, create masked temporal training labels with:

```bash
python3 -m annotation.platform.training_export BorislavPavlov --step-s 1 --output /path/to/derived
```

The command writes `temporal_context.jsonl`, `privacy_exposure.jsonl`, `privacy_targets.jsonl`, and a source-hash manifest. It does not align IMU. A model-agnostic causal replay runner is available in `annotation.platform.counterfactual_replay`; it needs real observations and a fixed trained prediction adapter. If paired baseline/action losses have been generated from such a replay, add `--trials paired_trials.json` to write `sensor_utility.jsonl`. See the [protocol](data/README.md) for eligibility and masking rules.

## Current limits

The Vidat task supports manual segment annotation, participant event files, proposal review, and JSON export. Real P3 and P5 videos are absent here, so full annotation throughput and Azure proposal generation have not been tested on those recordings. Azure calls have not been exercised because deployments and credentials are unavailable in this workspace. The Vidat route is `/#/`.
