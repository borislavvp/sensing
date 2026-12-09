"""Generate reviewable transcript events for one participant.

Run: python -m annotation.platform.propose_events annotation/data/BorislavPavlov
Use --validate-only to inspect source timing without contacting Azure.
"""
from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import hashlib
import json
import os
import statistics
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .contracts import FACETS, EVENT_TYPES, now
from .event_files import atomic_write, load_document, locked, participant_dir, validate_document, video_identity
from .media import probe

PROMPT_VERSION = "transcript-semantic-changes-v2"
SYSTEM_PROMPT = """You annotate only audible information in a time-aligned transcript.
Produce independent, literal events only when speech introduces, changes, or ends
a distinct verifiable topic, request, decision, or factual detail relative to
preceding_words and the current window. Ignore repetition and unchanged discussion. Use
topic_interval/semantic_topic for sustained discussion, atomic_event for a distinct
request or stated fact, and audio_event/acoustic only for explicit sound tokens.
Do not infer what is visible, motives, emotions, identities, relationships, or facts
outside the speech. Existing participant task notes are leads to inspect, never
evidence. Every event must cite real word IDs from the supplied window. Boundaries
will be derived from cited words; do not invent timestamps. Return zero events if
there is no distinct supported information. Preserve the transcript language.
preceding_words are context only: do not cite them or create events within their times.
Do not create a new event for repeated words with no content change."""

EVENT_SCHEMA = {
    "type": "object", "properties": {"events": {"type": "array", "items": {
        "type": "object", "properties": {
            "record_type": {"type": "string", "enum": sorted(EVENT_TYPES)},
            "facet": {"type": "string", "enum": sorted(FACETS)},
            "subtype": {"type": "string"}, "description": {"type": "string"},
            "start_word_id": {"type": "string"}, "end_word_id": {"type": "string"},
            "source_word_ids": {"type": "array", "items": {"type": "string"}}},
        "required": ["record_type", "facet", "subtype", "description", "start_word_id", "end_word_id", "source_word_ids"],
        "additionalProperties": False}}}, "required": ["events"], "additionalProperties": False}


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize_transcript(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("transcript must be a list of timed chunks")
    offsets = [float(x.get("offset_s", 0)) for x in data]
    deltas = [b-a for a,b in zip(offsets, offsets[1:]) if b > a]
    scale = 1000 if deltas and statistics.median(deltas) >= 1000 else 1
    words = []
    for chunk_index, chunk in enumerate(data):
        offset = float(chunk.get("offset_s", 0))
        for word_index, word in enumerate(chunk.get("words", [])):
            if not str(word.get("text", "")).strip():
                continue
            raw_start, raw_end = float(word["start"]), float(word["end"])
            local_start = raw_start-offset if raw_start >= offset else raw_start
            local_end = raw_end-offset if raw_end >= offset else raw_end
            start, end = offset/scale+local_start, offset/scale+local_end
            if end < start and start-end <= 0.02:
                end = start
            if start < 0 or end < start:
                raise ValueError(f"invalid transcript word {chunk_index}:{word_index}")
            words.append({"id": f"w{chunk_index}:{word_index}", "text": word["text"],
                          "start_s": round(start, 3), "end_s": round(end, 3)})
    if not words:
        raise ValueError("transcript contains no timed words")
    return sorted(words, key=lambda word: (word["start_s"], word["end_s"], word["id"]))


def leads_from_sources(base: Path) -> list[dict]:
    leads = []
    commands_path = base / "transcripts" / "transcribed_60s_all_commands.json"
    if commands_path.exists():
        commands = json.loads(commands_path.read_text(encoding="utf-8"))
        for i, item in enumerate(commands):
            if item.get("original_text") and isinstance(item.get("start_time"), (int, float)):
                leads.append({"time_s": item["start_time"], "text": item["original_text"],
                              "source": f"transcripts/{commands_path.name}#{i}", "kind": "command_lead"})
    safe_fields = {"event_context", "main_activities", "vivid_detail", "command", "original_text"}
    for path in sorted((base / "annotations").glob("annotations*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        def walk(value, pointer="", time=None):
            if isinstance(value, dict):
                found_time = next((value[k] for k in ("start_time", "start") if isinstance(value.get(k), (int,float))), time)
                for key, child in value.items():
                    ref = f"{pointer}/{key}"
                    if key in safe_fields and isinstance(child, str) and child.strip() and found_time is not None:
                        leads.append({"time_s": found_time, "text": child[:300],
                                      "source": f"annotations/{path.name}#{ref}", "kind": "task_lead"})
                    elif isinstance(child, (dict, list)):
                        walk(child, ref, found_time)
            elif isinstance(value, list):
                for i, child in enumerate(value):
                    walk(child, f"{pointer}/{i}", time)
        walk(data)
    return leads


def make_windows(words: list[dict], leads: list[dict], width=120, overlap=15) -> list[dict]:
    windows = []
    end = words[-1]["end_s"]
    cursor = 0.0
    while cursor <= end:
        subset = [w for w in words if cursor <= w["start_s"] < cursor+width]
        if subset:
            windows.append({"start_s": cursor, "end_s": cursor+width, "words": subset,
                            "preceding_words": [w for w in words if cursor-30 <= w["start_s"] < cursor][-100:],
                            "leads": [x for x in leads if cursor-5 <= x["time_s"] < cursor+width+5][:40]})
        cursor += width-overlap
    return windows


def call_model(window: dict) -> tuple[list[dict], dict]:
    endpoint = os.environ["AZURE_FOUNDRY_ENDPOINT"].rstrip("/")
    deployment = os.environ["AZURE_FOUNDRY_TEXT_DEPLOYMENT"]
    key = os.environ["AZURE_FOUNDRY_API_KEY"]
    body = {"model": deployment, "temperature": 0,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "transcript_events", "strict": True, "schema": EVENT_SCHEMA}},
            "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                         {"role": "user", "content": json.dumps(window, ensure_ascii=False)}]}
    request = Request(f"{endpoint}/openai/v1/chat/completions",
                      json.dumps(body, ensure_ascii=False).encode(),
                      {"Content-Type": "application/json", "api-key": key})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=120) as response:
                result = json.load(response)
            events = json.loads(result["choices"][0]["message"]["content"])["events"]
            if not isinstance(events, list):
                raise ValueError("model events must be a list")
            return events, result.get("usage", {})
        except HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except (URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)


def proposal_from_output(raw: dict, window: dict, transcript_name: str, duration_s: float) -> dict:
    word_map = {w["id"]: w for w in window["words"]}
    ids = raw["source_word_ids"]
    if not ids or not all(x in word_map for x in ids+[raw["start_word_id"], raw["end_word_id"]]):
        raise ValueError("proposal has missing word citations")
    first, last = word_map[raw["start_word_id"]], word_map[raw["end_word_id"]]
    start, end = first["start_s"], last["end_s"]
    if not 0 <= start <= end <= duration_s:
        raise ValueError("proposal interval is outside video")
    if raw["record_type"] not in EVENT_TYPES or raw["facet"] not in FACETS or not raw["description"].strip():
        raise ValueError("invalid proposal label or description")
    cited = sorted([word_map[x] for x in set(ids+[first["id"],last["id"]])], key=lambda x:x["start_s"])
    if any(w["start_s"] < start-0.01 or w["end_s"] > end+0.01 for w in cited):
        raise ValueError("citation outside proposed interval")
    basis = f"{transcript_name}|{first['id']}|{last['id']}|{raw['record_type']}|{raw['facet']}"
    event_id = "P-" + hashlib.sha256(basis.encode()).hexdigest()[:16]
    excerpt = " ".join(w["text"] for w in cited)[:500]
    content = {"record_type": raw["record_type"], "facet": raw["facet"],
               "subtype": raw["subtype"].strip(), "description": raw["description"].strip(),
               "start_s": start, "end_s": end}
    lead_refs = [{"kind": lead["kind"], "path": lead["source"], "text": lead["text"]}
                 for lead in window["leads"] if abs(lead["time_s"]-start) <= 5][:5]
    return {"event_id": event_id, "origin": "llm", "status": "pending", "certainty": "pending", "taxonomy_version": "1.0", **content,
            "evidence_modality": "transcript", "evidence": [{"modality": "transcript", "start_s": start, "end_s": end}],
            "source_refs": [{"kind": "transcript", "path": f"transcripts/{transcript_name}",
                             "word_ids": [w["id"] for w in cited], "excerpt": excerpt}, *lead_refs],
            "proposal": content.copy(), "reviewed_at": None}


def near_duplicate(a: dict, b: dict) -> bool:
    if a["record_type"] != b["record_type"] or a["facet"] != b["facet"]:
        return False
    ids_a = set(a["source_refs"][0]["word_ids"])
    ids_b = set(b["source_refs"][0]["word_ids"])
    overlap = len(ids_a & ids_b) / max(1, len(ids_a | ids_b))
    similarity = SequenceMatcher(None, a["description"].lower(), b["description"].lower()).ratio()
    return overlap >= 0.5 and similarity >= 0.65


def generate(base: Path, *, validate_only=False, model_call=call_model) -> dict:
    base = participant_dir(base.name)
    videos = sorted(x for x in (base / "video").iterdir() if x.suffix.lower() in {".mp4", ".mov", ".m4v", ".webm"})
    if len(videos) != 1:
        raise ValueError("participant video folder must contain exactly one supported video")
    video = videos[0]
    duration_s = probe(video)["duration_s"]
    transcript = base / "transcripts" / "transcribed_60s_all_transcripts.json"
    words = normalize_transcript(transcript)
    if words[-1]["end_s"] > duration_s + 1:
        raise ValueError(f"transcript ends at {words[-1]['end_s']:.2f}s, beyond video duration {duration_s:.2f}s")
    leads = leads_from_sources(base)
    windows = make_windows(words, leads)
    report = {"participant": base.name, "video": video.name, "duration_s": duration_s,
              "transcript_end_s": words[-1]["end_s"], "word_count": len(words),
              "window_count": len(windows), "lead_count": len(leads)}
    if validate_only:
        return report
    identity = video_identity(video)
    document = load_document(base.name, "proposed", identity, duration_s)
    generated = {}
    usage = []
    invalid_count = 0
    for window in windows:
        rows, tokens = model_call(window)
        usage.append(tokens)
        for raw in rows:
            try:
                item = proposal_from_output(raw, window, transcript.name, duration_s)
            except (ValueError, KeyError, TypeError):
                invalid_count += 1
                continue
            if not any(near_duplicate(item, previous) for previous in generated.values()):
                generated.setdefault(item["event_id"], item)
    target = base / "events" / "proposed_events.json"
    with locked(target):
        document = load_document(base.name, "proposed", identity, duration_s)
        existing = {e["event_id"]: e for e in document["events"]}
        for event_id, item in generated.items():
            if event_id not in existing and not any(near_duplicate(item, previous) for previous in existing.values()):
                existing[event_id] = item
        document["events"] = sorted(existing.values(), key=lambda x: (x["start_s"], x["event_id"]))
        document.update({"prompt_version": PROMPT_VERSION, "model": os.environ.get("AZURE_FOUNDRY_TEXT_DEPLOYMENT"),
                         "input_hashes": {str(transcript.relative_to(base)): file_hash(transcript),
                                          **{str(p.relative_to(base)): file_hash(p) for p in [*(base / "annotations").glob("annotations*.json"), *(base / "transcripts").glob("*commands.json")]}},
                         "usage_by_window": usage, "invalid_output_count": invalid_count, "generated_at": now()})
        validate_document(document, "proposed", duration_s)
        document["revision"] += 1
        atomic_write(target, document)
    return {**report, "proposal_count": len(document["events"]), "invalid_output_count": invalid_count}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("participant_dir", type=Path)
    parser.add_argument("--validate-only", action="store_true", help="check timing and sources without Azure or writing events")
    args = parser.parse_args()
    print(json.dumps(generate(args.participant_dir, validate_only=args.validate_only), indent=2))


if __name__ == "__main__":
    main()
