"""Context LNN — the liquid core wrapped with task heads.

Built on the self-contained ``models.liquid.LiquidRNN`` (CfC/LTC, no hard ncps dependency).

Heads:
  * ``classifier``      h(t) -> distribution over K context clusters (the supervised task).
  * ``predictor``       h(t) -> predicted NEXT context distribution (optional). This makes the
    core a predictive world model; its prediction error / entropy is the intrinsic "surprise"
    that drives the free-energy (Pillar A) sensing variant (STRATEGY.md).
  * ``dynamics``        h(t) -> (mu, log-precision) of the NEXT hidden state (optional). A
    latent-space world model (JEPA/CPC-style): the precision-weighted error between the
    predicted and realized latent is an *intrinsic surprise* signal, computable online from IMU
    alone (no labels, no future observation), deepening Pillar A.

Returns logits, latent states, and (optionally) next-context logits, plus an ``entropy``
helper used everywhere uncertainty / surprise is needed.
"""
from __future__ import annotations

import torch
import torch.nn as nn

from ..config import LNNConfig
from .liquid import build_liquid_rnn


class ContextLNN(nn.Module):
    """Liquid recurrent core + context classifier (+ optional next-step predictors)."""

    def __init__(self, cfg: LNNConfig, input_size: int, n_contexts: int) -> None:
        super().__init__()
        self.rnn = build_liquid_rnn(cfg, input_size)
        self.classifier = nn.Linear(cfg.hidden_size, n_contexts)
        self.predictor = (
            nn.Linear(cfg.hidden_size, n_contexts) if cfg.predictive_head else None
        )
        # Latent-dynamics head: predicts (mu, log-precision) of the next hidden state.
        self.dynamics = (
            nn.Linear(cfg.hidden_size, 2 * cfg.hidden_size)
            if getattr(cfg, "latent_dynamics", False) else None
        )

    def forward(self, x, timespans=None, h0=None, return_state=False):
        """x: (B, T, input_size). Returns dict with logits / states / next_logits / h_last.

        ``return_state=True`` carries the full recurrent state in ``h_last`` (for stepping the
        closed loop one timestep at a time); see ``LiquidRNN.forward``.
        """
        h_seq, h_last = self.rnn(x, timespans=timespans, h0=h0, return_state=return_state)
        out = {
            "logits": self.classifier(h_seq),
            "states": h_seq,
            "h_last": h_last,
            "next_logits": self.predictor(h_seq) if self.predictor is not None else None,
        }
        if self.dynamics is not None:
            mu, logprec = self.dynamics(h_seq).chunk(2, dim=-1)
            out["next_state_mu"] = mu
            out["next_state_logprec"] = logprec.clamp(-8.0, 8.0)
        return out

    @staticmethod
    def entropy(logits: torch.Tensor) -> torch.Tensor:
        """Predictive entropy (uncertainty / surprise proxy), summed over classes."""
        p = torch.softmax(logits, dim=-1)
        return -(p * torch.log(p.clamp_min(1e-9))).sum(-1)

    @staticmethod
    def latent_surprise(states, next_state_mu, next_state_logprec) -> torch.Tensor:
        """Precision-weighted next-latent prediction error -> (B, T) intrinsic surprise.

        At step t the dynamics head predicted the distribution of h(t+1); ``latent_surprise`` is
        the Gaussian NLL (up to a constant) of the realized h(t+1) under that prediction. The
        realized state is a stop-gradient *target* (JEPA-style) so the objective cannot be
        minimized by collapsing the representation. Step 0 reuses step 1's value as a pad.
        """
        pred_mu = next_state_mu[:, :-1]
        pred_logprec = next_state_logprec[:, :-1]
        target = states[:, 1:].detach()
        prec = pred_logprec.exp()
        s = 0.5 * (prec * (target - pred_mu) ** 2 - pred_logprec).sum(-1)   # (B, T-1)
        return torch.cat([s[:, :1], s], dim=1)                              # (B, T)


def build_lnn_core(cfg: LNNConfig, input_size: int, n_contexts: int) -> ContextLNN:
    """Backwards-compatible factory returning a ContextLNN.

    NOTE: the returned module's ``forward`` now yields a dict (richer than the old tuple) to
    support the predictive world-model / surprise variant. Callers should read
    ``out["logits"]`` / ``out["states"]`` / ``out["h_last"]``.
    """
    return ContextLNN(cfg, input_size, n_contexts)
