#!/usr/bin/env python3
"""Quickstart: use the liquid model directly (no real dataset needed).

Demonstrates the reusable pieces for other people:
  1. the standalone liquid networks (CfC / LTC) as drop-in RNNs,
  2. the full configurable Active Sensing model with the discussed variations,
  3. an end-to-end run on synthetic data: train -> simulate -> metrics.

Run:
    python examples/quickstart_model.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from active_sensing.eval import AlwaysOnPolicy, duty_cycle, top_k_accuracy

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import torch

from active_sensing.config import Config
from active_sensing.models import LiquidRNN, build_model, ModelDims
from active_sensing.data.synthetic import SyntheticSpec, generate_arrays, build_synthetic_dataset
from active_sensing.train import train_lnn, train_gain_heads
from active_sensing.eval import simulate


def demo_liquid_rnn():
    """The liquid networks are usable on their own as continuous-time RNNs."""
    print("\n# 1. Standalone liquid RNN (CfC)")
    rnn = LiquidRNN(input_size=10, hidden_size=32, cell_type="cfc", mixed_memory=True)
    x = torch.randn(4, 20, 10)                 # (batch, time, features)
    timespans = torch.rand(4, 20) + 0.1        # irregular elapsed times per step
    seq, h_last = rnn(x, timespans=timespans)
    print(f"   out seq {tuple(seq.shape)}, last state {tuple(h_last.shape)}")
    # swap to LTC by cell_type="ltc"; swap to the ncps backend with backend="ncps".


def demo_full_pipeline():
    print("\n# 2-3. Full Active Sensing model on synthetic data")
    cfg = Config()
    cfg.train.device = "cpu"
    cfg.train.epochs = 8
    cfg.train.seq_len = 16
    cfg.lnn.cell_type = "cfc"          # try "ltc"
    cfg.lnn.mixed_memory = False
    cfg.gain.variant = "surprise"      # try "supervised" (needs labels) — Pillar A vs baseline
    cfg.gain.use_physiology = False    # set True to enable the PPG-arousal prior (Pillar B)
    cfg.encoders.imu_embed_dim = 16
    cfg.encoders.imu_window_hz = 10.0
    cfg.encoders.imu_window_seconds = 1.0

    spec = SyntheticSpec(n_steps=1024, n_contexts=4, vision_dim=32, seed=1)
    dims = ModelDims(imu_in_channels=spec.imu_channels, vision_in_dim=spec.vision_dim,
                     n_contexts=spec.n_contexts)

    ds = build_synthetic_dataset(cfg, train=True, spec=spec)
    loader = torch.utils.data.DataLoader(ds, batch_size=8, shuffle=True)

    model = build_model(cfg, dims)
    n_params = sum(p.numel() for p in model.parameters())
    print(f"   model params: {n_params:,}")

    model = train_lnn(model, loader, cfg)
    model = train_gain_heads(model, loader, cfg)

    import numpy as np
    arrays = generate_arrays(cfg, SyntheticSpec(n_steps=400, n_contexts=4, vision_dim=32, seed=2))
    K = spec.n_contexts

    res_on = simulate(model, arrays, cfg, policy=AlwaysOnPolicy(cfg))
    acc = top_k_accuracy(np.eye(K)[res_on.predictions], res_on.context_gt, k=1)
    print(f"   always-on context top-1: {acc:.3f} (chance {1/K:.3f})")

    res = simulate(model, arrays, cfg)   # cost-aware policy
    for m in cfg.gain.modalities:
        print(f"   {m:>6} duty cycle (cost-aware policy): {duty_cycle(res.active[m]):.2%}")


if __name__ == "__main__":
    demo_liquid_rnn()
    demo_full_pipeline()
    print("\nDone.")
