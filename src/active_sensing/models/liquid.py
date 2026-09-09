"""Liquid neural networks — self-contained PyTorch implementation.

This is the reusable core of the project and is written to stand alone: it depends only on
``torch`` (no ``ncps``), so anyone can drop it into their own code. ``ncps`` is supported as an
optional backend when installed.

Two continuous-time cell types, both consuming the elapsed time ``ts`` between observations so
they behave correctly on irregularly sampled / gappy streams:

  * ``CfCCell`` — Closed-form Continuous-time cell (Hasani et al., 2022). Solver-free: the
    hidden state is a learned time-gated interpolation between two candidate states,
        h' = ff1 * (1 - g(t)) + ff2 * g(t),   g(t) = sigmoid(t_a * ts + t_b),
    where ff1, ff2, t_a, t_b are heads on a shared backbone over [x, h]. Fast and stable.

  * ``LTCCell`` — Liquid Time-Constant cell (Hasani et al., 2021). A small ODE integrated with
    a fused semi-implicit Euler step (``ode_unfolds`` sub-steps per observation):
        h <- (h + dt_k * f * A) / (1 + dt_k * (1/tau + f)),   f = sigmoid(W[x,h]+b),
    giving input-dependent time constants. More expressive, a bit slower.

``LiquidRNN`` wraps a cell into a sequence model with per-step timespans and an optional
LSTM "mixed memory" path for long-range dependencies (the long-sensor-gap requirement).

References: arXiv:2006.04439 (LTC), arXiv:2106.13898 (CfC). See IMPROVEMENTS.md §3.
"""
from __future__ import annotations

import math

import torch
import torch.nn as nn


def lecun_tanh(x: torch.Tensor) -> torch.Tensor:
    """LeCun's scaled tanh (the activation used in the CfC reference implementation)."""
    return 1.7159 * torch.tanh(0.666 * x)


_ACTIVATIONS = {
    "lecun_tanh": lecun_tanh,
    "tanh": torch.tanh,
    "relu": torch.relu,
    "gelu": nn.functional.gelu,
}


def _backbone(in_dim: int, units: int, layers: int, dropout: float, activation: str) -> nn.Module:
    """Shared MLP backbone over [input, hidden]."""
    act = {"lecun_tanh": nn.Tanh, "tanh": nn.Tanh, "relu": nn.ReLU, "gelu": nn.GELU}[activation]
    mods: list[nn.Module] = []
    d = in_dim
    for _ in range(max(1, layers)):
        mods += [nn.Linear(d, units), act()]
        if dropout > 0:
            mods.append(nn.Dropout(dropout))
        d = units
    return nn.Sequential(*mods)


def _as_ts(ts, batch: int, device, dtype) -> torch.Tensor:
    """Normalize an elapsed-time argument to shape (batch, 1)."""
    if ts is None:
        return torch.ones(batch, 1, device=device, dtype=dtype)
    if not torch.is_tensor(ts):
        ts = torch.as_tensor(ts, device=device, dtype=dtype)
    ts = ts.to(device=device, dtype=dtype)
    if ts.dim() == 0:
        ts = ts.expand(batch)
    return ts.reshape(batch, 1)


class CfCCell(nn.Module):
    """Closed-form continuous-time cell. ``mode`` in {"default", "no_gate"}."""

    def __init__(
        self,
        input_size: int,
        hidden_size: int,
        backbone_units: int = 128,
        backbone_layers: int = 1,
        backbone_dropout: float = 0.0,
        activation: str = "lecun_tanh",
        mode: str = "default",
    ) -> None:
        super().__init__()
        if mode not in ("default", "no_gate"):
            raise ValueError(f"CfCCell mode must be 'default' or 'no_gate', got {mode!r}")
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.mode = mode
        self.backbone = _backbone(
            input_size + hidden_size, backbone_units, backbone_layers,
            backbone_dropout, activation,
        )
        self.ff1 = nn.Linear(backbone_units, hidden_size)
        self.ff2 = nn.Linear(backbone_units, hidden_size)
        # Time-gate heads (learned, continuous in elapsed time ts).
        self.time_a = nn.Linear(backbone_units, hidden_size)
        self.time_b = nn.Linear(backbone_units, hidden_size)

    def forward(self, x: torch.Tensor, h: torch.Tensor, ts=None) -> torch.Tensor:
        z = self.backbone(torch.cat([x, h], dim=-1))
        ff1 = torch.tanh(self.ff1(z))
        if self.mode == "no_gate":
            return ff1
        ff2 = torch.tanh(self.ff2(z))
        t = _as_ts(ts, x.shape[0], x.device, x.dtype)
        # Compress elapsed time with log1p before the learned time-gate. Raw seconds across
        # minute-long sensor gaps drive ``time_a*ts`` deep into sigmoid saturation, freezing the
        # gate; log1p keeps small dt ~linear while bounding large gaps to a usable range.
        t = torch.log1p(t.clamp_min(0.0))
        gate = torch.sigmoid(self.time_a(z) * t + self.time_b(z))
        return ff1 * (1.0 - gate) + ff2 * gate


class LTCCell(nn.Module):
    """Liquid time-constant cell with a fused semi-implicit Euler solver."""

    def __init__(
        self,
        input_size: int,
        hidden_size: int,
        backbone_units: int = 128,
        backbone_layers: int = 1,
        backbone_dropout: float = 0.0,
        activation: str = "lecun_tanh",
        ode_unfolds: int = 6,
    ) -> None:
        super().__init__()
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.ode_unfolds = ode_unfolds
        self.backbone = _backbone(
            input_size + hidden_size, backbone_units, backbone_layers,
            backbone_dropout, activation,
        )
        self.rate = nn.Linear(backbone_units, hidden_size)        # liquid rate f in [0,1]
        self.A = nn.Parameter(torch.randn(hidden_size) * 0.1)      # reversal/target
        self._tau_raw = nn.Parameter(torch.zeros(hidden_size))     # softplus -> tau > 0

    def forward(self, x: torch.Tensor, h: torch.Tensor, ts=None) -> torch.Tensor:
        t = _as_ts(ts, x.shape[0], x.device, x.dtype)
        dt = t / self.ode_unfolds
        inv_tau = 1.0 / (nn.functional.softplus(self._tau_raw) + 1e-3)
        for _ in range(self.ode_unfolds):
            f = torch.sigmoid(self.rate(self.backbone(torch.cat([x, h], dim=-1))))
            num = h + dt * f * self.A
            den = 1.0 + dt * (inv_tau + f)
            h = num / den
        return h


class LiquidRNN(nn.Module):
    """Sequence wrapper around a liquid cell.

    Parameters
    ----------
    input_size, hidden_size : int
    cell_type : {"cfc", "ltc"}
    mixed_memory : bool — add an LSTM path for long-range memory (recommended for long gaps).
    backend : {"native", "ncps"} — "ncps" uses the ncps library if installed (falls back to
        native with a warning if not).
    return_sequences : bool — return all hidden states (True) or only the last.
    """

    def __init__(
        self,
        input_size: int,
        hidden_size: int,
        *,
        cell_type: str = "cfc",
        mode: str = "default",
        backbone_units: int = 128,
        backbone_layers: int = 1,
        backbone_dropout: float = 0.0,
        activation: str = "lecun_tanh",
        ode_unfolds: int = 6,
        mixed_memory: bool = False,
        backend: str = "native",
        return_sequences: bool = True,
    ) -> None:
        super().__init__()
        self.hidden_size = hidden_size
        self.cell_type = cell_type
        self.mixed_memory = mixed_memory
        self.return_sequences = return_sequences
        self.backend = backend

        self._ncps = None
        if backend == "ncps":
            self._ncps = self._try_build_ncps(
                input_size, hidden_size, cell_type, mode, backbone_units,
                backbone_layers, mixed_memory,
            )

        if self._ncps is None:
            if backend == "ncps":
                import warnings
                warnings.warn("ncps backend unavailable; using native implementation.")
                self.backend = "native"
            if cell_type == "cfc":
                self.cell: nn.Module = CfCCell(
                    input_size, hidden_size, backbone_units, backbone_layers,
                    backbone_dropout, activation, mode,
                )
            elif cell_type == "ltc":
                self.cell = LTCCell(
                    input_size, hidden_size, backbone_units, backbone_layers,
                    backbone_dropout, activation, ode_unfolds,
                )
            else:
                raise ValueError(f"cell_type must be 'cfc' or 'ltc', got {cell_type!r}")
            if mixed_memory:
                self.lstm = nn.LSTMCell(input_size, hidden_size)

    @staticmethod
    def _try_build_ncps(input_size, hidden_size, cell_type, mode, units, layers, mixed):
        try:
            from ncps.torch import CfC, LTC  # noqa: F401
        except Exception:
            return None
        if cell_type == "cfc":
            from ncps.torch import CfC
            return CfC(
                input_size, hidden_size, mode=mode, backbone_units=units,
                backbone_layers=layers, mixed_memory=mixed, batch_first=True,
                return_sequences=True,
            )
        from ncps.torch import LTC
        return LTC(input_size, hidden_size, mixed_memory=mixed, batch_first=True,
                   return_sequences=True)

    def forward(self, x: torch.Tensor, timespans=None, h0=None, return_state: bool = False):
        """x: (B, T, input_size); timespans: (B, T) or scalar; returns (out, h_last).

        ``return_state=True`` makes ``h_last`` the FULL recurrent state — for the native
        mixed-memory path a ``(h, lstm_h, c)`` tuple — so a caller stepping one timestep at a
        time (the closed-loop simulation) can carry long-range LSTM memory across steps. With
        the default ``return_state=False`` the 2-tuple contract is unchanged: ``h_last`` is the
        cell hidden tensor ``(B, H)``. ``h0`` accepts either form symmetrically.
        """
        if self._ncps is not None:
            # ncps manages mixed memory internally and round-trips its own hidden state.
            return self._ncps(x, h0, timespans=timespans)

        B, T, _ = x.shape
        if isinstance(h0, (tuple, list)):                 # full state handed back to us
            h, lstm_h, c = h0
        else:
            h = torch.zeros(B, self.hidden_size, device=x.device, dtype=x.dtype) if h0 is None else h0
            lstm_h = c = None
        if self.mixed_memory and lstm_h is None:
            c = torch.zeros(B, self.hidden_size, device=x.device, dtype=x.dtype)
            lstm_h = torch.zeros_like(c)

        outs = []
        for t in range(T):
            xt = x[:, t]
            ts_t = None if timespans is None else (
                timespans[:, t] if torch.is_tensor(timespans) and timespans.dim() == 2 else timespans)
            h = self.cell(xt, h, ts_t)
            if self.mixed_memory:
                # LSTM memory runs in parallel on the input and augments the liquid hidden state
                # additively — a long-range memory path the time-gated cell alone lacks (the
                # long-sensor-gap requirement, IMPROVEMENTS.md §3). Prior version merely
                # pre-filtered the input and never reached h.
                lstm_h, c = self.lstm(xt, (lstm_h, c))
                h = h + lstm_h
            outs.append(h)

        seq = torch.stack(outs, dim=1)
        out = seq if self.return_sequences else seq[:, -1]
        if return_state and self.mixed_memory:
            return out, (h, lstm_h, c)
        return out, h


def build_liquid_rnn(cfg, input_size: int) -> LiquidRNN:
    """Construct a LiquidRNN from an LNNConfig (see active_sensing.config.LNNConfig)."""
    return LiquidRNN(
        input_size,
        cfg.hidden_size,
        cell_type=getattr(cfg, "cell_type", "cfc"),
        mode=cfg.mode,
        backbone_units=cfg.backbone_units,
        backbone_layers=cfg.backbone_layers,
        activation=getattr(cfg, "activation", "lecun_tanh"),
        ode_unfolds=getattr(cfg, "ode_unfolds", 6),
        mixed_memory=cfg.mixed_memory,
        backend=getattr(cfg, "backend", "native"),
        return_sequences=True,
    )
