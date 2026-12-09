import os
import argparse
import wave

def parse_args():
    parser = argparse.ArgumentParser(description="Convert PPG CSV to WAV for annotation/alignment.")
    parser.add_argument(
        "--input",
        "-i",
        dest="data_file_path",
        required=True,
        help="Path to ppg.csv (must contain a 'ppg' column).",
    )
    parser.add_argument(
        "--sample-rate",
        "-r",
        dest="output_sample_rate",
        type=int,
        default=100,
        help="Output WAV sample rate (Hz). Default: 100",
    )
    return parser.parse_args()

def write_wav_int16_mono(output_wav_path: str, sample_rate_hz: int, pcm_int16):
    """
    写 16-bit PCM 单声道 WAV（避免依赖 scipy，且 --help 不会触发重依赖导入）。
    pcm_int16: numpy int16 array 或任何支持 .tobytes() 的对象
    """
    os.makedirs(os.path.dirname(output_wav_path), exist_ok=True)
    with wave.open(output_wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # int16
        wf.setframerate(int(sample_rate_hz))
        wf.writeframes(pcm_int16.tobytes(order="C") if hasattr(pcm_int16, "tobytes") else bytes(pcm_int16))

def main():
    args = parse_args()
    data_file_path = args.data_file_path
    OUTPUT_SAMPLE_RATE = args.output_sample_rate  # Hz

    # 重依赖延迟导入：避免某些环境下 import 阶段崩溃，并让 --help 可用
    import pandas as pd
    import numpy as np

    # --- Read Data ---
    print(f"Reading PPG data from: {data_file_path}")
    try:
        df = pd.read_csv(data_file_path)
        ppg_data = df["ppg"].values
    except FileNotFoundError:
        print(f"Error: File not found at {data_file_path}")
        return 1
    except KeyError:
        print("Error: 'ppg' column not found in the CSV file.")
        return 1

    # --- Preprocess Data ---
    # Raw PPG data often has a large DC offset. To make the pulsations (AC component)
    # visible, we remove the mean of the signal. This centers it around zero.
    print("Preprocessing by removing the mean (DC offset)...")
    processed_data = ppg_data.astype(np.float64) - np.mean(ppg_data)

    # --- Normalize and Scale to 16-bit ---
    max_val = np.max(np.abs(processed_data))
    if max_val > 0:
        normalized_data = processed_data / max_val
    else:
        normalized_data = processed_data
    scaled_data = (normalized_data * 32767).astype(np.int16)

    # --- Write to WAV File ---
    output_filename = os.path.splitext(os.path.basename(data_file_path))[0] + f"_{OUTPUT_SAMPLE_RATE}hz_processed.wav"
    output_wav_path = os.path.join(os.path.dirname(data_file_path), output_filename)

    print(f"Writing {OUTPUT_SAMPLE_RATE}Hz preprocessed WAV file to: {output_wav_path}")
    write_wav_int16_mono(output_wav_path, OUTPUT_SAMPLE_RATE, scaled_data)

    # --- Final Information ---
    num_samples = len(ppg_data)
    duration = num_samples / OUTPUT_SAMPLE_RATE
    print("\n--- Conversion Summary ---")
    print(f"Data converted directly to WAV at {OUTPUT_SAMPLE_RATE} Hz.")
    print(f"Total samples: {num_samples}.")
    print(f"Total duration: {duration:.2f} seconds.")
    print("\nConversion complete.")
    print("Note: 100Hz is a non-standard audio sample rate and may not be compatible with all software.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())