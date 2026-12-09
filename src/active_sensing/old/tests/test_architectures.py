"""Both architecture choices share the same replay contract."""
import pytest

torch = pytest.importorskip("torch")

from active_sensing.config import Config
from active_sensing.data.synthetic import SyntheticSpec, generate_arrays
from active_sensing.eval.simulate import simulate
from active_sensing.models import ModelDims, build_model


@pytest.mark.parametrize("architecture", ["contrastive_gain", "system_proposal"])
def test_architecture_replay_without_audio(architecture):
    cfg = Config()
    cfg.architecture = architecture
    cfg.lnn.hidden_size = 16
    cfg.lnn.backbone_units = 16
    cfg.lnn.backbone_layers = 1
    cfg.encoders.imu_embed_dim = 12
    cfg.encoders.imu_window_seconds = 1
    cfg.encoders.imu_window_hz = 10
    arrays = generate_arrays(cfg, SyntheticSpec(n_steps=8, n_contexts=4, vision_dim=32))
    arrays.pop("audio_feat")
    model = build_model(cfg, ModelDims(vision_in_dim=32, n_contexts=4))
    result = simulate(model, arrays, cfg, privacy_level="strict")
    assert len(result.retained) == 8
    assert all(not any(row["active"].values()) for row in result.retained)
    assert all(0 <= row["confidence"] <= 1 for row in result.retained)
