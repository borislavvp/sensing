"""Unit tests for pure-logic modules that need no ML stack (numpy only)."""
from active_sensing.config import Config
from active_sensing.config import GainConfig, PolicyConfig
from active_sensing.policy import SensingPolicy, ACTIVE, DORMANT
from active_sensing.eval.metrics import (
    fragmentation_score, duty_cycle, attention_event_coverage, mask_to_intervals,
)


# ---- config -------------------------------------------------------------- #
def test_config_defaults_and_override(tmp_path):
    cfg = Config.load(None)
    assert cfg.lnn.hidden_size == 128
    yaml = tmp_path / "c.yaml"
    yaml.write_text("lnn:\n  hidden_size: 64\ntimestep_hz: 4.0\n")
    cfg2 = Config.load(yaml)
    assert cfg2.lnn.hidden_size == 64
    assert cfg2.timestep_hz == 4.0


def test_config_rejects_unknown_key(tmp_path):
    yaml = tmp_path / "c.yaml"
    yaml.write_text("nonsense: 1\n")
    try:
        Config.load(yaml)
        assert False, "should have raised"
    except KeyError:
        pass


# ---- policy hysteresis --------------------------------------------------- #
def _policy():
    gc = GainConfig(modalities=["camera"], lambda_cost={"camera": 0.0}, cost={"camera": 0.0})
    pc = PolicyConfig(
        theta_high={"camera": 0.10}, theta_low={"camera": 0.04},
        min_on_seconds={"camera": 1.0}, max_on_seconds={"camera": 5.0},
    )
    return SensingPolicy(pc, gc)


def test_policy_activates_above_high_threshold():
    pol = _policy()
    assert pol.step(0.0, {"camera": 0.0})["camera"] == DORMANT
    assert pol.step(1.0, {"camera": 0.2})["camera"] == ACTIVE


def test_policy_hysteresis_holds_between_thresholds():
    pol = _policy()
    pol.step(0.0, {"camera": 0.2})           # activate
    # gain in the hysteresis band (between low and high) -> stays ACTIVE
    assert pol.step(2.0, {"camera": 0.06})["camera"] == ACTIVE


def test_policy_min_on_prevents_flicker():
    pol = _policy()
    pol.step(0.0, {"camera": 0.2})           # activate at t=0
    # below low but within min_on window -> must stay ACTIVE
    assert pol.step(0.5, {"camera": 0.0})["camera"] == ACTIVE
    # after min_on and below low -> deactivate
    assert pol.step(1.5, {"camera": 0.0})["camera"] == DORMANT


def test_policy_max_on_safeguard():
    pol = _policy()
    pol.step(0.0, {"camera": 0.2})           # activate
    # high gain but past max_on -> forced DORMANT (privacy/energy safeguard)
    assert pol.step(6.0, {"camera": 0.9})["camera"] == DORMANT


# ---- metrics ------------------------------------------------------------- #
def test_fragmentation_score():
    assert fragmentation_score([0, 0, 0]) == 0.0
    assert fragmentation_score([0, 1, 0, 1]) == 1.0


def test_duty_cycle():
    assert duty_cycle([True, False, True, False]) == 0.5


def test_mask_to_intervals_and_coverage():
    times = [0, 1, 2, 3, 4, 5]
    mask = [False, True, True, False, True, False]
    intervals = mask_to_intervals(times, mask)
    assert intervals == [(1.0, 2.0), (4.0, 4.0)]
    # event at t=1.5 is covered; event at t=3.5 is not
    cov = attention_event_coverage([1.5, 3.5], intervals)
    assert cov == 0.5
