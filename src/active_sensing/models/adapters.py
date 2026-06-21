"""Per-modality adapters: raw sensor observation + state -> fused input contribution.

Each modality m has an adapter that projects its encoder embedding into the LNN input
space, optionally conditioned on the current state h(t). Adapters are the *plug-in*
point: adding a new sensor = new encoder + adapter + gain head, no backbone retrain
(initial.md §3, §5.5).
"""
from __future__ import annotations


def build_adapter(in_dim: int, out_dim: int, state_dim: int = 0):
    """Return a torch.nn.Module: (embedding[, state]) -> FloatTensor[B, out_dim].

    If ``state_dim > 0`` the adapter is FiLM-conditioned on h(t).
    """
    import torch
    import torch.nn as nn

    class Adapter(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.proj = nn.Linear(in_dim, out_dim)
            self.cond = nn.Linear(state_dim, out_dim * 2) if state_dim > 0 else None
            self.act = nn.ReLU()

        def forward(self, emb, state=None):
            z = self.proj(emb)
            if self.cond is not None and state is not None:
                gamma, beta = self.cond(state).chunk(2, dim=-1)
                z = gamma * z + beta
            return self.act(z)

    return Adapter()
