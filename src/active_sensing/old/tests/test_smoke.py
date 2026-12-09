"""End-to-end smoke test: synthetic data -> dataset -> train -> simulate -> metrics.

Proves the whole pipeline runs and actually learns on controllable synthetic data, with NO real
dataset. Requires torch; skips cleanly if absent. Kept tiny so it runs in seconds on CPU.
"""
import pytest

from active_sensing.eval import AlwaysOnPolicy, duty_cycle, top_k_accuracy

torch = pytest.importorskip("torch")

import numpy as np

from active_sensing.config import Config
from active_sensing.data.synthetic import SyntheticSpec, generate_arrays, build_synthetic_dataset
from active_sensing.models import build_model, ModelDims
from active_sensing.train import train_lnn, train_gain_heads
from active_sensing.eval import simulate


def _cfg():
    cfg = Config()
    cfg.timestep_hz = 2.0
    cfg.train.seq_len = 16
    cfg.train.epochs = 8
    cfg.train.batch_size = 8
    cfg.train.device = "cpu"
    cfg.lnn.hidden_size = 24
    cfg.lnn.backbone_units = 24
    cfg.lnn.backbone_layers = 1
    cfg.lnn.mixed_memory = False
    cfg.encoders.imu_embed_dim = 16
    cfg.encoders.imu_window_hz = 10.0
    cfg.encoders.imu_window_seconds = 1.0
    return cfg


def _dims(cfg, spec):
    return ModelDims(imu_in_channels=spec.imu_channels, vision_in_dim=spec.vision_dim,
                     n_contexts=spec.n_contexts, phys_in_channels=7)


@pytest.mark.parametrize("variant", ["efe", "surprise", "supervised"])
def test_pipeline_runs_and_learns(variant):
    cfg = _cfg()
    cfg.gain.variant = variant
    spec = SyntheticSpec(n_steps=1024, n_contexts=4, vision_dim=32, seed=1)

    ds = build_synthetic_dataset(cfg, train=True, spec=spec)
    assert len(ds) > 0
    loader = torch.utils.data.DataLoader(ds, batch_size=cfg.train.batch_size, shuffle=True)

    model = build_model(cfg, _dims(cfg, spec))
    model = train_lnn(model, loader, cfg)
    model = train_gain_heads(model, loader, cfg)

    eval_arrays = generate_arrays(cfg, SyntheticSpec(n_steps=400, n_contexts=4, vision_dim=32, seed=2))
    K, T = spec.n_contexts, len(eval_arrays["context"])

    # Learning check under always-on (camera guaranteed available -> strong signal):
    res_on = simulate(model, eval_arrays, cfg, policy=AlwaysOnPolicy(cfg))
    probs = np.eye(K)[res_on.predictions]
    acc = top_k_accuracy(probs, res_on.context_gt, k=1)
    assert res_on.predictions.shape == (T,)
    assert acc > 1.0 / K + 0.05          # clearly beats uniform chance

    # Cost-aware policy: must run and yield valid duty cycles + gain traces.
    res = simulate(model, eval_arrays, cfg)
    for m in cfg.gain.modalities:
        assert 0.0 <= duty_cycle(res.active[m]) <= 1.0
        assert res.gains[m].shape == (T,)



def test_always_on_baseline_runs():
    cfg = _cfg()
    spec = SyntheticSpec(n_steps=256, n_contexts=4, vision_dim=32, seed=3)
    ds = build_synthetic_dataset(cfg, train=True, spec=spec)
    loader = torch.utils.data.DataLoader(ds, batch_size=8, shuffle=True)
    model = build_model(cfg, _dims(cfg, spec))
    model = train_lnn(model, loader, cfg)
    arrays = generate_arrays(cfg, SyntheticSpec(n_steps=200, n_contexts=4, vision_dim=32, seed=4))
    res = simulate(model, arrays, cfg, policy=AlwaysOnPolicy(cfg))
    # always-on => every modality active at every step
    for m in cfg.gain.modalities:
        assert duty_cycle(res.active[m]) == 1.0


def test_physiology_pipeline_runs():
    """Pillar B end-to-end: physiology-aware gain trains and simulates (synthetic phys)."""
    cfg = _cfg()
    cfg.gain.use_physiology = True
    spec = SyntheticSpec(n_steps=512, n_contexts=4, vision_dim=32, seed=5)
    ds = build_synthetic_dataset(cfg, train=True, spec=spec)
    loader = torch.utils.data.DataLoader(ds, batch_size=8, shuffle=True)
    model = build_model(cfg, _dims(cfg, spec))
    assert model.physio is not None
    model = train_lnn(model, loader, cfg)
    model = train_gain_heads(model, loader, cfg)
    arrays = generate_arrays(cfg, SyntheticSpec(n_steps=200, n_contexts=4, vision_dim=32, seed=6))
    res = simulate(model, arrays, cfg)
    for m in cfg.gain.modalities:
        assert res.gains[m].shape == (200,)

