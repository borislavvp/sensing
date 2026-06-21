"""Active Sensing: IMU-driven selective multimodal perception.

Package layout (see README.md and IMPROVEMENTS.md for the rationale behind each piece):

    active_sensing.config       Typed config (dataclasses) + YAML loading.
    active_sensing.data         Parsing, loading, cross-device sync, aligned Dataset.
    active_sensing.context      Unsupervised context clustering (Phase 0 labels).
    active_sensing.encoders     IMU / vision / audio encoders (Phase 1).
    active_sensing.models       CfC LNN core, gain heads, modality adapters (Phase 2/3).
    active_sensing.policy       Hysteresis sensing state machine (cost-aware gating).
    active_sensing.train        Training loops (LNN context model, gain heads).
    active_sensing.eval         Offline simulation, metrics, privacy, agreement.
    active_sensing.utils        Timestamp/units helpers, logging.

Design rule: heavy deps (torch, ncps, open_clip, ...) are imported lazily *inside*
functions/classes so the package and its unit tests import cleanly on a bare environment.
This mirrors the defensive style already used in dataset/ring_file_parser.py.
"""

__version__ = "0.1.0"
