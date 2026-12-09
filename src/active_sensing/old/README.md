# Earlier active-sensing research workflow

This folder keeps the earlier experiment runners, YAML configuration, examples, tests, and research documentation together. Reusable model, data, synchronization, policy, and evaluation modules remain in the parent `active_sensing` package. New video-understanding annotation work lives in `annotation/`.

Run commands from the repository root. For example:

```bash
python src/active_sensing/old/scripts/run_pipeline.py dataset/p1 --config src/active_sensing/old/configs/default.yaml
python src/active_sensing/old/experiments/exp02_imu_visual_transitions.py --serve-existing
pytest -q src/active_sensing/old/tests
```

The `outputs/` directory stays at the repository root because it contains generated research artifacts and is ignored by Git. Do not move or regenerate recorded data in `dataset/` as part of cleanup.
