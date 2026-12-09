"""Shared annotation taxonomy, clocks, and interval validation."""
from __future__ import annotations

import math
from datetime import datetime, timezone

EVENT_TYPES = {"context_interval", "atomic_event", "audio_event", "topic_interval"}
FACETS = {"activity", "place", "object", "interaction", "environment", "social",
          "acoustic", "semantic_topic", "temporal", "unclassified"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_interval(start: float, end: float, duration: float) -> None:
    if not all(isinstance(x, (int, float)) and math.isfinite(x)
               for x in (start, end, duration)) or not 0 <= start <= end <= duration:
        raise ValueError("interval must be finite and within recording duration")


def validate_event(event: dict, duration: float) -> None:
    if event.get("record_type") not in EVENT_TYPES:
        raise ValueError("invalid record_type")
    if event.get("facet") not in FACETS:
        raise ValueError("invalid facet")
    validate_interval(event["start_s"], event["end_s"], duration)
    for evidence in event.get("evidence", []):
        validate_interval(evidence["start_s"], evidence["end_s"], duration)
        if evidence.get("modality") not in {"video", "audio", "transcript"}:
            raise ValueError("invalid evidence modality")
