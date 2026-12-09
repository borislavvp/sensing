# Alignment Workflow Documentation

## Complete Alignment Pipeline

The alignment process has **two stages**:

### Stage 1: Manual Alignment (Already Done) → Creates Metadata

**Tools used:** `dataset/alignment/*.py`

1. **Convert sensor data to audio** (for Audacity annotation):
   ```bash
   # Wristband IMU → WAV
   python dataset/alignment/imu2wav_new_wristband.py \
       --input dataset/p1/watch/csv/biovital_s2_10/imu.csv

   # Apple Watch IMU → WAV
   python dataset/alignment/applewatch_imu2wav.py \
       --input_file dataset/p1/watch/Pebbl_*/high_*.csv

   # PPG → WAV (for wristband without good IMU)
   python dataset/alignment/ppg2wav_old_wristband.py \
       --input dataset/p1/watch/csv/biovital_s2_10/ppg_green.csv
   ```

2. **Mark alignment points in Audacity**:
   - Load WAV file + video side-by-side
   - Mark sync events (claps, light flashes, start signal)
   - Export labels as Audacity .txt files

3. **Compute offsets** using `align_data.py`:
   ```bash
   python dataset/alignment/align_data.py \
       --ring_folder dataset/p1/ring \
       --glasses_folder dataset/p1/export \
       --watch_folder dataset/p1/watch \
       --ring_marker_path markers/ring_markers.txt \
       --glasses_marker_path markers/glasses_markers.json \
       --watch_marker_path markers/watch_markers.txt
   ```

4. **Store results** in `alignment_metadata.json`:
   ```json
   {
     "C001_P001": {
       "2025-12-21-10-32-55": {
         "start_alignment": {
           "wristband": {
             "signal_anchors": [169.16, 171.82, 172.74],
             "visual_anchors": [85.83, 88.53, 89.33]
           }
         }
       }
     }
   }
   ```

**Output:** `dataset/alignment/alignment_metadata.json` with offsets for all devices

---

### Stage 2: Apply Alignment (Experiment 0) → Creates Aligned Data

**Tool used:** `src/active_sensing/old/experiments/exp00_alignment.py`

This experiment **uses** the functions from `dataset/alignment/align_data.py`:
- Imports: `jianying_time_parser`, `audacity_label_parser`, `parse_glasses_marker`
- Uses the same offset calculation logic
- But applies it to **actual sensor data** instead of just computing offsets

**What exp00 does:**

1. **Load metadata** (created in Stage 1):
   ```python
   from align_data import compute_device_offset_from_metadata
   offset_s = mean(visual_anchors - signal_anchors)  # Same as align_data.py
   ```

2. **Load raw sensor data**:
   ```python
   from utils import read_data
   df = read_data.read_wristband_imu("dataset/p1/watch/csv/...")
   ```

3. **Apply offset** to align timestamps:
   ```python
   t_device = (df['timestamp'] - df['timestamp'].min()) / 1000.0  # Device timeline
   t_rel = t_device + offset_s  # Video timeline
   ```

4. **Filter to video window**:
   ```python
   mask = (t_rel >= video_start) & (t_rel <= video_end)
   df_aligned = df[mask]
   ```

5. **Save aligned data**:
   ```
   data_aligned/C001_P001/2025-12-21-10-32-55/
   ├── glasses_imu_aligned.csv       # t_rel in video timeline
   ├── wristband_imu_aligned.csv     # t_rel in video timeline
   └── ring_aligned.csv              # t_rel in video timeline
   ```

---

## Key Point

**`dataset/alignment/` utilities:**
- Manual alignment workflow tools
- Create the metadata
- **Already executed** to produce `alignment_metadata.json`

**`src/active_sensing/old/experiments/exp00_alignment.py`:**
- Automated alignment pipeline
- **Uses** the metadata from Stage 1
- **Imports functions** from `align_data.py` for consistency
- Applies offsets to actual data
- Creates aligned CSV files for downstream experiments

---

## What Gets Reused from align_data.py

```python
# In src/active_sensing/old/experiments/exp00_alignment.py
from align_data import jianying_time_parser, audacity_label_parser, parse_glasses_marker

def compute_device_offset_from_metadata(signal_anchors, visual_anchors):
    """Same logic as align_data.py but works with stored metadata."""
    signal_arr = np.array(signal_anchors)
    visual_arr = np.array(visual_anchors)
    offsets = visual_arr - signal_arr  # Same calculation as align_data.py
    return float(np.mean(offsets)), float(np.std(offsets))
```

The offset calculation **matches** `align_data.py:align_devices2glasses()`:
```python
# align_data.py line 107
start_time_diff = np.mean(np.array(markers[...]) - np.array(glasses_marker['start']))
```

---

## Why Not Use align_data.py Directly?

`align_data.py` is a **command-line tool** for manual workflow:
- Takes Audacity label files as input
- Computes offsets
- Prints results to console

`exp00_alignment.py` is an **automated pipeline**:
- Takes `alignment_metadata.json` as input
- Loads actual sensor data
- Applies offsets
- Saves aligned CSV files

They serve **different stages** of the workflow:
- Stage 1 (manual): `align_data.py` → create metadata
- Stage 2 (automated): `exp00_alignment.py` → create aligned data

But `exp00` **imports** the utility functions from `align_data.py` to ensure consistency!
