import argparse
import csv
import os
import math
from datetime import datetime, timezone
import wave
from typing import List, Tuple, Optional


def _parse_iso8601_timestamp_to_seconds(ts: str) -> float:
    """
    解析如 '2025-12-20T02:24:53.808Z' 的时间戳，返回 epoch seconds(float)。
    """
    s = (ts or "").strip()
    if not s:
        raise ValueError("empty timestamp")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def read_watch_imu_file(input_file: str) -> Tuple[List[float], List[Tuple[float, float, float]]]:
    """
    读取 Apple Watch 导出的 IMU CSV：
    - timestamp (ISO8601, e.g. 2025-...Z)
    - motionUserAccelerationX/Y/Z

    返回：
    - timestamps_sec: epoch seconds
    - accel_xyz: [(x,y,z), ...]
    """
    timestamps_sec: List[float] = []
    accel_xyz: List[Tuple[float, float, float]] = []

    with open(input_file, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = [
            "timestamp",
            "motionUserAccelerationX",
            "motionUserAccelerationY",
            "motionUserAccelerationZ",
        ]
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"CSV missing required columns: {missing}")

        for row in reader:
            try:
                ts = _parse_iso8601_timestamp_to_seconds(row["timestamp"])
                x = float(row["motionUserAccelerationX"])
                y = float(row["motionUserAccelerationY"])
                z = float(row["motionUserAccelerationZ"])
            except Exception:
                # 跳过异常/缺失行，保证输出稳定
                continue
            timestamps_sec.append(ts)
            accel_xyz.append((x, y, z))

    if len(timestamps_sec) < 2:
        raise ValueError("Not enough valid rows to estimate sample rate (need >= 2).")

    return timestamps_sec, accel_xyz



def _estimate_average_sample_rate_hz(timestamps_sec: List[float]) -> float:
    t0, t1 = timestamps_sec[0], timestamps_sec[-1]
    duration = float(t1 - t0)
    if duration <= 0:
        raise ValueError(f"Invalid duration from timestamps: {duration}")
    return len(timestamps_sec) / duration


def _write_wav_int16_3ch(output_wav_path: str, sample_rate_hz_int: int, frames_int16_interleaved: bytes):
    os.makedirs(os.path.dirname(output_wav_path), exist_ok=True)
    with wave.open(output_wav_path, "wb") as wf:
        wf.setnchannels(3)
        wf.setsampwidth(2)  # int16
        wf.setframerate(int(sample_rate_hz_int))
        wf.writeframes(frames_int16_interleaved)


def watch_imu2wav(input_file: str, output_file: Optional[str] = None) -> str:
    timestamps_sec, accel_xyz = read_watch_imu_file(input_file)

    # 采样率：全程平均（Hz）
    avg_sr = _estimate_average_sample_rate_hz(timestamps_sec)
    wav_sr = int(round(avg_sr))
    if wav_sr <= 0:
        raise ValueError(f"Invalid estimated sample rate: {avg_sr}")

    # 归一化并转 int16（3 通道）
    max_abs = 0.0
    for x, y, z in accel_xyz:
        max_abs = max(max_abs, abs(x), abs(y), abs(z))

    scale = 32767.0 / max_abs if max_abs > 0 else 1.0

    # interleave: x0,y0,z0,x1,y1,z1,...
    import array

    pcm = array.array("h")
    for x, y, z in accel_xyz:
        for v in (x, y, z):
            s = int(round(v * scale))
            s = max(-32768, min(32767, s))
            pcm.append(s)

    if output_file is None:
        base = os.path.splitext(os.path.basename(input_file))[0]
        output_file = os.path.join(os.path.dirname(input_file), f"{base}_motionUserAcceleration.wav")

    _write_wav_int16_3ch(output_file, wav_sr, pcm.tobytes())

    duration = (len(accel_xyz) / float(wav_sr)) if wav_sr > 0 else 0.0
    print("\n--- Watch IMU → WAV ---")
    print(f"Input: {input_file}")
    print(f"Samples: {len(accel_xyz)}")
    print(f"Duration (from WAV): {duration:.2f} s")
    print(f"Estimated avg sample rate: {avg_sr:.3f} Hz -> WAV sample rate: {wav_sr} Hz")
    print(f"Output: {output_file}")
    return output_file



if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input_file", "-i", type=str, required=True)
    parser.add_argument("--output_file", "-o", type=str, default=None, help="Output wav path (default: next to input).")
    args = parser.parse_args()
    watch_file = args.input_file
    if not watch_file.endswith(".csv"):
        raise ValueError("Input file must be a csv file, high_<time>.csv")
    watch_imu2wav(watch_file, output_file=args.output_file)