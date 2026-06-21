"""Sensor activation policy: per-modality hysteresis state machine.

Implements initial.md §4.1 with the cost-aware criterion from IMPROVEMENTS.md §2.

State per modality:  DORMANT <-> ACTIVE, with
  * activate   when cost_adjusted_gain > theta_high
  * deactivate when cost_adjusted_gain < theta_low  OR  max-on window exceeded
  * min-on window prevents flicker; theta_low < theta_high gives hysteresis.

This is deployment logic (runs on the phone), so it is plain, dependency-free Python and
fully unit-testable without torch.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import GainConfig, PolicyConfig
from ..models.gain_head import cost_adjusted_gain


DORMANT = "DORMANT"
ACTIVE = "ACTIVE"


@dataclass
class _ModalityState:
    state: str = DORMANT
    since_t: float = 0.0      # time the current state was entered


@dataclass
class SensingPolicy:
    """Stateful gating controller for all modalities.

    Call :meth:`step` once per master timestep with the predicted gains; it returns the
    set of modalities that should be ACTIVE (i.e. whose observations may be consumed).
    """
    policy: PolicyConfig
    gain_cfg: GainConfig
    _states: dict[str, _ModalityState] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for m in self.gain_cfg.modalities:
            self._states.setdefault(m, _ModalityState())

    def reset(self) -> None:
        for st in self._states.values():
            st.state, st.since_t = DORMANT, 0.0

    def step(self, t: float, predicted_gains: dict[str, float]) -> dict[str, str]:
        """Advance the state machine to time ``t``. Returns {modality: state}."""
        out: dict[str, str] = {}
        for m, st in self._states.items():
            g = cost_adjusted_gain(predicted_gains.get(m, 0.0), m, self.gain_cfg)
            hi = self.policy.theta_high.get(m, float("inf"))
            lo = self.policy.theta_low.get(m, 0.0)
            min_on = self.policy.min_on_seconds.get(m, 0.0)
            max_on = self.policy.max_on_seconds.get(m, float("inf"))
            elapsed = t - st.since_t

            if st.state == DORMANT:
                if g > hi:
                    st.state, st.since_t = ACTIVE, t
            else:  # ACTIVE
                if elapsed >= max_on:
                    st.state, st.since_t = DORMANT, t      # privacy/energy safeguard
                elif elapsed >= min_on and g < lo:
                    st.state, st.since_t = DORMANT, t      # gain no longer justifies cost
            out[m] = st.state
        return out

    def active_modalities(self) -> list[str]:
        return [m for m, st in self._states.items() if st.state == ACTIVE]
