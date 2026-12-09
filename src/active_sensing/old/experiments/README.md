# Experiments

Run the alignment gate with `python src/active_sensing/old/experiments/exp00_alignment.py dataset/p1 --config src/active_sensing/old/configs/default.yaml`, then the IMU sufficiency gate with `python src/active_sensing/old/experiments/exp01_imu_sufficiency.py dataset/p1 --config src/active_sensing/old/configs/default.yaml`.

The local `dataset/alignment/` utilities and `alignment_metadata.json` support manual multi-device alignment. `exp00_alignment.py` consumes that metadata and produces aligned data; `exp01_imu_sufficiency.py` compares IMU sources using the aligned timeline. `exp02_imu_visual_transitions.py` explores visual-transition triggers on p5.

Model comparisons use `python src/active_sensing/old/scripts/03_train.py --synthetic --config src/active_sensing/old/configs/default.yaml` and `python src/active_sensing/old/scripts/06_evaluate.py --synthetic --checkpoint outputs/synthetic/model.pt --trace outputs/synthetic/trace.jsonl`. Set `architecture: system_proposal` in a YAML config to train the alternate model. Use separate checkpoint paths for each architecture.

Real recordings under `dataset/` are research data. Do not regenerate or overwrite them as part of experiments.
