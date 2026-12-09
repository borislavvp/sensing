# Architecture variants

The `contrastive_gain` variant is the original design in `initial.md`: an IMU-driven CfC state, modality adapters, and contrastive gain estimates for camera and audio. Its `efe`, `surprise`, and `supervised` gain criteria remain configuration choices within this variant.

The `system_proposal` variant follows [the proposal diagram](system_proposal.png): it uses the same CfC and encoders, with a utility adjustment from current uncertainty, time since the last rich observation, motion variation, and a coarse audio activity cue. The cue is derived from available mel features; it is not a trained VAD or a raw-speech detector. Both variants use the same replay controller and data arrays.

Set `architecture: contrastive_gain` or `architecture: system_proposal` in the YAML configuration. Both train through `src/active_sensing/old/scripts/03_train.py` and replay through `src/active_sensing/old/scripts/06_evaluate.py`. Use `--trace <path>` to export a JSONL sequence of current context predictions, confidence, timestamps, and activation decisions for later summary evaluation. These traces are not persistent semantic memory.

`--privacy-level strict` disables optional sensors during replay. `balanced` and `research` currently record only decision metadata; neither performs image or voice redaction. The distinction between those two levels is reserved for future raw-media processing and should not be interpreted as a measured privacy difference. Thermal remains a planned ablation because the main egocentric recording has no thermal stream.
