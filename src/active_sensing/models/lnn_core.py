"""LNN context core — closed-form continuous-time (CfC) recurrent state.

Maintains a continuous latent state h(t) from the (irregular, gappy) fused input x(t)
and emits a distribution over K context clusters (initial.md §5.3).

Why CfC (IMPROVEMENTS.md §3): the time-gated memory natively handles irregular sampling
and long sensor gaps, and trains 1-5 orders of magnitude faster than ODE-solver LNNs.
We use the maintained ``ncps`` library; ``mixed_memory=True`` adds an LSTM-style cell for
long-range dependencies (the "can it hold context across minutes?" risk).

The CfC consumes elapsed-time information between steps via its ``timespans`` input, so we
pass real inter-step ``dt`` rather than assuming a fixed rate.
"""
from __future__ import annotations

from ..config import LNNConfig


def build_lnn_core(cfg: LNNConfig, input_size: int, n_contexts: int):
    """Return a torch.nn.Module wrapping ncps.torch.CfC + a context classifier head.

    forward(x, timespans, h0=None) ->
        logits:  FloatTensor[B, T, n_contexts]
        h_seq:   FloatTensor[B, T, hidden_size]   (latent states)
        h_last:  final hidden state
    """
    import torch
    import torch.nn as nn
    from ncps.torch import CfC

    class LNNCore(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.rnn = CfC(
                input_size,
                cfg.hidden_size,
                mode=cfg.mode,
                backbone_units=cfg.backbone_units,
                backbone_layers=cfg.backbone_layers,
                mixed_memory=cfg.mixed_memory,
                batch_first=True,
                return_sequences=True,
            )
            self.classifier = nn.Linear(cfg.hidden_size, n_contexts)

        def forward(self, x, timespans=None, h0=None):
            # x: [B, T, input_size]; timespans: [B, T] inter-step dt in seconds.
            h_seq, h_last = self.rnn(x, h0, timespans=timespans)
            logits = self.classifier(h_seq)
            return logits, h_seq, h_last

        @staticmethod
        def entropy(logits):
            """Predictive entropy = uncertainty(t) (initial.md §5.3)."""
            p = torch.softmax(logits, dim=-1)
            return -(p * torch.log(p.clamp_min(1e-9))).sum(-1)

    return LNNCore()
