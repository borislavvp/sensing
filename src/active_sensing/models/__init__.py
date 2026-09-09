"""Models: liquid networks (CfC/LTC), context core, gain variants, physiology, assembly."""
from .liquid import (
    CfCCell,
    LTCCell,
    LiquidRNN,
    build_liquid_rnn,
    lecun_tanh,
)
from .lnn_core import ContextLNN, build_lnn_core
from .gain_head import (
    GainHead,
    build_gain_head,
    cross_entropy_per_step,
    supervised_gain,
    surprise_gain,
    gain_target,
    cost_adjusted_gain,
    true_gain,
)
from .physiology import PPGArousalEncoder, apply_physiology_prior
from .world_model import ObservationModel, PosteriorSurrogate, expected_information_gain
from .adapters import build_adapter
from .active_sensing_model import build_model, ActiveSensingModel, ModelDims

__all__ = [
    # liquid library
    "CfCCell", "LTCCell", "LiquidRNN", "build_liquid_rnn", "lecun_tanh",
    # context core
    "ContextLNN", "build_lnn_core",
    # gain
    "GainHead", "build_gain_head", "cross_entropy_per_step",
    "supervised_gain", "surprise_gain", "gain_target", "cost_adjusted_gain", "true_gain",
    # physiology
    "PPGArousalEncoder", "apply_physiology_prior",
    # expected free energy (world model)
    "ObservationModel", "PosteriorSurrogate", "expected_information_gain",
    # assembly
    "build_adapter", "build_model", "ActiveSensingModel", "ModelDims",
]
