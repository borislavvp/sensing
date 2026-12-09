# Semantic-change annotation codebook

Inspect the entire assigned range, including quiet periods, and mark facet-specific reviewed coverage. Create an event when the recording introduces, changes, or concludes a distinct verifiable contextual fact. Continued observation of an unchanged activity, object state, place, sound, or topic does not create another event. A record is not a judgment of personal importance. Use seconds from the beginning of the original full recording.

For each candidate occurrence, ask: did a new context begin, did an established state change or end, or did a distinct interaction, outcome, request, or factual detail occur? If none applies, skip the event but keep the inspected coverage. Describe **one independently checkable occurrence per event**; split unrelated actions into separate cuts. Do not infer when a state began merely because it is first seen.

## Event tracks

| Track | Make a record when | Example |
|---|---|---|
| `context_interval` | A stable activity, place type, or environment persists | Seated at a desk using nail tools |
| `atomic_event` | An action, object interaction, or state changes | Opens a polish bottle |
| `audio_event` | A distinctive sound starts, ends, or changes | Alarm sounds |
| `topic_interval` | Speech changes topic or conveys a distinct request or factual detail | Asks for nail-care advice |

Use facets `activity`, `place`, `object`, `interaction`, `environment`, `social`, `acoustic`, `semantic_topic`, and `temporal`. Keep overlapping processes separate. Group repetitive motions within one activity interval; add an atomic event when it changes what can be accurately said about the episode. Name an object as specifically as the evidence supports. Mark whether it is visible, spoken about, or both in the description and evidence. Use anonymous IDs or observable roles for other people, never inferred identities or relationships. Human reviewers enter a short sentence, facet, cut, and evidence; structured facts and semantic changes are derived later.

Every event has start/end seconds, a literal short description, modality and interval of evidence, and uncertainty where the boundary or label is approximate. `unknown`, `not_observed`, `restricted`, and `pending` have different meanings; missing data is not a negative observation. Reviewers should mark their entire assigned range inspected, even where they add no event.

## Facts and importance

Create one independently checkable proposition per fact, linked to an event and exact evidence. Clearly audible requests and factual details may become facts; coarse speech topics are separate intervals. Do not turn participant motivations, emotions, plans, expected answers, or recalled impressions into observed facts without independent evidence.

After factual review is locked, rate observer events for usefulness in reconstructing the episode: `0` repetitive/background, `1` minor detail, `2` material change, `3` major transition or distinctive interaction. Low-rated events stay in the fact repository. Give one of the protocol's salience reasons. Resolve conflicting or AI-flagged claims from source evidence. Check question answer correctness, evidence sufficiency, ambiguity, and leakage. The local app does not record annotator identity.
