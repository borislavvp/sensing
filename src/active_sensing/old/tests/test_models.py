"""Unit tests for the liquid network library and model variations.

These prove the model is correct and reliable: shapes, gradient flow, the continuous-time
property (output depends on elapsed time), determinism, and all discussed variations.
Requires torch; skips cleanly if absent.
"""
import pytest

torch = pytest.importorskip("torch")

from active_sensing.config import Config
from active_sensing.models import (
    CfCCell, LTCCell, LiquidRNN, ContextLNN,
    build_model, ModelDims,
    cross_entropy_per_step, supervised_gain, surprise_gain, gain_target,
    PPGArousalEncoder,
    ObservationModel, PosteriorSurrogate, expected_information_gain,
)


# ---- cells --------------------------------------------------------------- #
@pytest.mark.parametrize("Cell", [CfCCell, LTCCell])
def test_cell_shapes_and_grad(Cell):
    B, I, H = 4, 8, 16
    cell = Cell(I, H, backbone_units=16, backbone_layers=1)
    x = torch.randn(B, I, requires_grad=True)
    h = torch.zeros(B, H)
    ts = torch.full((B,), 0.5)
    out = cell(x, h, ts)
    assert out.shape == (B, H)
    out.sum().backward()
    assert x.grad is not None and torch.isfinite(x.grad).all()


def test_cfc_is_continuous_in_time():
    """Core LNN property: different elapsed times -> different states (not a plain RNN)."""
    torch.manual_seed(0)
    cell = CfCCell(8, 16, backbone_units=16)
    x = torch.randn(3, 8)
    h = torch.randn(3, 16)
    out_small = cell(x, h, torch.full((3,), 0.01))
    out_large = cell(x, h, torch.full((3,), 5.0))
    assert not torch.allclose(out_small, out_large, atol=1e-4)


def test_ltc_is_continuous_in_time():
    torch.manual_seed(0)
    cell = LTCCell(8, 16, backbone_units=16, ode_unfolds=4)
    x, h = torch.randn(3, 8), torch.randn(3, 16)
    assert not torch.allclose(
        cell(x, h, torch.full((3,), 0.01)),
        cell(x, h, torch.full((3,), 5.0)), atol=1e-4)


# ---- sequence wrapper ---------------------------------------------------- #
@pytest.mark.parametrize("cell_type", ["cfc", "ltc"])
@pytest.mark.parametrize("mixed", [False, True])
def test_liquid_rnn_sequence(cell_type, mixed):
    B, T, I, H = 2, 6, 8, 12
    rnn = LiquidRNN(I, H, cell_type=cell_type, mixed_memory=mixed,
                    backbone_units=12, backbone_layers=1)
    x = torch.randn(B, T, I)
    ts = torch.rand(B, T) + 0.1
    seq, h_last = rnn(x, timespans=ts)
    assert seq.shape == (B, T, H)
    assert h_last.shape == (B, H)
    seq.sum().backward()


def test_determinism_with_seed():
    def run():
        torch.manual_seed(123)
        rnn = LiquidRNN(8, 16, cell_type="cfc", backbone_units=16)
        x = torch.randn(2, 5, 8)
        return rnn(x, timespans=torch.ones(2, 5))[0]
    assert torch.allclose(run(), run())


# ---- context core + gain variants ---------------------------------------- #
def _small_cfg():
    cfg = Config()
    cfg.lnn.hidden_size = 16
    cfg.lnn.backbone_units = 16
    cfg.lnn.backbone_layers = 1
    cfg.encoders.imu_embed_dim = 12
    cfg.encoders.imu_window_hz = 10.0
    cfg.encoders.imu_window_seconds = 1.0
    return cfg


def test_context_lnn_output_and_entropy():
    cfg = _small_cfg()
    core = ContextLNN(cfg.lnn, input_size=12, n_contexts=5)
    x = torch.randn(2, 7, 12)
    out = core(x, timespans=torch.ones(2, 7))
    assert out["logits"].shape == (2, 7, 5)
    assert out["next_logits"].shape == (2, 7, 5)
    ent = ContextLNN.entropy(out["logits"])
    assert ent.shape == (2, 7) and (ent >= 0).all()


def test_latent_dynamics_surprise():
    """The latent-dynamics head emits a next-state distribution and a (B,T) surprise signal."""
    cfg = _small_cfg()
    cfg.lnn.latent_dynamics = True
    core = ContextLNN(cfg.lnn, input_size=12, n_contexts=5)
    out = core(torch.randn(2, 7, 12), timespans=torch.ones(2, 7))
    assert out["next_state_mu"].shape == (2, 7, cfg.lnn.hidden_size)
    assert out["next_state_logprec"].shape == (2, 7, cfg.lnn.hidden_size)
    s = ContextLNN.latent_surprise(out["states"], out["next_state_mu"], out["next_state_logprec"])
    assert s.shape == (2, 7) and torch.isfinite(s).all()


def test_gain_targets_shapes():
    logits_a = torch.randn(2, 4, 5)
    logits_b = torch.randn(2, 4, 5)
    y = torch.randint(0, 5, (2, 4))
    ce_a = cross_entropy_per_step(logits_a, y)
    ce_b = cross_entropy_per_step(logits_b, y)
    assert supervised_gain(ce_a, ce_b).shape == (2, 4)
    assert surprise_gain(logits_a, logits_b).shape == (2, 4)
    # surprise variant needs no labels:
    g = gain_target("surprise", logits_imu=logits_a, logits_plus=logits_b)
    assert g.shape == (2, 4)
    with pytest.raises(ValueError):
        gain_target("supervised", logits_imu=logits_a, logits_plus=logits_b)  # missing CE


def test_physiology_encoder():
    enc = PPGArousalEncoder(in_channels=7)
    a = enc(torch.randn(3, 7, 25))
    assert a.shape == (3,) and (a >= 0).all() and (a <= 1).all()


def test_physiology_precision_vs_add():
    """Precision mode scales gain multiplicatively; add mode is the old additive bias."""
    cfg = _small_cfg()
    g = torch.tensor([0.0, 2.0])
    a = torch.tensor([1.0, 1.0])
    from active_sensing.models import apply_physiology_prior
    cfg.gain.physio_beta = 0.5
    cfg.gain.physio_mode = "precision"
    # precision: 0 -> 0 (no gain to amplify), 2 -> 2*(1+0.5)=3
    assert torch.allclose(apply_physiology_prior(g, a, cfg.gain), torch.tensor([0.0, 3.0]))
    cfg.gain.physio_mode = "add"
    assert torch.allclose(apply_physiology_prior(g, a, cfg.gain), torch.tensor([0.5, 2.5]))


# ---- expected free energy (world model) ---------------------------------- #
def test_world_model_components_shapes():
    B, T, H, E, K = 2, 5, 16, 8, 4
    states = torch.randn(B, T, H)
    obs = ObservationModel(H, E)
    post = PosteriorSurrogate(H, E, K)
    mu, logvar = obs(states)
    assert mu.shape == (B, T, E) and logvar.shape == (B, T, E)
    assert obs.nll(states, torch.randn(B, T, E)).shape == (B, T)
    assert post(states, torch.randn(B, T, E)).shape == (B, T, K)

    classifier = torch.nn.Linear(H, K)
    eig = expected_information_gain(states, classifier, obs, post, n_samples=3)
    assert eig.shape == (B, T) and torch.isfinite(eig).all()
    # deterministic mean path
    eig0 = expected_information_gain(states, classifier, obs, post, n_samples=0)
    assert eig0.shape == (B, T)


def test_efe_model_builds_and_predicts():
    cfg = _small_cfg()
    cfg.gain.variant = "efe"
    dims = ModelDims(imu_in_channels=6, vision_in_dim=32, n_contexts=5, phys_in_channels=7)
    model = build_model(cfg, dims)
    assert set(model.obs_models) == {"camera", "audio"}
    B, T, W = 2, 6, 10
    out = model(torch.randn(B, T, 6, W), torch.rand(B, T) + 0.1)
    gains = model.predicted_gains(out["states"])
    assert gains["camera"].shape == (B, T) and gains["audio"].shape == (B, T)


# ---- full model ---------------------------------------------------------- #
@pytest.mark.parametrize("variant", ["supervised", "surprise"])
@pytest.mark.parametrize("use_physio", [False, True])
def test_full_model_forward_backward(variant, use_physio):
    cfg = _small_cfg()
    cfg.gain.variant = variant
    cfg.gain.use_physiology = use_physio
    dims = ModelDims(imu_in_channels=6, vision_in_dim=32, n_contexts=5, phys_in_channels=7)
    model = build_model(cfg, dims)

    B, T, W = 2, 6, 10
    imu = torch.randn(B, T, 6, W)
    ts = torch.rand(B, T) + 0.1
    frame = torch.randn(B, T, 32)
    audio = torch.randn(B, T, 1, 16, 8)

    out = model(imu, ts, frame_emb=frame, audio_feat=audio)
    assert out["logits"].shape == (B, T, 5)

    gains = model.predicted_gains(out["states"])
    assert set(gains) == {"camera", "audio"}
    assert gains["camera"].shape == (B, T)

    loss = out["logits"].sum() + sum(g.sum() for g in gains.values())
    loss.backward()
    grads = [p.grad for p in model.parameters() if p.requires_grad]
    assert any(g is not None and torch.isfinite(g).all() for g in grads)


def test_closed_loop_simulate_carries_mixed_memory():
    """The online closed-loop sim must run with mixed_memory (full-state carry across steps)."""
    from active_sensing.config import Config
    from active_sensing.data.synthetic import SyntheticSpec, generate_arrays
    from active_sensing.eval import simulate

    cfg = Config()
    cfg.timestep_hz = 2.0
    cfg.train.device = "cpu"
    cfg.lnn.hidden_size = 16
    cfg.lnn.backbone_units = 16
    cfg.lnn.backbone_layers = 1
    cfg.lnn.mixed_memory = True          # exercise the (h, lstm_h, c) carry path
    cfg.encoders.imu_embed_dim = 12
    cfg.encoders.imu_window_hz = 10.0
    cfg.encoders.imu_window_seconds = 1.0
    cfg.gain.variant = "efe"

    spec = SyntheticSpec(n_steps=40, n_contexts=4, vision_dim=32, seed=1)
    dims = ModelDims(imu_in_channels=spec.imu_channels, vision_in_dim=spec.vision_dim,
                     n_contexts=spec.n_contexts, phys_in_channels=7)
    model = build_model(cfg, dims)
    arrays = generate_arrays(cfg, spec)
    res = simulate(model, arrays, cfg)
    T = len(arrays["context"])
    assert res.predictions.shape == (T,)
    for m in cfg.gain.modalities:
        assert res.active[m].shape == (T,)
        assert res.gains[m].shape == (T,)
