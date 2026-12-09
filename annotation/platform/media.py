"""Read-only media inspection and bounded clip extraction."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


def probe(path: Path) -> dict:
    result = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                            check=True, capture_output=True, text=True)
    data = json.loads(result.stdout)
    streams = data["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not video: raise ValueError("recording has no video stream")
    duration = float(data["format"].get("duration") or video.get("duration") or 0)
    if duration <= 0: raise ValueError("recording duration unavailable")
    return {"duration_s": duration, "video_codec": video.get("codec_name"),
            "width": video.get("width"), "height": video.get("height"),
            "fps": video.get("avg_frame_rate"), "audio_codec": audio.get("codec_name") if audio else None,
            "audio_sample_rate": int(audio["sample_rate"]) if audio and audio.get("sample_rate") else None}


def clip(path: Path, start_s: float, end_s: float, output: Path) -> None:
    if end_s <= start_s or end_s - start_s > 120: raise ValueError("audit clip must be 0–120 seconds")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(start_s), "-i", str(path),
                    "-t", str(end_s-start_s), "-map", "0:v:0", "-map", "0:a?", "-vf", "scale='min(1280,iw)':-2",
                    "-c:v", "libx264", "-crf", "30", "-preset", "veryfast", "-c:a", "aac", str(output)], check=True)
