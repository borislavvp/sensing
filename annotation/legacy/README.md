# Archived session-based annotation pilot

This folder retains the original standalone Benchmark screen and design artifacts. The screen is not routed in Vidat. Its session-based API remains in `annotation/platform/legacy_api.py` for existing facts, QA, salience, transcript/video audit, and historical tests. The current annotation workflow uses participant event files and the Video Understanding task.

Do not use the session API for new participant annotations. It writes a separate `annotation/runtime/<session-id>/` JSONL store and does not feed the current `proposed_events.json` / `new_events.json` training export.

Before removing the legacy API, migrate any useful fact/QA and salience features to the participant data contract, migrate existing runtime records if any are retained, and replace its tests with participant-flow coverage. Keep original source annotations unchanged.

The original Vidat source, documentation, and example backend remain under `annotation/ui/` because the project keeps Vidat's existing tasks available.
