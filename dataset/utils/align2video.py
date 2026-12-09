import os
import glob
import sys
import numpy as np
import pandas as pd

# 默认运行目录为 ./benchmark_datapreprocessing
# read_data.py 位于同级的 physiological_data_utils/ 下
sys.path.append(os.path.dirname(__file__))
from read_data import (
    read_glasses_gaze, read_glasses_imu, read_glasses_events, read_glasses_world,
    read_wristband_imu, read_wristband_ppg_green, read_wristband_ppg_red_ir,
    read_wristband_hr, read_wristband_rr, read_wristband_eda, read_wristband_spo2,
    read_wristband_skin_temp, read_wristband_device_temp,
    read_wristband_eht, read_wristband_epa, read_wristband_magn,
    read_apple_watch_high, read_apple_watch_moderate, read_apple_watch_low,
    read_ring,
)

# =============================================================================
# 设备 & 信号 → 文件对照表
# =============================================================================
#
# 以下路径均相对于某个参与者的 raw_data 目录，例如：
#   .../P33_MohanSong/raw_data/
#
# ─────────────────────────────────────────────────────────────────────────────
# 眼镜（Neon Eye Tracker）
# 文件夹：{session_id}/export/
#         session_id 为纯日期格式，如 2026-02-03-10-53-17
#
#   信号                         文件                  读取函数
#   ─────────────────────────    ──────────────────    ────────────────────────
#   注视点 (gaze x/y, 方位角)    export/gaze.csv       read_glasses_gaze()
#   IMU (陀螺仪/加速度/四元数)   export/imu.csv        read_glasses_imu()
#   录制事件 (begin/end)         export/events.csv     read_glasses_events()
#   场景相机帧时间戳              export/world.csv      read_glasses_world()
#
#   时间戳格式：纳秒 epoch (int64)
#
# ─────────────────────────────────────────────────────────────────────────────
# 生理健康手表（BioVital S2）
# 文件夹：{wristband_folder}/csv/biovital_s2_{device_id}/
#         wristband_folder 形如 P33_MohanSong_P33_MohanSong_20260203105740
#
#   信号                         文件                  读取函数
#   ─────────────────────────    ──────────────────    ────────────────────────
#   IMU (加速度/陀螺仪)          imu.csv               read_wristband_imu()
#   PPG 绿光 (4通道)             ppg_green.csv         read_wristband_ppg_green()
#   PPG 红光 + 红外              ppg_red_ir.csv        read_wristband_ppg_red_ir()
#   心率                         hr.csv                read_wristband_hr()
#   呼吸率 (周期时长)            rr.csv                read_wristband_rr()
#   皮肤电 (EDA/GSR)             eda.csv               read_wristband_eda()
#   血氧饱和度 (SpO2)            spO2.csv              read_wristband_spo2()
#   皮肤温度                     skin_temp.csv         read_wristband_skin_temp()
#   设备温度                     device_temp.csv       read_wristband_device_temp()
#   环境温度 + 湿度              eht.csv               read_wristband_eht()
#   大气压                       epa.csv               read_wristband_epa()
#   磁力计 (3轴)                 magn.csv              read_wristband_magn()
#
#   时间戳格式：毫秒 epoch (float)；注意第2行为单位行，读取时已自动跳过
#
# ─────────────────────────────────────────────────────────────────────────────
# 苹果手表（Apple Watch，Pebbl App）
# 文件夹：Pebbl_Recordings_{date}_{time}/
#         如 Pebbl_Recordings_2026-02-03_17-06
#
#   信号                                      文件              读取函数
#   ──────────────────────────────────────    ──────────────    ──────────────────────────
#   加速度/陀螺仪/四元数/重力/磁场 (~30Hz)    high_*.csv        read_apple_watch_high()
#   心率/步数/海拔/活动/GPS/音量 (~1Hz)       moderate_*.csv    read_apple_watch_moderate()
#   血氧/呼吸率/体温/HRV (~1/60Hz，稀疏)     low_*.csv         read_apple_watch_low()
#
#   时间戳格式：ISO 8601 UTC 字符串，如 "2026-02-03T02:58:58.905Z"
#
# ─────────────────────────────────────────────────────────────────────────────
# 指环（Ring）
# 文件夹：output/
#
#   信号                                      文件                读取函数
#   ──────────────────────────────────────    ────────────────    ──────────────
#   PPG (绿/红/红外) + IMU (加速度/陀螺仪)   *_parsed.csv        read_ring()
#   + 温度 (3通道)
#
#   时间戳格式：毫秒 epoch (int64)
#
# =============================================================================


# =============================================================================
# SIGNAL_READER_MAP
# 用法：fn = SIGNAL_READER_MAP[device][signal]
#       df = fn(dir_path)
# =============================================================================

SIGNAL_READER_MAP = {
    "glasses": {
        "gaze":    read_glasses_gaze,
        "imu":     read_glasses_imu,
        "events":  read_glasses_events,
        "world":   read_glasses_world,
    },
    "wristband": {
        "imu":         read_wristband_imu,
        "ppg_green":   read_wristband_ppg_green,
        "ppg_red_ir":  read_wristband_ppg_red_ir,
        "hr":          read_wristband_hr,
        "rr":          read_wristband_rr,
        "eda":         read_wristband_eda,
        "spo2":        read_wristband_spo2,
        "skin_temp":   read_wristband_skin_temp,
        "device_temp": read_wristband_device_temp,
        "eht":         read_wristband_eht,
        "epa":         read_wristband_epa,
        "magn":        read_wristband_magn,
    },
    "apple_watch": {
        "high":     read_apple_watch_high,
        "moderate": read_apple_watch_moderate,
        "low":      read_apple_watch_low,
    },
    "ring": {
        "all": read_ring,
    },
}


# =============================================================================
# PATH_RESOLVER_MAP
# 根据设备类型，从 raw_data_dir（参与者的 raw_data/ 目录）和
# alignment_metadata 里的 file_info / session_id 解析出读取函数所需的目录。
#
# 统一签名：resolver(raw_data_dir, file_info, session_id) -> str
#   raw_data_dir : 参与者的 raw_data/ 绝对路径
#                  相对于运行目录(./benchmark_datapreprocessing) 为
#                  ../../data/raw_data/{participant}/raw_data
#   file_info    : alignment_metadata[participant][session]["file_info"]
#   session_id   : 眼镜文件夹名称，如 "2026-02-03-10-53-17"
# =============================================================================

def _resolve_glasses_dir(raw_data_dir: str, file_info: dict, session_id: str) -> str:
    """返回眼镜 export/ 目录路径。"""
    return os.path.join(raw_data_dir, session_id, 'export')


def _resolve_wristband_dir(raw_data_dir: str, file_info: dict, session_id: str) -> str:
    """返回手表 csv/biovital_s2_*/ 目录路径（用 glob 定位设备 ID 子文件夹）。"""
    pattern = os.path.join(raw_data_dir, file_info['wristband'], 'csv', 'biovital_s2_*')
    dirs = glob.glob(pattern)
    if not dirs:
        raise FileNotFoundError(f'找不到手表 CSV 目录：{pattern}')
    return dirs[0]


def _resolve_apple_watch_dir(raw_data_dir: str, file_info: dict, session_id: str) -> str:
    """返回苹果手表 Pebbl_Recordings_*/ 目录路径。"""
    return os.path.join(raw_data_dir, file_info['apple_watch'])


def _resolve_ring_dir(raw_data_dir: str, file_info: dict, session_id: str) -> str:
    """返回指环 output/ 目录路径。"""
    return os.path.join(raw_data_dir, 'output')


PATH_RESOLVER_MAP = {
    "glasses":     _resolve_glasses_dir,
    "wristband":   _resolve_wristband_dir,
    "apple_watch": _resolve_apple_watch_dir,
    "ring":        _resolve_ring_dir,
}


# =============================================================================
# 视频时间轴工具：处理眼镜多段视频拼接问题
# =============================================================================

def _build_concat_time(world_df) -> np.ndarray:
    """根据 world.csv 构建每帧在拼接视频中的时间（秒）。

    world.csv 的 'video offset [secs]' 是帧相对于当前子文件的时间，
    每切换到新子文件就重置为 0。本函数将各子文件的时长累加，
    得到帧在拼接视频中的绝对位置。
    """
    video_offsets = world_df['video offset [secs]'].to_numpy(dtype=float)
    concat_times  = np.empty(len(video_offsets))
    accumulated   = 0.0
    for i, vo in enumerate(video_offsets):
        if i > 0 and vo < video_offsets[i - 1]:
            # 新子文件开始：将上一子文件末尾的 video offset 作为该段时长
            accumulated += video_offsets[i - 1]
        concat_times[i] = accumulated + vo
    return concat_times


def _video_time_to_recording_offset(video_time_s: float, world_df, events_df) -> float:
    """将拼接视频时间（秒）转换为眼镜录制偏移（秒）。

    录制偏移 = (帧时间戳 - recording.begin 时间戳) / 1e9
    即该帧在整段录制中的真实时间位置，包含各子视频之间的间隔。

    Parameters
    ----------
    video_time_s : float
        用户标注时使用的拼接视频时间（秒）。
    world_df : pd.DataFrame
        read_glasses_world() 的返回值。
    events_df : pd.DataFrame
        read_glasses_events() 的返回值。

    Returns
    -------
    float
        对应帧距录制起点的真实时间（秒）。
    """
    concat_times = _build_concat_time(world_df)
    idx = int(np.argmin(np.abs(concat_times - video_time_s)))

    frame_ts_ns       = int(world_df['timestamp [ns]'].iloc[idx])
    recording_begin_ns = int(
        events_df.loc[events_df['name'] == 'recording.begin', 'timestamp [ns]'].iloc[0]
    )
    return (frame_ts_ns - recording_begin_ns) / 1e9


# =============================================================================
# 对齐工具函数
# =============================================================================

def _visual_anchor_to_rec_offset(
    visual_time: float,
    world_df: pd.DataFrame,
    events_df: pd.DataFrame,
    alignment_comment: str = None,
) -> float:
    """将一个 visual anchor 转换为眼镜录制偏移（秒）。

    通常 visual anchor 是拼接视频时间，直接调用 _video_time_to_recording_offset。
    若 alignment_comment 中注明了具体片段（如 "ps4.mp4"），
    则 visual_time 是该片段内的 video offset，需单独处理。
    """
    if alignment_comment:
        import re
        match = re.search(r'(ps\d+)\.mp4', alignment_comment)
        if match:
            ps_tag = match.group(1)  # e.g. "ps4"
            seg_df = world_df[world_df['file'].str.contains(ps_tag, regex=False)]
            if len(seg_df) > 0:
                vo  = seg_df['video offset [secs]'].to_numpy(dtype=float)
                idx = int(np.argmin(np.abs(vo - visual_time)))
                frame_ts_ns = int(seg_df['timestamp [ns]'].iloc[idx])
                begin_ns    = int(
                    events_df.loc[events_df['name'] == 'recording.begin',
                                  'timestamp [ns]'].iloc[0]
                )
                return (frame_ts_ns - begin_ns) / 1e9
    return _video_time_to_recording_offset(visual_time, world_df, events_df)


def _compute_alignment_offset(
    real_time: float,
    device: str,
    metadata: dict,
    world_df: pd.DataFrame,
    events_df: pd.DataFrame,
) -> float:
    """计算给定 real_time（眼镜录制偏移）对应的设备时间偏移量。

    offset 的含义：device_time = real_time + offset
    其中 device_time 是设备数据中距第一条记录的秒数。

    若 start 和 end 对齐均可用，则对偏移量做线性插值（处理时钟漂移）；
    若仅 start 可用，则使用常数偏移。
    """
    start_aln = metadata['start_alignment'][device]
    end_aln   = metadata['end_alignment'][device]

    # ── start offset ──────────────────────────────────────────────────────
    start_comment = start_aln.get('alignment_comment')
    start_visual_rec = np.array([
        _visual_anchor_to_rec_offset(v, world_df, events_df, start_comment)
        for v in start_aln['visual_anchors']
    ])
    start_offset    = float(np.mean(np.array(start_aln['signal_anchors']) - start_visual_rec))
    start_offset_confidence = float(np.std(np.array(start_aln['signal_anchors']) - start_visual_rec))
    if start_offset_confidence > 0.1:
        raise ValueError(f'start_offset_confidence is too large: {start_offset_confidence}, please check the alignment anchors')
    start_visual_ref = float(np.mean(start_visual_rec))

    # ── end offset（若可用）────────────────────────────────────────────────
    if end_aln.get('available', False):
        end_comment = end_aln.get('alignment_comment')
        end_visual_rec = np.array([
            _visual_anchor_to_rec_offset(v, world_df, events_df, end_comment)
            for v in end_aln['visual_anchors']
        ])
        end_offset    = float(np.mean(np.array(end_aln['signal_anchors']) - end_visual_rec))
        end_visual_ref = float(np.mean(end_visual_rec))

        # 线性插值
        t_ratio = (real_time - start_visual_ref) / (end_visual_ref - start_visual_ref)
        return start_offset + (end_offset - start_offset) * t_ratio

    return start_offset


def _add_rel_time(df: pd.DataFrame, device: str) -> pd.DataFrame:
    """为 DataFrame 添加 rel_time_s 列（距第一条记录的秒数）。

    各设备时间戳格式：
      glasses   : 'timestamp [ns]'  纳秒 epoch
      wristband : 'timestamp'       毫秒 epoch
      apple_watch: 'timestamp'      ISO 8601 UTC 字符串
      ring      : 'timestamp'       毫秒 epoch
    """
    df = df.copy()
    if device == 'glasses':
        ts = df['timestamp [ns]'].astype(float)
        df['rel_time_s'] = (ts - ts.iloc[0]) / 1e9
    elif device in ('wristband', 'ring'):
        ts = df['timestamp'].astype(float)
        df['rel_time_s'] = (ts - ts.iloc[0]) / 1000.0
    elif device == 'apple_watch':
        ts = pd.to_datetime(df['timestamp'], utc=True).astype('int64') / 1e9
        df['rel_time_s'] = ts - ts.iloc[0]
    else:
        raise ValueError(f'未知设备：{device}')
    return df


# =============================================================================
# 主函数：给定视频片段时间范围，返回各设备对齐后的传感器数据
# =============================================================================

def get_aligned_sensor_data(
    video_start: float,
    video_end: float,
    signals: list[tuple[str, str]],
    metadata: dict,
    raw_data_dir: str,
    session_id: str,
) -> dict[tuple[str, str], pd.DataFrame]:
    """给定视频片段的起止时间，返回时间对齐后的各设备传感器数据。

    Parameters
    ----------
    video_start : float
        视频片段开始时间（秒），相对于拼接视频起点。
    video_end : float
        视频片段结束时间（秒），同上。
    signals : list of (device, signal)
        需要提取的信号列表，每个元素为 (device, signal) 二元组，
        必须是 SIGNAL_READER_MAP 中存在的键，例如：
            [("wristband", "hr"), ("ring", "all"), ("apple_watch", "moderate")]
    metadata : dict
        alignment_metadata.json 中某一 session 的条目，形如：
            {
                "file_info": {"ring": "...", "wristband": "...", "apple_watch": "..."},
                "start_alignment": {...},
                "end_alignment": {...},
            }
    raw_data_dir : str
        参与者的 raw_data/ 目录绝对路径。
    session_id : str
        眼镜录制文件夹名，如 "2026-02-03-10-53-17"。

    Returns
    -------
    dict mapping (device, signal) -> pd.DataFrame
        每个 DataFrame 包含该信号在 [video_start, video_end] 时间窗口内的数据，
        附带 rel_time_s 列（距设备第一条记录的秒数）。
    """
    file_info = metadata['file_info']

    # ── 0. 拼接视频时间 → 眼镜录制偏移 ──────────────────────────────────────
    glasses_export_dir = _resolve_glasses_dir(raw_data_dir, file_info, session_id)
    world_df  = read_glasses_world(glasses_export_dir)
    events_df = read_glasses_events(glasses_export_dir)

    real_start = _video_time_to_recording_offset(video_start, world_df, events_df)
    real_end   = _video_time_to_recording_offset(video_end,   world_df, events_df)

    results = {}

    for device, signal in signals:
        # ── 1. 校验 device / signal ───────────────────────────────────────
        if device not in SIGNAL_READER_MAP:
            raise ValueError(f'未知设备：{device}，可选：{list(SIGNAL_READER_MAP)}')
        if signal not in SIGNAL_READER_MAP[device]:
            raise ValueError(
                f'设备 "{device}" 没有信号 "{signal}"，'
                f'可选：{list(SIGNAL_READER_MAP[device])}'
            )

        # ── 2. 解析数据目录并读取完整数据 ────────────────────────────────
        data_dir = PATH_RESOLVER_MAP[device](raw_data_dir, file_info, session_id)
        df = SIGNAL_READER_MAP[device][signal](data_dir)
        df = _add_rel_time(df, device)

        # ── 3. 计算设备时间窗口 ───────────────────────────────────────────
        device_aln = metadata['start_alignment'].get(device, {})
        if not device_aln.get('available', False):
            raise ValueError(f'设备 "{device}" 没有可用的对齐数据')

        offset_start = _compute_alignment_offset(real_start, device, metadata, world_df, events_df)
        offset_end   = _compute_alignment_offset(real_end,   device, metadata, world_df, events_df)

        device_start = real_start + offset_start
        device_end   = real_end   + offset_end

        # ── 4. 按设备相对时间截取，并添加 video_time_s 列 ────────────────
        mask = (df['rel_time_s'] >= device_start) & (df['rel_time_s'] <= device_end)
        df_seg = df[mask].reset_index(drop=True)

        # 线性插值：(device_start, video_start) → (device_end, video_end)
        # 窗口内时钟漂移极小，线性近似已足够
        span = device_end - device_start
        df_seg['video_time_s'] = (
            video_start
            + (df_seg['rel_time_s'] - device_start) / span * (video_end - video_start)
        )

        results[(device, signal)] = df_seg

    return results


# =============================================================================
# 测试入口
# =============================================================================

if __name__ == '__main__':
    import argparse
    _parser = argparse.ArgumentParser(description='Physiological signal alignment & visualisation')
    _parser.add_argument(
        '--mode', choices=['debug', 'viz'], default='debug',
        help='debug: show all computed HR curves + full EDA decomposition; '
             'viz: ground-truth HR only + EDA tonic only',
    )
    _args = _parser.parse_args()
    DEBUG_MODE = (_args.mode == 'debug')

    PARTICIPANT_DIR = '/Users/wangzeyu/Desktop/work/HCI_LAB/2_gaze dataset/data/raw_data/P33_MohanSong'
    RAW_DATA_DIR    = os.path.join(PARTICIPANT_DIR, 'raw_data')
    SESSION_ID      = '2026-02-03-10-53-17'

    SESSION_METADATA = {
        'file_info': {
            'ring':        '010203040506_2026_02_03_10_54_13_7',
            'wristband':   'P33_MohanSong_P33_MohanSong_20260203105740',
            'apple_watch': 'Pebbl_Recordings_2026-02-03_17-06',
        },
        'start_alignment': {
            'ring': {
                'available': True, 'alignment_approach': 'imu clap',
                'signal_anchors': [313.834515, 314.603177, 315.390290, 321.505556, 322.413764, 323.321971],
                'visual_anchors': [370.3, 371.06666666666666, 371.8666666666667, 378.0, 378.8666666666667, 379.76666666666665],
            },
            'wristband': {
                'available': True, 'alignment_approach': 'imu clap',
                'signal_anchors': [105.913019, 106.669704, 107.475208, 113.601917, 114.480648, 115.383789],
                'visual_anchors': [370.3, 371.06666666666666, 371.8666666666667, 378.0, 378.8666666666667, 379.76666666666665],
            },
            'apple_watch': {
                'available': True, 'alignment_approach': 'imu clap',
                'signal_anchors': [29.689907, 30.451074, 31.254527, 37.343858, 38.195705, 39.100220],
                'visual_anchors': [370.3, 371.06666666666666, 371.8666666666667, 378.0, 378.8666666666667, 379.76666666666665],
            },
        },
        'end_alignment': {
            'ring': {
                'available': True, 'alignment_approach': 'imu clap',
                'signal_anchors': [13770.685849, 13771.343257, 13772.049854],
                'visual_anchors': [1726.2666666666667, 1726.9, 1727.5666666666666],
                'alignment_comment': 'the visual anchor is the frame second of the ps4.mp4, instead of the whole concatenated video.',
            },
            'wristband': {
                'available': True, 'alignment_approach': 'imu clap',
                'signal_anchors': [13529.585790, 13530.242810, 13530.912465],
                'visual_anchors': [1726.2666666666667, 1726.9, 1727.5666666666666],
                'alignment_comment': 'the visual anchor is the frame second of the ps4.mp4, instead of the whole concatenated video.',
            },
            'apple_watch': {
                'available': True, 'alignment_approach': 'imu clap',
                'signal_anchors': [13484.065749, 13484.736487, 13485.446681],
                'visual_anchors': [1726.2666666666667, 1726.9, 1727.5666666666666],
                'alignment_comment': 'the visual anchor is the frame second of the ps4.mp4, instead of the whole concatenated video.',
            },
        },
    }

    VIDEO_START = 10315
    VIDEO_END   = 11708

    results = get_aligned_sensor_data(
        video_start  = VIDEO_START,
        video_end    = VIDEO_END,
        signals      = [
            ('apple_watch', 'moderate'),
            ('wristband',   'hr'),
            ('wristband',   'ppg_green'),
            ('wristband',   'rr'),
            ('wristband',   'eda'),
            ('wristband',   'skin_temp'),
        ],
        metadata     = SESSION_METADATA,
        raw_data_dir = RAW_DATA_DIR,
        session_id   = SESSION_ID,
    )

    for key, df in results.items():
        print(f'{key}: {len(df)} rows, '
              f'video_time_s=[{df["video_time_s"].iloc[0]:.1f}, {df["video_time_s"].iloc[-1]:.1f}]')

    # =====================================================================
    # 对比测试：单通道 vs 4 通道融合 vs Ground Truth
    # =====================================================================

    import matplotlib.pyplot as plt
    from ppg import (
        estimate_sampling_rate, _preprocess, smooth_hr,
        ppg_compute_hr, ppg_compute_hrv_hrvas,
        ppg_compute_hr_4ch, ppg_compute_hr_4ch_hrvas, ppg_compute_hrv_4ch,
        _detect_peaks, _detect_peaks_multichannel,
    )

    results_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'results')
    os.makedirs(results_dir, exist_ok=True)

    df_green = results[('wristband', 'ppg_green')].copy()
    ppg_fs = estimate_sampling_rate(df_green['timestamp'].to_numpy())
    ppg_4ch = df_green[['ppg_green_0', 'ppg_green_1', 'ppg_green_2', 'ppg_green_3']].to_numpy(dtype=float)
    ppg_ch0 = ppg_4ch[:, 0]
    ppg_t0_video = float(df_green['video_time_s'].iloc[0])

    print(f'\nPPG 采样率: {ppg_fs:.1f} Hz  |  信号长度: {len(ppg_ch0)} samples '
          f'({len(ppg_ch0)/ppg_fs:.1f}s)')

    # ── Ground truth ─────────────────────────────────────────────────────
    df_aw = results[('apple_watch', 'moderate')]
    df_aw_hr = df_aw[df_aw['heartRate'].notna()].copy()
    df_aw_hr['heartRate'] = df_aw_hr['heartRate'].astype(float)
    aw_mean = float(df_aw_hr['heartRate'].mean()) if len(df_aw_hr) else float('nan')

    df_wb_hr = results[('wristband', 'hr')].copy()
    df_wb_hr['hr'] = df_wb_hr['hr'].astype(float)
    wb_mean = float(df_wb_hr['hr'].mean()) if len(df_wb_hr) else float('nan')

    if DEBUG_MODE:
        # ── Single-channel HR (ch0) ──────────────────────────────────────
        t_1ch, hr_1ch = ppg_compute_hr(ppg_ch0, ppg_fs)
        hr_1ch_s = smooth_hr(hr_1ch)
        valid_1ch = ~np.isnan(hr_1ch)
        mean_1ch = float(np.nanmean(hr_1ch)) if valid_1ch.any() else float('nan')

        # ── 4-channel fusion HR (nk2) ────────────────────────────────────
        t_4ch, hr_4ch = ppg_compute_hr_4ch(ppg_4ch, ppg_fs)
        hr_4ch_s = smooth_hr(hr_4ch)
        valid_4ch = ~np.isnan(hr_4ch)
        mean_4ch = float(np.nanmean(hr_4ch)) if valid_4ch.any() else float('nan')

        # ── 4-channel fusion HR (HRVAS) ──────────────────────────────────
        t_4ch_hv, hr_4ch_hv = ppg_compute_hr_4ch_hrvas(ppg_4ch, ppg_fs)
        hr_4ch_hv_s = smooth_hr(hr_4ch_hv)
        valid_4ch_hv = ~np.isnan(hr_4ch_hv)
        mean_4ch_hv = float(np.nanmean(hr_4ch_hv)) if valid_4ch_hv.any() else float('nan')

        # ── HRV (full segment) ───────────────────────────────────────────
        hrv_1ch = ppg_compute_hrv_hrvas(ppg_ch0, ppg_fs)
        hrv_4ch = ppg_compute_hrv_4ch(ppg_4ch, ppg_fs)

        # ── Peak statistics ──────────────────────────────────────────────
        peaks_1ch, qual_1ch = _detect_peaks(ppg_ch0, ppg_fs)
        peaks_4ch, qual_4ch = _detect_peaks_multichannel(ppg_4ch, ppg_fs)
        good_peaks_1ch = peaks_1ch[qual_1ch[peaks_1ch] >= 0.5]
        confident_4ch  = peaks_4ch[qual_4ch[peaks_4ch] >= 0.5]
        gapfill_4ch    = peaks_4ch[(qual_4ch[peaks_4ch] > 0) & (qual_4ch[peaks_4ch] < 0.5)]

    if DEBUG_MODE:
        print('\n' + '=' * 70)
        print('Heart Rate Comparison  (Mean HR, bpm)')
        print('=' * 70)
        print(f'  Apple Watch (ground truth):  {aw_mean:6.1f}  (n={len(df_aw_hr)})')
        print(f'  Wristband (ground truth):    {wb_mean:6.1f}  (n={len(df_wb_hr)})')
        print(f'  PPG single-ch (ch0, nk2):   {mean_1ch:6.1f}  '
              f'(valid {valid_1ch.sum()}/{len(hr_1ch)} = {100*valid_1ch.mean():.0f}%)  '
              f'Δ AW={mean_1ch - aw_mean:+.1f}  Δ WB={mean_1ch - wb_mean:+.1f}')
        print(f'  PPG 4ch fusion (nk2):        {mean_4ch:6.1f}  '
              f'(valid {valid_4ch.sum()}/{len(hr_4ch)} = {100*valid_4ch.mean():.0f}%)  '
              f'Δ AW={mean_4ch - aw_mean:+.1f}  Δ WB={mean_4ch - wb_mean:+.1f}')
        print(f'  PPG 4ch fusion (hrvas):      {mean_4ch_hv:6.1f}  '
              f'(valid {valid_4ch_hv.sum()}/{len(hr_4ch_hv)} = {100*valid_4ch_hv.mean():.0f}%)  '
              f'Δ AW={mean_4ch_hv - aw_mean:+.1f}  Δ WB={mean_4ch_hv - wb_mean:+.1f}')

        print(f'\n  Peaks: single-ch={len(peaks_1ch)} (good={len(good_peaks_1ch)})')
        print(f'  4ch fusion={len(peaks_4ch)} '
              f'(confident={len(confident_4ch)}, gap-fill={len(gapfill_4ch)})')

        print('\n' + '=' * 70)
        print('HRV Comparison  (HRVAS pipeline, full segment)')
        print('=' * 70)
        hrv_keys = [
            ('mean_hr',  'Mean HR (bpm)'),
            ('mean_nni', 'Mean NN (ms)'),
            ('sdnn',     'SDNN (ms)'),
            ('rmssd',    'RMSSD (ms)'),
            ('pnn50',    'pNN50 (%)'),
            ('n_ibi',    'N IBIs'),
        ]
        print(f'  {"Metric":<18} {"Single-ch":>12} {"4ch fusion":>12}')
        print(f'  {"-"*18} {"-"*12} {"-"*12}')
        for key, label in hrv_keys:
            v1 = hrv_1ch.get(key)
            v4 = hrv_4ch.get(key)
            s1 = f'{v1:.2f}' if v1 is not None else 'N/A'
            s4 = f'{v4:.2f}' if v4 is not None else 'N/A'
            print(f'  {label:<18} {s1:>12} {s4:>12}')

    # =====================================================================
    # Debug figure: HR comparison + per-channel peaks + HRV summary
    # =====================================================================

    if DEBUG_MODE:
        fig, axes = plt.subplots(6, 1, figsize=(16, 22),
                                 gridspec_kw={'height_ratios': [3, 2, 2, 2, 2, 3]})
        fig.suptitle(
            f'Single-channel vs 4-channel fusion  |  video {VIDEO_START}s ~ {VIDEO_END}s',
            fontsize=13,
        )

        ax = axes[0]
        ax.plot(df_aw_hr['video_time_s'], df_aw_hr['heartRate'],
                'o-', ms=3, lw=1.2, label=f'Apple Watch ({aw_mean:.0f} bpm)')
        ax.plot(df_wb_hr['video_time_s'], df_wb_hr['hr'],
                's-', ms=3, lw=1.2, label=f'Wristband ({wb_mean:.0f} bpm)')
        ax.plot(ppg_t0_video + t_1ch, hr_1ch_s,
                lw=1.0, alpha=0.8, label=f'PPG ch0 ({mean_1ch:.0f} bpm)')
        ax.plot(ppg_t0_video + t_4ch, hr_4ch_s,
                lw=1.5, label=f'PPG 4ch nk2 ({mean_4ch:.0f} bpm)')
        ax.plot(ppg_t0_video + t_4ch_hv, hr_4ch_hv_s,
                lw=1.5, color='#9467bd',
                label=f'PPG 4ch hrvas ({mean_4ch_hv:.0f} bpm)')
        ax.set_ylabel('Heart Rate (bpm)')
        ax.set_xlabel('video_time_s (s)')
        ax.legend(fontsize=8, ncol=2)
        ax.grid(False)
        ax.set_title('HR comparison')

        t_ppg = np.arange(len(ppg_4ch)) / ppg_fs
        show_n2 = min(int(15 * ppg_fs), len(ppg_ch0))
        t_show = t_ppg[:show_n2]
        ch_colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728']

        per_ch_peaks_list = []
        for ch in range(4):
            try:
                pks, _ = _detect_peaks(ppg_4ch[:, ch], ppg_fs)
            except Exception:
                pks = np.array([], dtype=int)
            per_ch_peaks_list.append(pks)

        conf_in_view = confident_4ch[confident_4ch < show_n2]
        gap_in_view  = gapfill_4ch[gapfill_4ch < show_n2]

        for ch in range(4):
            ax = axes[1 + ch]
            pre = _preprocess(ppg_4ch[:, ch], ppg_fs)
            ax.plot(t_show, pre[:show_n2], lw=0.6, color=ch_colors[ch], alpha=0.7)

            ch_pks = per_ch_peaks_list[ch]
            ch_pks_view = ch_pks[ch_pks < show_n2]
            ax.scatter(ch_pks_view / ppg_fs, pre[ch_pks_view],
                       color=ch_colors[ch], s=25, zorder=3, marker='o',
                       label=f'ch{ch} peaks ({len(ch_pks_view)})')

            for fp in conf_in_view:
                ax.axvline(fp / ppg_fs, color='limegreen', alpha=0.35, lw=0.8, zorder=1)
            for fp in gap_in_view:
                ax.axvline(fp / ppg_fs, color='orange', alpha=0.5, lw=1.0,
                           linestyle='--', zorder=1)

            if ch == 0:
                ax.axvline(np.nan, color='limegreen', alpha=0.6, lw=1.2,
                           label=f'fused confident ({len(conf_in_view)})')
                if len(gap_in_view) > 0:
                    ax.axvline(np.nan, color='orange', alpha=0.7, lw=1.2,
                               linestyle='--',
                               label=f'fused gap-fill ({len(gap_in_view)})')

            ax.set_ylabel(f'ch{ch}', fontsize=9)
            ax.legend(fontsize=7, loc='upper right')
            ax.grid(False)
            if ch < 3:
                ax.set_xticklabels([])
            else:
                ax.set_xlabel('Time from segment start (s)')

        axes[1].set_title('Per-channel peaks + fused beat positions — first 15s')

        ax = axes[5]
        ax.axis('off')
        col_x = [0.05, 0.40]
        titles = ['HRV — single-channel (ch0)', 'HRV — 4-channel fusion']
        bg_colors = ['wheat', 'lightgreen']
        hrv_dicts = [hrv_1ch, hrv_4ch]
        for col, (title, hrv_d, bg) in enumerate(zip(titles, hrv_dicts, bg_colors)):
            lines = [title, '']
            for key, label in hrv_keys:
                v = hrv_d.get(key)
                lines.append(f'  {label}: {v:.3f}' if v is not None else f'  {label}: N/A')
            lines.append('')
            lines.append('  Ground truth:')
            lines.append(f'    Apple Watch mean HR: {aw_mean:.1f} bpm')
            lines.append(f'    Wristband mean HR:   {wb_mean:.1f} bpm')
            ax.text(col_x[col], 0.95, '\n'.join(lines), transform=ax.transAxes,
                    fontsize=10, verticalalignment='top', fontfamily='monospace',
                    bbox=dict(boxstyle='round', facecolor=bg, alpha=0.5))

        plt.tight_layout()
        out_path = os.path.join(results_dir,
                                f'compare_1ch_4ch_{VIDEO_START}_{VIDEO_END}.png')
        fig.savefig(out_path, dpi=150)
        plt.close(fig)
        print(f'\nDebug figure saved: {out_path}')

    # =====================================================================
    # HR 专用对比图：Ground Truth vs PPG 4ch fusion
    # =====================================================================

    # ── RR: rr.csv stores IBI (ms) → compute windowed HRV ───────────────────
    df_rr = results[('wristband', 'rr')].copy()
    df_rr['rr'] = df_rr['rr'].astype(float)
    rr_ms = df_rr['rr'].to_numpy()
    rr_time = df_rr['video_time_s'].to_numpy()

    ibi_valid = (rr_ms >= 400.0) & (rr_ms <= 1800.0)
    rr_ms_v = rr_ms[ibi_valid]
    rr_time_v = rr_time[ibi_valid]

    hrv_win_sec  = 60.0
    hrv_step_sec = 10.0
    t_hrv_rr, rmssd_rr, sdnn_rr = [], [], []
    if len(rr_ms_v) >= 4:
        for t_c in np.arange(
            rr_time_v[0] + hrv_win_sec / 2,
            rr_time_v[-1] - hrv_win_sec / 2 + hrv_step_sec,
            hrv_step_sec,
        ):
            w = rr_ms_v[
                (rr_time_v >= t_c - hrv_win_sec / 2) &
                (rr_time_v <  t_c + hrv_win_sec / 2)
            ]
            t_hrv_rr.append(t_c)
            if len(w) >= 8:
                rmssd_rr.append(float(np.sqrt(np.mean(np.diff(w) ** 2))))
                sdnn_rr.append(float(np.std(w, ddof=1)))
            else:
                rmssd_rr.append(np.nan)
                sdnn_rr.append(np.nan)
    t_hrv_rr = np.array(t_hrv_rr)
    rmssd_rr  = np.array(rmssd_rr)
    sdnn_rr   = np.array(sdnn_rr)

    # ── EDA processing ───────────────────────────────────────────────────────
    import neurokit2 as nk
    df_eda = results[('wristband', 'eda')].copy()
    df_eda['eda'] = df_eda['eda'].astype(float)
    eda_raw = df_eda['eda'].to_numpy()
    eda_time = df_eda['video_time_s'].to_numpy()
    eda_fs = float(estimate_sampling_rate(df_eda['timestamp'].to_numpy()))
    print(f'\nEDA sampling rate: {eda_fs:.1f} Hz  |  samples: {len(eda_raw)}'
          f'  ({len(eda_raw)/eda_fs:.1f}s)')

    # Basic QC: remove NaN/inf and out-of-range values (BioVital S2 unit: uS, typical 0.01-100)
    eda_qc = eda_raw.copy()
    eda_qc[~np.isfinite(eda_qc)] = np.nan
    eda_qc[(eda_qc < 0.0) | (eda_qc > 100.0)] = np.nan
    nan_mask = np.isnan(eda_qc)
    if nan_mask.any() and not nan_mask.all():
        idx = np.arange(len(eda_qc))
        eda_qc[nan_mask] = np.interp(idx[nan_mask], idx[~nan_mask], eda_qc[~nan_mask])

    try:
        eda_signals, eda_info = nk.eda_process(
            eda_qc, sampling_rate=int(eda_fs), method='neurokit')
        phasic_df = nk.eda_phasic(
            eda_signals['EDA_Clean'], sampling_rate=int(eda_fs), method='highpass')
        eda_signals['EDA_Tonic_custom']  = phasic_df['EDA_Tonic']
        eda_signals['EDA_Phasic_custom'] = phasic_df['EDA_Phasic']
        peak_signals, _ = nk.eda_peaks(
            eda_signals['EDA_Phasic_custom'], sampling_rate=int(eda_fs), method='neurokit')
        eda_signals = pd.concat(
            [eda_signals, peak_signals.add_suffix('_custom')], axis=1)
        eda_ok = True
    except Exception as e:
        print(f'EDA processing failed: {e}')
        eda_ok = False

    df_skin = results[('wristband', 'skin_temp')].copy()
    df_skin['skin_temp'] = df_skin['skin_temp'].astype(float)

    # ── Figure layout ────────────────────────────────────────────────────────
    mode_tag = 'debug' if DEBUG_MODE else 'viz'
    fig_hr, (ax_hr, ax_hrv, ax_eda, ax_temp) = plt.subplots(
        4, 1, figsize=(14, 15), sharex=True,
        gridspec_kw={'height_ratios': [3, 2, 3, 2]},
    )
    fig_hr.suptitle(
        f'Physiological Signals  [{mode_tag}]  |  video {VIDEO_START}s ~ {VIDEO_END}s',
        fontsize=13,
    )

    # ── Panel 1: Heart Rate ──────────────────────────────────────────────────
    ax_hr.plot(df_aw_hr['video_time_s'], df_aw_hr['heartRate'],
               'o-', ms=3, lw=1.2, color='#1f77b4',
               label=f'Apple Watch ({aw_mean:.0f} bpm, n={len(df_aw_hr)})')
    ax_hr.plot(df_wb_hr['video_time_s'], df_wb_hr['hr'],
               's-', ms=3, lw=1.2, color='#ff7f0e',
               label=f'Wristband HR ({wb_mean:.0f} bpm, n={len(df_wb_hr)})')
    if DEBUG_MODE:
        ax_hr.plot(ppg_t0_video + t_4ch, hr_4ch_s,
                   lw=1.8, color='#2ca02c',
                   label=f'PPG 4ch nk2 ({mean_4ch:.0f} bpm, '
                         f'Δ AW={mean_4ch - aw_mean:+.1f}, '
                         f'Δ WB={mean_4ch - wb_mean:+.1f})')
        ax_hr.plot(ppg_t0_video + t_4ch_hv, hr_4ch_hv_s,
                   lw=1.8, color='#9467bd',
                   label=f'PPG 4ch hrvas ({mean_4ch_hv:.0f} bpm, '
                         f'Δ AW={mean_4ch_hv - aw_mean:+.1f}, '
                         f'Δ WB={mean_4ch_hv - wb_mean:+.1f})')
        ax_hr.plot(ppg_t0_video + t_1ch, hr_1ch_s,
                   lw=1.0, alpha=0.5, color='gray', linestyle='--',
                   label=f'PPG ch0 single ({mean_1ch:.0f} bpm, '
                         f'Δ AW={mean_1ch - aw_mean:+.1f})')
    ax_hr.set_ylabel('Heart Rate (bpm)')
    ax_hr.set_title('Heart Rate')
    ax_hr.legend(fontsize=8)
    ax_hr.grid(False)

    # ── Panel 2: HRV from RR intervals ──────────────────────────────────────
    ax_hrv2 = ax_hrv.twinx()
    if len(t_hrv_rr) > 0:
        ax_hrv.plot(t_hrv_rr, rmssd_rr,
                    lw=1.5, color='#2ca02c', label=f'RMSSD (ms, win={hrv_win_sec:.0f}s)')
        ax_hrv2.plot(t_hrv_rr, sdnn_rr,
                     lw=1.5, color='#9467bd', linestyle='--',
                     label=f'SDNN (ms, win={hrv_win_sec:.0f}s)')
    else:
        ax_hrv.text(0.5, 0.5, 'Not enough RR data for HRV',
                    transform=ax_hrv.transAxes, ha='center', va='center',
                    fontsize=11, color='gray')
    ax_hrv.set_ylabel('RMSSD (ms)', color='#2ca02c')
    ax_hrv.tick_params(axis='y', labelcolor='#2ca02c')
    ax_hrv2.set_ylabel('SDNN (ms)', color='#9467bd')
    ax_hrv2.tick_params(axis='y', labelcolor='#9467bd')
    lines1, labels1 = ax_hrv.get_legend_handles_labels()
    lines2, labels2 = ax_hrv2.get_legend_handles_labels()
    ax_hrv.legend(lines1 + lines2, labels1 + labels2, fontsize=8)
    ax_hrv.set_title(f'HRV from RR intervals  (step={hrv_step_sec:.0f}s)')
    ax_hrv.grid(False)

    # ── Panel 3: EDA ─────────────────────────────────────────────────────────
    if eda_ok:
        ax_eda.plot(eda_time, eda_signals['EDA_Tonic_custom'],
                    lw=1.5, color='#8c564b', label='EDA Tonic (uS)')
        if DEBUG_MODE:
            ax_eda.plot(eda_time, eda_signals['EDA_Clean'],
                        lw=0.8, color='#8c564b', alpha=0.35, label='EDA cleaned (uS)')
            ax_phasic = ax_eda.twinx()
            ax_phasic.plot(eda_time, eda_signals['EDA_Phasic_custom'],
                           lw=1.0, color='#e377c2', alpha=0.8, label='Phasic (uS)')
            scr_peak_col  = 'SCR_Peaks_custom'  if 'SCR_Peaks_custom'  in eda_signals.columns else 'SCR_Peaks'
            scr_onset_col = 'SCR_Onsets_custom' if 'SCR_Onsets_custom' in eda_signals.columns else 'SCR_Onsets'
            scr_peak_idx  = np.where(eda_signals[scr_peak_col].to_numpy()  == 1)[0]
            scr_onset_idx = np.where(eda_signals[scr_onset_col].to_numpy() == 1)[0]
            if len(scr_peak_idx):
                ax_phasic.scatter(eda_time[scr_peak_idx],
                                  eda_signals['EDA_Phasic_custom'].iloc[scr_peak_idx],
                                  marker='x', s=40, color='red', zorder=4,
                                  label=f'SCR peaks ({len(scr_peak_idx)})')
            if len(scr_onset_idx):
                ax_phasic.scatter(eda_time[scr_onset_idx],
                                  eda_signals['EDA_Phasic_custom'].iloc[scr_onset_idx],
                                  marker='o', s=20, color='orange', zorder=4,
                                  label=f'SCR onsets ({len(scr_onset_idx)})')
            ax_phasic.set_ylabel('Phasic (uS)', color='#e377c2')
            ax_phasic.tick_params(axis='y', labelcolor='#e377c2')
            lines1, labels1 = ax_eda.get_legend_handles_labels()
            lines2, labels2 = ax_phasic.get_legend_handles_labels()
            ax_eda.legend(lines1 + lines2, labels1 + labels2, fontsize=8, ncol=2)
        else:
            ax_eda.legend(fontsize=8)
    else:
        ax_eda.text(0.5, 0.5, 'EDA processing failed', transform=ax_eda.transAxes,
                    ha='center', va='center', fontsize=12, color='gray')

    eda_title = 'EDA — Tonic / Phasic / SCR (highpass)' if DEBUG_MODE else 'EDA — Tonic'
    ax_eda.set_ylabel('EDA / Tonic (uS)', color='#8c564b')
    ax_eda.tick_params(axis='y', labelcolor='#8c564b')
    ax_eda.set_title(eda_title, fontsize=9)
    ax_eda.grid(False)

    # ── Panel 4: Skin Temperature ────────────────────────────────────────────
    ax_temp.plot(df_skin['video_time_s'], df_skin['skin_temp'],
                 lw=1.2, color='#d62728', label='Skin temperature (°C)')
    ax_temp.set_ylabel('Skin Temp (°C)', color='#d62728')
    ax_temp.tick_params(axis='y', labelcolor='#d62728')
    ax_temp.set_xlabel('Video time (s)')
    ax_temp.set_title('Skin Temperature')
    ax_temp.legend(fontsize=8)
    ax_temp.grid(False)

    fig_hr.tight_layout()
    hr_path = os.path.join(results_dir,
                           f'hr_ppg_{VIDEO_START}_{VIDEO_END}_{mode_tag}.png')
    fig_hr.savefig(hr_path, dpi=150)
    plt.close(fig_hr)
    print(f'Figure saved: {hr_path}')