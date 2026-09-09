"""Evaluation report: run the policy comparison + ablations and assemble the metrics table.

Ties eval/* together (initial.md §7). Given a trained model and a recording's ``arrays``,
runs the configured policies/baselines through the offline simulation and computes the full
metric set: context accuracy, temporal fragmentation, per-modality duty cycle, sensitive-context
exposure (privacy), and gain↔gaze agreement.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import Config
from .simulate import simulate, AlwaysOnPolicy, RandomPolicy
from .metrics import top_k_accuracy, fragmentation_score, duty_cycle
from .privacy import PrivacyConfig, sensitive_context_exposure
from .agreement import gain_attention_correlation


@dataclass
class PolicyReport:
    name: str
    top1: float
    fragmentation: float
    duty: dict
    privacy_exposure: float
    gain_gaze_corr: dict = field(default_factory=dict)


def _one_hot_probs(preds, K):
    import numpy as np
    return np.eye(K)[preds]


def evaluate_policy(model, arrays, cfg: Config, *, name: str, policy=None,
                    n_contexts: int, privacy: PrivacyConfig | None = None) -> PolicyReport:
    res = simulate(model, arrays, cfg, policy=policy)
    probs = _one_hot_probs(res.predictions, n_contexts)
    top1 = top_k_accuracy(probs, res.context_gt, k=1)
    frag = fragmentation_score(res.predictions)
    duty = {m: duty_cycle(res.active[m]) for m in res.active}

    priv = 0.0
    if privacy is not None and "camera" in res.active:
        priv = sensitive_context_exposure(res.context_gt, res.active["camera"], privacy)

    corr = {}
    if arrays.get("gaze_dwell") is not None:
        for m in res.gains:
            corr[m] = gain_attention_correlation(res.gains[m], arrays["gaze_dwell"])

    return PolicyReport(name, top1, frag, duty, priv, corr)


def run_report(model, arrays, cfg: Config, *, n_contexts: int,
               privacy: PrivacyConfig | None = None, random_duty: float = 0.3):
    """Compare ours vs baselines (B1 always-on, B4 random). Returns list[PolicyReport]."""
    reports = [
        evaluate_policy(model, arrays, cfg, name="ours (cost-aware)", policy=None,
                        n_contexts=n_contexts, privacy=privacy),
        evaluate_policy(model, arrays, cfg, name="B1 always-on",
                        policy=AlwaysOnPolicy(cfg), n_contexts=n_contexts, privacy=privacy),
        evaluate_policy(model, arrays, cfg, name="B4 random",
                        policy=RandomPolicy(cfg, duty=random_duty), n_contexts=n_contexts,
                        privacy=privacy),
    ]
    return reports


def format_report(reports) -> str:
    """Pretty-print a list of PolicyReport as an aligned table."""
    lines = [f"{'policy':<20} {'top1':>6} {'frag':>6} {'duty(cam/aud)':>16} {'priv':>6}"]
    lines.append("-" * 60)
    for r in reports:
        duty = "/".join(f"{r.duty.get(m, 0):.2f}" for m in ("camera", "audio"))
        lines.append(f"{r.name:<20} {r.top1:>6.3f} {r.fragmentation:>6.3f} "
                     f"{duty:>16} {r.privacy_exposure:>6.3f}")
    return "\n".join(lines)
