"""Normalize acquired camera/audio observations into uncertain contextual facts."""
from __future__ import annotations

import base64
import json
import os
from urllib.request import Request, urlopen

from .semantic_facts import OUTPUT_SCHEMA, RELATIONS, ID
from .contracts import FACETS

PROMPT_VERSION = "observation-facts-v1"
SYSTEM = """Describe only facts supported by this acquired observation. Use the same
subject/relation/value vocabulary as human reference facts. An image of an open
object proves its observed state, not when or by whom it was opened. Audio/transcript
content cannot establish visual presence. Return zero facts when uncertain. Each fact
needs a calibrated confidence in [0,1], a short description, and its observed source.
Never infer unseen actions, motives, identities, or a previous state."""
FACT_SCHEMA = {
    **OUTPUT_SCHEMA,
    "properties": {"facts": {"type": "array", "items": {
        **OUTPUT_SCHEMA["properties"]["facts"]["items"],
        "properties": {**OUTPUT_SCHEMA["properties"]["facts"]["items"]["properties"],
                       "confidence": {"type": "number", "minimum": 0, "maximum": 1}},
        "required": [*OUTPUT_SCHEMA["properties"]["facts"]["items"]["required"], "confidence"]}}}
}


def normalize(raw: dict, *, source: str, time_s: float, model: str) -> dict:
    if source not in {"camera", "audio"} or not isinstance(time_s, (int, float)) or time_s < 0:
        raise ValueError("invalid observation source or time")
    facts = []
    for row in raw.get("facts", []):
        if (row.get("relation") not in RELATIONS or row.get("facet") not in FACETS
                or not ID.fullmatch(row.get("subject", "")) or not ID.fullmatch(row.get("value", ""))
                or not 0 <= row.get("confidence", -1) <= 1):
            raise ValueError("invalid observation fact")
        if row.get("object") is not None and not ID.fullmatch(row["object"]):
            raise ValueError("invalid observation object")
        facts.append({key: row.get(key) for key in
                      ("subject", "relation", "value", "object", "facet", "confidence", "evidence_excerpt")})
    return {"observation_time_s": time_s, "source": source, "model": model,
            "prompt_version": PROMPT_VERSION, "facts": facts}


def _call(content: list[dict], *, deployment: str) -> dict:
    endpoint = os.environ["AZURE_FOUNDRY_ENDPOINT"].rstrip("/")
    key = os.environ["AZURE_FOUNDRY_API_KEY"]
    payload = {"model": deployment, "temperature": 0,
               "response_format": {"type": "json_schema", "json_schema": {
                   "name": "observation_facts", "strict": True, "schema": FACT_SCHEMA}},
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": content}]}
    req = Request(f"{endpoint}/openai/v1/chat/completions",
                  json.dumps(payload).encode(), {"Content-Type": "application/json", "api-key": key})
    with urlopen(req, timeout=120) as response:
        result = json.load(response)
    return json.loads(result["choices"][0]["message"]["content"])


def interpret_image(image_bytes: bytes, time_s: float, *, mime_type="image/jpeg") -> dict:
    if len(image_bytes) > 10_000_000:
        raise ValueError("image exceeds 10 MB")
    deployment = os.environ["AZURE_FOUNDRY_VISION_DEPLOYMENT"]
    image_url = f"data:{mime_type};base64,{base64.b64encode(image_bytes).decode()}"
    raw = _call([{"type": "text", "text": f"Observation at video time {time_s:.3f}s"},
                 {"type": "image_url", "image_url": {"url": image_url}}], deployment=deployment)
    return normalize(raw, source="camera", time_s=time_s, model=deployment)


def interpret_audio_text(transcript: str, time_s: float) -> dict:
    deployment = os.environ["AZURE_FOUNDRY_TEXT_DEPLOYMENT"]
    raw = _call([{"type": "text", "text": f"Audio transcript at video time {time_s:.3f}s: {transcript}"}],
                deployment=deployment)
    return normalize(raw, source="audio", time_s=time_s, model=deployment)
