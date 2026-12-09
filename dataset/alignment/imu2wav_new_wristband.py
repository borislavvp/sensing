import os
import argparse
import wave
import csv
from typing import List, Tuple, Optional

def parse_args():
    parser = argparse.ArgumentParser(description="Convert IMU CSV to WAV for annotation/alignment.")
    parser.add_argument(
        "--input",
        "-i",
        dest="data_file_path",
        required=True,
        help="Path to imu.csv (must contain timestamp, ax, ay, az, gx, gy, gz columns).",
    )
    parser.add_argument(
        "--sample-rate",
        "-r",
        dest="output_sample_rate",
        type=int,
        default=None,
        help="Output WAV sample rate (Hz). If not specified, will be estimated from timestamp intervals.",
    )
    parser.add_argument(
        "--channels",
        "-c",
        dest="channels",
        choices=["accel", "gyro", "all"],
        default="accel",
        help="Which channels to include: 'accel' (ax, ay, az), 'gyro' (gx, gy, gz), or 'all' (all 6 channels). Default: accel",
    )
    return parser.parse_args()

def write_wav_int16_mono(output_wav_path: str, sample_rate_hz: int, pcm_int16):
    """
    写 16-bit PCM 单声道 WAV
    pcm_int16: numpy int16 array 或任何支持 .tobytes() 的对象
    """
    os.makedirs(os.path.dirname(output_wav_path) if os.path.dirname(output_wav_path) else ".", exist_ok=True)
    with wave.open(output_wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # int16
        wf.setframerate(int(sample_rate_hz))
        wf.writeframes(pcm_int16.tobytes(order="C") if hasattr(pcm_int16, "tobytes") else bytes(pcm_int16))

def write_wav_int16_multichannel(output_wav_path: str, sample_rate_hz: int, channels_data: List, num_channels: int):
    """
    写 16-bit PCM 多声道 WAV（交错格式）
    channels_data: List of numpy int16 arrays, one per channel
    num_channels: number of channels
    """
    os.makedirs(os.path.dirname(output_wav_path) if os.path.dirname(output_wav_path) else ".", exist_ok=True)
    
    # Interleave channels: ch0_sample0, ch1_sample0, ..., chN_sample0, ch0_sample1, ...
    import array
    pcm = array.array("h")
    num_samples = len(channels_data[0])
    for i in range(num_samples):
        for ch_idx in range(num_channels):
            pcm.append(channels_data[ch_idx][i])
    
    with wave.open(output_wav_path, "wb") as wf:
        wf.setnchannels(num_channels)
        wf.setsampwidth(2)  # int16
        wf.setframerate(int(sample_rate_hz))
        wf.writeframes(pcm.tobytes())

def estimate_sample_rate(timestamps_ms: List[int]) -> float:
    """
    从时间戳间隔估算采样率（Hz）
    """
    if len(timestamps_ms) < 2:
        raise ValueError("Need at least 2 timestamps to estimate sample rate")
    
    # 计算时间间隔（毫秒）
    intervals = []
    for i in range(1, len(timestamps_ms)):
        interval = timestamps_ms[i] - timestamps_ms[i-1]
        if interval > 0:  # 忽略重复或无效的时间戳
            intervals.append(interval)
    
    if not intervals:
        raise ValueError("No valid timestamp intervals found")
    
    # 计算平均间隔
    avg_interval_ms = sum(intervals) / len(intervals)
    
    # 转换为采样率（Hz）
    sample_rate_hz = 1000.0 / avg_interval_ms
    
    return sample_rate_hz

def main():
    args = parse_args()
    data_file_path = args.data_file_path
    
    # 重依赖延迟导入
    import numpy as np
    
    # --- Read Data ---
    print(f"Reading IMU data from: {data_file_path}")
    try:
        # IMU CSV 格式：第一行是列名，第二行是单位说明，第三行开始是数据
        timestamps_ms = []
        ax_data = []
        ay_data = []
        az_data = []
        gx_data = []
        gy_data = []
        gz_data = []
        
        with open(data_file_path, "r", encoding="utf-8-sig") as f:  # utf-8-sig 自动处理 BOM
            reader = csv.reader(f)
            # 跳过第一行（列名）
            header = next(reader)
            # 跳过第二行（单位说明）
            units = next(reader)
            
            # 读取数据
            for row in reader:
                if len(row) < 7:
                    continue
                try:
                    # 处理可能的 BOM 或空格
                    ts_str = row[0].strip().lstrip('\ufeff')
                    ts = int(ts_str)
                    ax = float(row[1])
                    ay = float(row[2])
                    az = float(row[3])
                    gx = float(row[4])
                    gy = float(row[5])
                    gz = float(row[6])
                    
                    timestamps_ms.append(ts)
                    ax_data.append(ax)
                    ay_data.append(ay)
                    az_data.append(az)
                    gx_data.append(gx)
                    gy_data.append(gy)
                    gz_data.append(gz)
                except (ValueError, IndexError):
                    continue
        
        if len(timestamps_ms) < 2:
            print("Error: Not enough valid data rows (need >= 2).")
            return 1
            
    except FileNotFoundError:
        print(f"Error: File not found at {data_file_path}")
        return 1
    except Exception as e:
        print(f"Error reading file: {e}")
        return 1
    
    # --- Estimate Sample Rate ---
    if args.output_sample_rate:
        OUTPUT_SAMPLE_RATE = args.output_sample_rate
        print(f"Using specified sample rate: {OUTPUT_SAMPLE_RATE} Hz")
    else:
        estimated_sr = estimate_sample_rate(timestamps_ms)
        OUTPUT_SAMPLE_RATE = int(round(estimated_sr))
        print(f"Estimated sample rate from timestamps: {estimated_sr:.2f} Hz -> using {OUTPUT_SAMPLE_RATE} Hz")
    
    # --- Select Channels ---
    if args.channels == "accel":
        channel_names = ["ax", "ay", "az"]
        channel_data = [ax_data, ay_data, az_data]
        num_channels = 3
    elif args.channels == "gyro":
        channel_names = ["gx", "gy", "gz"]
        channel_data = [gx_data, gy_data, gz_data]
        num_channels = 3
    else:  # "all"
        channel_names = ["ax", "ay", "az", "gx", "gy", "gz"]
        channel_data = [ax_data, ay_data, az_data, gx_data, gy_data, gz_data]
        num_channels = 6
    
    print(f"Processing {num_channels} channels: {', '.join(channel_names)}")
    
    # --- Preprocess Data ---
    print("Preprocessing by removing the mean (DC offset) for each channel...")
    processed_channels = []
    
    for ch_idx, ch_data in enumerate(channel_data):
        ch_array = np.array(ch_data, dtype=np.float64)
        # 移除均值（DC偏移）
        ch_processed = ch_array - np.mean(ch_array)
        
        # 归一化并缩放到 16-bit
        max_val = np.max(np.abs(ch_processed))
        if max_val > 0:
            normalized = ch_processed / max_val
        else:
            normalized = ch_processed
        scaled = (normalized * 32767).astype(np.int16)
        
        processed_channels.append(scaled)
    
    # --- Write to WAV File ---
    base_name = os.path.splitext(os.path.basename(data_file_path))[0]
    output_filename = f"{base_name}_{OUTPUT_SAMPLE_RATE}hz_{args.channels}.wav"
    output_wav_path = os.path.join(os.path.dirname(data_file_path), output_filename)
    
    print(f"Writing {OUTPUT_SAMPLE_RATE}Hz {num_channels}-channel WAV file to: {output_wav_path}")
    
    if num_channels == 1:
        write_wav_int16_mono(output_wav_path, OUTPUT_SAMPLE_RATE, processed_channels[0])
    else:
        write_wav_int16_multichannel(output_wav_path, OUTPUT_SAMPLE_RATE, processed_channels, num_channels)
    
    # --- Final Information ---
    num_samples = len(timestamps_ms)
    duration = num_samples / OUTPUT_SAMPLE_RATE
    print("\n--- Conversion Summary ---")
    print(f"Input file: {data_file_path}")
    print(f"Channels: {', '.join(channel_names)} ({num_channels} channels)")
    print(f"Sample rate: {OUTPUT_SAMPLE_RATE} Hz")
    print(f"Total samples: {num_samples}")
    print(f"Total duration: {duration:.2f} seconds")
    print(f"Output file: {output_wav_path}")
    print("\nConversion complete.")
    if OUTPUT_SAMPLE_RATE < 8000:
        print(f"Note: {OUTPUT_SAMPLE_RATE}Hz is a non-standard audio sample rate and may not be compatible with all software.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())