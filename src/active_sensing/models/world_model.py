"""Expected-free-energy sensing (Pillar A, STRATEGY.md) — the world-model machinery.

The supervised CE-gap and the realized-entropy "surprise" gain (``gain_head.py``) both score a
modality *after* its observation has been paid for, then regress a head to that scalar. That is
architecturally identical to a labeled regression and does not express the headline claim:
*activate a sensor when the **expected** reduction in prediction uncertainty justifies the cost*.

This module makes that claim concrete and computable **from the IMU-only state h(t), before any
sensor fires** — the epistemic value term of the expected free energy:

    EFE_gain_m(t) = H( p(context | h) )  -  E_{e_m ~ q(e_m | h)} [ H( p(context | h, e_m) ) ]

i.e. *current* context uncertainty minus the *expected* uncertainty after observing modality m,
where the expectation is taken over the model's own prediction of what it would see. The
cost/pragmatic term is added later by the cost-aware activation criterion (``criteria.py``).

Two small learned pieces approximate the two unknowns, both trained self-supervised against the
frozen core (no context labels needed):

  * ``ObservationModel``  q(e_m | h) — a diagonal-Gaussian generative model of modality m's
    embedding given the always-on state. Lets us *sample* plausible observations to look ahead.
  * ``PosteriorSurrogate`` p(context | h, e_m) — a cheap head that maps (state, a candidate
    embedding) to a context belief, distilled from the full IMU+m model. Lets us score each
    imagined observation without running the whole fusion+RNN forward.

At inference only ``h`` is needed, so the look-ahead stays on the always-on (phone) budget.
"""
from __future__ import annotations

import torch
import torch.nn as nn

from .lnn_core import ContextLNN


class ObservationModel(nn.Module):
    """q(e_m | h): state -> diagonal-Gaussian (mu, logvar) over a modality embedding."""

    def __init__(self, state_dim: int, emb_dim: int, hidden: int = 64) -> None:
        super().__init__()
        self.body = nn.Sequential(nn.Linear(state_dim, hidden), nn.ReLU())
        self.mu = nn.Linear(hidden, emb_dim)
        self.logvar = nn.Linear(hidden, emb_dim)

    def forward(self, h: torch.Tensor):
        z = self.body(h)
        # Clamp logvar for numerical stability (avoids exploding/vanishing variances).
        return self.mu(z), self.logvar(z).clamp(-8.0, 8.0)

    def nll(self, h: torch.Tensor, e: torch.Tensor) -> torch.Tensor:
        """Per-element Gaussian negative log-likelihood of a real embedding ``e`` (B,T,E)."""
        mu, logvar = self(h)
        return 0.5 * (logvar + (e - mu) ** 2 / logvar.exp()).sum(-1)  # (B,T), const dropped


class PosteriorSurrogate(nn.Module):
    """p(context | h, e_m): (state, candidate embedding) -> context logits (K).

    Distilled from the full IMU+m model so it approximates the true posterior cheaply, taking a
    *candidate* embedding (real during training, sampled at look-ahead time).
    """

    def __init__(self, state_dim: int, emb_dim: int, n_contexts: int, hidden: int = 64) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(state_dim + emb_dim, hidden), nn.ReLU(),
            nn.Linear(hidden, n_contexts),
        )

    def forward(self, h: torch.Tensor, e: torch.Tensor) -> torch.Tensor:
        return self.net(torch.cat([h, e], dim=-1))


def expected_information_gain(
    states: torch.Tensor,
    classifier: nn.Module,
    obs_model: ObservationModel,
    posterior: PosteriorSurrogate,
    *,
    n_samples: int = 4,
) -> torch.Tensor:
    """E[H(prior)] - E[H(posterior)] for one modality, from IMU-only ``states`` (B,T,H) -> (B,T).

    ``n_samples <= 0`` uses the predictive mean only (deterministic, cheapest) — handy for the
    on-device policy where a single look-ahead is enough.
    """
    h_cur = ContextLNN.entropy(classifier(states))           # (B,T) current uncertainty
    mu, logvar = obs_model(states)
    if n_samples and n_samples > 0:
        std = (0.5 * logvar).exp()
        acc = torch.zeros_like(h_cur)
        for _ in range(n_samples):
            e = mu + std * torch.randn_like(std)             # reparameterized sample
            acc = acc + ContextLNN.entropy(posterior(states, e))
        h_post = acc / n_samples
    else:
        h_post = ContextLNN.entropy(posterior(states, mu))
    return h_cur - h_post                                     # expected uncertainty reduction
