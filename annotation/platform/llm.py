"""Azure Foundry text model candidate extraction; no candidate is gold."""
from __future__ import annotations

import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import time

PROMPT_VERSION = "participant-claims-v2"
SYSTEM = """Extract candidate observable information from one EgoIntrospect participant record.
Return JSON only: {"claims":[{"category": string, "claim": string,
"source_fields": [string], "original_start_s": number|null,
"original_end_s": number|null, "verification_status":"pending_evidence_review"}],
"participant_relevance":{"kind": string, "original_content": string,
"original_reason": string}}.
Each claim must cite exact field paths in the provided record (for nested arrays use
paths such as vivid_details.0.vivid_detail). Keep factual claims
separate from motivation, emotion, expected response, future plan, and preference.
A participant statement is a lead to inspect, not evidence that it occurred.
Do not infer missing fields or assert visual presence from a spoken mention.
Preserve source language in candidate claims. Return zero claims if none qualify."""


def extract(record: dict) -> dict:
    endpoint = os.environ["AZURE_FOUNDRY_ENDPOINT"].rstrip("/")
    deployment = os.environ["AZURE_FOUNDRY_TEXT_DEPLOYMENT"]
    key = os.environ["AZURE_FOUNDRY_API_KEY"]
    url = f"{endpoint}/openai/v1/chat/completions"
    payload = {"model": deployment, "temperature": 0,
               "response_format": {"type": "json_object"},
               "messages": [{"role": "system", "content": SYSTEM},
                            {"role": "user", "content": json.dumps({"task": record["task"], "source_id": record["id"], "record": record["original"]}, ensure_ascii=False)}]}
    req = Request(url, json.dumps(payload, ensure_ascii=False).encode(),
                  {"Content-Type": "application/json", "api-key": key})
    with urlopen(req, timeout=120) as response:
        data = json.load(response)
    output = json.loads(data["choices"][0]["message"]["content"])
    original = record["original"]
    for claim in output.get("claims", []):
        if not claim.get("source_fields") or any(not _field_exists(original, field) for field in claim["source_fields"]):
            raise ValueError("LLM claim has invalid source field citation")
        claim["verification_status"] = "pending_evidence_review"
    return {"id": record["id"], "task": record["task"], "source_sha256": record["source_sha256"],
            "prompt_version": PROMPT_VERSION, "model": deployment, "claims": output.get("claims", []),
            "participant_relevance": output.get("participant_relevance", {}), "usage": data.get("usage", {})}


def _field_exists(data, dotted_path: str) -> bool:
    if not isinstance(dotted_path, str) or not dotted_path: return False
    value = data
    for part in dotted_path.split("."):
        if isinstance(value, dict) and part in value: value = value[part]
        elif isinstance(value, list) and part.isdecimal() and int(part) < len(value): value = value[int(part)]
        else: return False
    return True


def audit_transcript(events: list[dict], transcript: list[dict]) -> dict:
    """Post-lock audio/text audit. Flags only; never edits gold."""
    endpoint = os.environ["AZURE_FOUNDRY_ENDPOINT"].rstrip("/")
    deployment = os.environ["AZURE_FOUNDRY_TEXT_DEPLOYMENT"]
    key = os.environ["AZURE_FOUNDRY_API_KEY"]
    system = """Compare locked human events with this timestamped transcript.
Return JSON {"flags":[{"kind":"missed_event|unsupported_claim|label_inconsistency|timing_problem",
"event_id":string|null,"start_s":number,"end_s":number,"reason":string,
"transcript_segment_ids":[string]}]}.
Only flag matters directly supported by the provided transcript. Cite segment IDs.
Do not infer visual events, intentions, or identities. Do not rewrite annotations.
Return an empty flags array when evidence is insufficient."""
    body = {"model": deployment, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": json.dumps({"events": events, "transcript": transcript}, ensure_ascii=False)}]}
    req = Request(f"{endpoint}/openai/v1/chat/completions", json.dumps(body, ensure_ascii=False).encode(),
                  {"Content-Type": "application/json", "api-key": key})
    with urlopen(req, timeout=120) as response: data = json.load(response)
    output = json.loads(data["choices"][0]["message"]["content"])
    known = {str(x["id"]) for x in transcript}
    for flag in output.get("flags", []):
        if not flag.get("transcript_segment_ids") or any(str(x) not in known for x in flag["transcript_segment_ids"]):
            raise ValueError("audit flag lacks valid transcript citation")
    return {"flags": output.get("flags", []), "usage": data.get("usage", {}), "model": deployment}


def analyze_video_clip(clip_path) -> dict:
    """Call Content Understanding analyzeBinary on a local bounded MP4 clip."""
    endpoint = os.environ["AZURE_CONTENT_UNDERSTANDING_ENDPOINT"].rstrip("/")
    key = os.environ["AZURE_CONTENT_UNDERSTANDING_KEY"]
    analyzer = os.environ.get("AZURE_VIDEO_ANALYZER", "prebuilt-videoSearch")
    version = os.environ.get("AZURE_CONTENT_UNDERSTANDING_API_VERSION", "2025-11-01")
    region = os.environ.get("AZURE_PROCESSING_LOCATION")
    if not region: raise ValueError("AZURE_PROCESSING_LOCATION must be set explicitly")
    from urllib.parse import quote
    url = (f"{endpoint}/contentunderstanding/analyzers/{quote(analyzer)}:analyzeBinary"
           f"?api-version={quote(version)}&processingLocation={quote(region)}")
    payload = clip_path.read_bytes()
    if len(payload) > 200_000_000: raise ValueError("clip exceeds Azure direct-upload limit")
    req = Request(url, payload, {"Content-Type": "video/mp4", "Ocp-Apim-Subscription-Key": key})
    with urlopen(req, timeout=180) as response:
        operation = response.headers.get("Operation-Location")
        if not operation: raise ValueError("Azure response lacks Operation-Location")
    for _ in range(60):
        time.sleep(5)
        with urlopen(Request(operation, headers={"Ocp-Apim-Subscription-Key": key}), timeout=60) as response:
            result = json.load(response)
        status = result.get("status", "").lower()
        if status == "succeeded": return result
        if status in {"failed", "canceled"}: raise ValueError(f"Azure video analysis {status}: {result.get('error')}")
    raise TimeoutError("Azure video analysis did not finish within five minutes")


def video_review_flags(events: list[dict], analysis: dict, clip_start_s: float, clip_end_s: float) -> dict:
    """Compare Azure's video observations with locked events, using text model."""
    endpoint = os.environ["AZURE_FOUNDRY_ENDPOINT"].rstrip("/")
    deployment = os.environ["AZURE_FOUNDRY_TEXT_DEPLOYMENT"]
    key = os.environ["AZURE_FOUNDRY_API_KEY"]
    system = """You are auditing locked human annotations against a video analyzer result.
Return JSON only: {"flags":[{"kind":"missed_event|unsupported_claim|label_inconsistency|timing_problem",
"event_id":string|null,"start_s":number,"end_s":number,"reason":string,"evidence_excerpt":string}]}.
All times must use the original full-recording time axis. The analyzer is fallible and samples sparsely.
Only flag a concrete discrepancy with an excerpt from the analyzer output; do not declare a human label wrong.
Do not infer speech content, emotion, private intent, or identity from visuals. Return no flags when uncertain."""
    content = {"clip_start_s": clip_start_s, "clip_end_s": clip_end_s, "locked_events": events,
               "analysis": analysis.get("result", analysis)}
    body = {"model": deployment, "temperature": 0, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": json.dumps(content, ensure_ascii=False)[:100000]}]}
    req = Request(f"{endpoint}/openai/v1/chat/completions", json.dumps(body, ensure_ascii=False).encode(),
                  {"Content-Type": "application/json", "api-key": key})
    with urlopen(req, timeout=120) as response: data = json.load(response)
    output = json.loads(data["choices"][0]["message"]["content"])
    from .core import validate_interval
    for flag in output.get("flags", []):
        validate_interval(flag["start_s"], flag["end_s"], clip_end_s)
        if flag["start_s"] < clip_start_s or not flag.get("evidence_excerpt"):
            raise ValueError("video audit flag lacks valid evidence")
    return {"flags": output.get("flags", []), "usage": data.get("usage", {}), "model": deployment}
