import os
import glob
import pandas as pd


# ─────────────────────────────────────────────
# Internal helper
# ─────────────────────────────────────────────

def _read_wristband_csv(csv_dir: str, filename: str) -> pd.DataFrame:
    """Read a BioVital S2 CSV file.

    These CSVs have a second row that contains units (e.g. "milliseconds,bpm").
    That row is dropped so the returned DataFrame contains only numeric data.
    """
    path = os.path.join(csv_dir, filename)
    df = pd.read_csv(path, header=0)
    df = df.iloc[1:].reset_index(drop=True)  # drop units row
    df['timestamp'] = df['timestamp'].astype(float)
    return df


# ─────────────────────────────────────────────
# Glasses (Neon Eye Tracker)
# export_dir: path to the `export/` sub-folder inside the session folder
# Timestamps are nanoseconds since Unix epoch.
# ─────────────────────────────────────────────

def read_glasses_gaze(export_dir: str) -> pd.DataFrame:
    """Read glasses gaze.csv.

    Columns: file, timestamp [ns], gaze x [px], gaze y [px], worn,
             fixation id, blink id, azimuth [deg], elevation [deg]
    """
    path = os.path.join(export_dir, 'gaze.csv')
    return pd.read_csv(path)


def read_glasses_imu(export_dir: str) -> pd.DataFrame:
    """Read glasses imu.csv.

    Columns: file, timestamp [ns], protots [ns],
             gyro x/y/z [deg/s], acceleration x/y/z [G],
             quaternion w/x/y/z, roll/pitch/yaw [deg]
    """
    path = os.path.join(export_dir, 'imu.csv')
    return pd.read_csv(path)


def read_glasses_events(export_dir: str) -> pd.DataFrame:
    """Read glasses events.csv.

    Columns: timestamp [ns], name, type
    """
    path = os.path.join(export_dir, 'events.csv')
    return pd.read_csv(path)


def read_glasses_world(export_dir: str) -> pd.DataFrame:
    """Read glasses world.csv.

    Maps scene-camera frames to absolute timestamps.
    Columns: file, timestamp [ns], recording offset [secs], video offset [secs]
    """
    path = os.path.join(export_dir, 'world.csv')
    return pd.read_csv(path)


# ─────────────────────────────────────────────
# Health Watch (BioVital S2)
# csv_dir: path to `csv/biovital_s2_{device_id}/` inside the wristband folder
# Timestamps are milliseconds since Unix epoch.
# ─────────────────────────────────────────────

def read_wristband_imu(csv_dir: str) -> pd.DataFrame:
    """Read wristband imu.csv.

    Columns: timestamp (ms), ax (m/s²), ay, az, gx (deg/s), gy, gz
    """
    return _read_wristband_csv(csv_dir, 'imu.csv')


def read_wristband_ppg_green(csv_dir: str) -> pd.DataFrame:
    """Read wristband ppg_green.csv.

    Columns: timestamp (ms), ppg_green_0, ppg_green_1, ppg_green_2, ppg_green_3 (uV)
    """
    return _read_wristband_csv(csv_dir, 'ppg_green.csv')


def read_wristband_ppg_red_ir(csv_dir: str) -> pd.DataFrame:
    """Read wristband ppg_red_ir.csv.

    Columns: timestamp (ms), ppg_red (uV), ppg_ir (uV)
    """
    return _read_wristband_csv(csv_dir, 'ppg_red_ir.csv')


def read_wristband_hr(csv_dir: str) -> pd.DataFrame:
    """Read wristband hr.csv.

    Columns: timestamp (ms), hr (bpm)
    """
    return _read_wristband_csv(csv_dir, 'hr.csv')


def read_wristband_rr(csv_dir: str) -> pd.DataFrame:
    """Read wristband rr.csv.

    Columns: timestamp (ms), rr (ms) — respiratory rate cycle duration
    """
    return _read_wristband_csv(csv_dir, 'rr.csv')


def read_wristband_eda(csv_dir: str) -> pd.DataFrame:
    """Read wristband eda.csv.

    Columns: timestamp (ms), eda (uS) — electrodermal activity
    """
    return _read_wristband_csv(csv_dir, 'eda.csv')


def read_wristband_spo2(csv_dir: str) -> pd.DataFrame:
    """Read wristband spO2.csv.

    Columns: timestamp (ms), spO2 (%) — blood oxygen saturation
    """
    return _read_wristband_csv(csv_dir, 'spO2.csv')


def read_wristband_skin_temp(csv_dir: str) -> pd.DataFrame:
    """Read wristband skin_temp.csv.

    Columns: timestamp (ms), skin_temp (°C)
    """
    return _read_wristband_csv(csv_dir, 'skin_temp.csv')


def read_wristband_device_temp(csv_dir: str) -> pd.DataFrame:
    """Read wristband device_temp.csv.

    Columns: timestamp (ms), device_temp (°C)
    """
    return _read_wristband_csv(csv_dir, 'device_temp.csv')


def read_wristband_eht(csv_dir: str) -> pd.DataFrame:
    """Read wristband eht.csv.

    Columns: timestamp (ms), et (°C) — environmental temperature, humidity (%)
    """
    return _read_wristband_csv(csv_dir, 'eht.csv')


def read_wristband_epa(csv_dir: str) -> pd.DataFrame:
    """Read wristband epa.csv.

    Columns: timestamp (ms), epa (kPa) — environmental atmospheric pressure
    """
    return _read_wristband_csv(csv_dir, 'epa.csv')


def read_wristband_magn(csv_dir: str) -> pd.DataFrame:
    """Read wristband magn.csv.

    Columns: timestamp (ms), mx (mGs), my, mz — 3-axis magnetometer
    """
    return _read_wristband_csv(csv_dir, 'magn.csv')


# ─────────────────────────────────────────────
# Apple Watch (Pebbl)
# pebbl_dir: path to the `Pebbl_Recordings_{date}_{time}/` folder
# Timestamps are ISO 8601 UTC strings (e.g. "2026-02-03T02:58:58.905Z").
# ─────────────────────────────────────────────

def read_apple_watch_high(pebbl_dir: str) -> pd.DataFrame:
    """Read Apple Watch high-frequency motion CSV (~30 Hz).

    File pattern: high_*.csv
    Columns (28): timestamp, accelerometerTimestamp_sinceReboot,
                  accelerometerAccelerationX/Y/Z,
                  motionTimestamp_sinceReboot, motionYaw/Roll/Pitch,
                  motionRotationRateX/Y/Z, motionUserAccelerationX/Y/Z,
                  motionAttitudeReferenceFrame, motionQuaternionX/Y/Z/W,
                  motionGravityX/Y/Z, motionMagneticFieldX/Y/Z,
                  motionHeading, motionMagneticFieldCalibrationAccuracy
    """
    files = glob.glob(os.path.join(pebbl_dir, 'high_*.csv'))
    if not files:
        raise FileNotFoundError(f'No high_*.csv found in {pebbl_dir}')
    return pd.read_csv(files[0])


def read_apple_watch_moderate(pebbl_dir: str) -> pd.DataFrame:
    """Read Apple Watch moderate-frequency health CSV (~1 Hz).

    File pattern: moderate_*.csv
    Columns (31): timestamp, heartRate, pedometer metrics,
                  altimeter, activity, location, audio exposure
    """
    files = glob.glob(os.path.join(pebbl_dir, 'moderate_*.csv'))
    if not files:
        raise FileNotFoundError(f'No moderate_*.csv found in {pebbl_dir}')
    return pd.read_csv(files[0])


def read_apple_watch_low(pebbl_dir: str) -> pd.DataFrame:
    """Read Apple Watch low-frequency health CSV (~1/60 Hz, sparse).

    File pattern: low_*.csv
    Columns (9): timestamp, oxygenSaturation, oxygenSaturationUpdatedAt,
                 respiratoryRate, respiratoryRateUpdatedAt,
                 bodyTemperature, bodyTemperatureUpdatedAt,
                 hrvSDNN, hrvSDNNUpdatedAt
    """
    files = glob.glob(os.path.join(pebbl_dir, 'low_*.csv'))
    if not files:
        raise FileNotFoundError(f'No low_*.csv found in {pebbl_dir}')
    return pd.read_csv(files[0])


# ─────────────────────────────────────────────
# Ring
# output_dir: path to the `output/` folder inside raw_data
# Timestamps are milliseconds since Unix epoch.
# ─────────────────────────────────────────────

def read_ring(output_dir: str) -> pd.DataFrame:
    """Read ring parsed CSV.

    File pattern: *_parsed.csv
    Columns (16): timestamp (ms), formatted_time,
                  container_index, point_index,
                  green, red, ir (PPG channels),
                  acc_x, acc_y, acc_z,
                  gyro_x, gyro_y, gyro_z,
                  temp0, temp1, temp2
    """
    files = glob.glob(os.path.join(output_dir, '*_parsed.csv'))
    if not files:
        raise FileNotFoundError(f'No *_parsed.csv found in {output_dir}')
    return pd.read_csv(files[0])