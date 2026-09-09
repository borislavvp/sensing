"""Evaluation: offline simulation, metrics, privacy, agreement analysis."""
from .metrics import (
    top_k_accuracy,
    fragmentation_score,
    duty_cycle,
    attention_event_coverage,
    mask_to_intervals,
)
from .privacy import PrivacyConfig, frame_sensitivity, sensitive_context_exposure
from .agreement import (
    gain_attention_correlation,
    fixation_dwell_signal,
    event_locked_gain,
)
from .simulate import simulate, SimResult, AlwaysOnPolicy, RandomPolicy
from .report import PolicyReport, evaluate_policy, run_report, format_report

__all__ = [
    "top_k_accuracy",
    "fragmentation_score",
    "duty_cycle",
    "attention_event_coverage",
    "mask_to_intervals",
    "PrivacyConfig",
    "frame_sensitivity",
    "sensitive_context_exposure",
    "gain_attention_correlation",
    "fixation_dwell_signal",
    "event_locked_gain",
    "simulate",
    "SimResult",
    "AlwaysOnPolicy",
    "RandomPolicy",
    "PolicyReport",
    "evaluate_policy",
    "run_report",
    "format_report",
]
