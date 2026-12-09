"""PPG 信号处理：基于 neurokit2 / heartpy 从 PPG 波形计算心率和 HRV。"""

import numpy as np
import neurokit2 as nk
import heartpy as hp
from scipy.signal import butter, filtfilt, medfilt, savgol_filter


def estimate_sampling_rate(timestamps_ms: np.ndarray) -> float:
    """从毫秒时间戳估算采样率 (Hz)。"""
    diffs = np.diff(timestamps_ms.astype(float))
    return 1000.0 / np.median(diffs)


def smooth_hr(
    hr: np.ndarray,
    medfilt_kernel: int = 5,
    savgol_window: int = 7,
    savgol_poly: int = 2,
    hr_lo: float = 30.0,
    hr_hi: float = 200.0,
) -> np.ndarray:
    """对 1 Hz HR 序列做后处理平滑。

    三个阶段：
      1. 生理范围裁剪：将超出 [hr_lo, hr_hi] 的值置为 NaN
      2. 中值滤波：消除孤立尖刺（对脉冲噪声效果最好）
      3. Savitzky-Golay 滤波：平滑剩余高频抖动，保留趋势形状

    NaN 位置在平滑前用线性插值填充，平滑后恢复为 NaN。

    Parameters
    ----------
    hr : 1-D array  原始 HR（bpm），可含 NaN
    medfilt_kernel : int  中值滤波窗口（必须为奇数），默认 5
    savgol_window : int  Savitzky-Golay 窗口（必须为奇数），默认 7
    savgol_poly : int  Savitzky-Golay 多项式阶数，默认 2
    hr_lo / hr_hi : float  生理合理范围（bpm）
    """
    out = hr.astype(float).copy()

    out[(out < hr_lo) | (out > hr_hi)] = np.nan

    nan_mask = np.isnan(out)
    if nan_mask.all():
        return out

    idx = np.arange(len(out))
    out[nan_mask] = np.interp(idx[nan_mask], idx[~nan_mask], out[~nan_mask])

    if medfilt_kernel > 0:
        out = medfilt(out, kernel_size=medfilt_kernel)

    if savgol_window > 0 and len(out) >= savgol_window:
        out = savgol_filter(out, window_length=savgol_window, polyorder=savgol_poly)

    out[nan_mask] = np.nan
    return out


def _preprocess(signal: np.ndarray, sampling_rate: float) -> np.ndarray:
    """带通滤波（0.5–4 Hz）+ z-score + 极性修正 + 截幅。

    处理步骤：
      1. 4阶 Butterworth 带通 0.5–4 Hz（filtfilt 零相位）：去基线漂移，保留心跳频率及其谐波
      2. z-score 标准化
      3. 极性检测：若第 5 百分位比第 95 百分位距零更远则取反（BioVital S2 绿光极性为负）
      4. 截幅 ±4σ：防止极端运动尖峰破坏 Elgendi 算法的自适应阈值
    """
    nyq = sampling_rate / 2.0
    b, a = butter(4, [0.5 / nyq, 4.0 / nyq], btype='band')
    filtered = filtfilt(b, a, signal.astype(float))

    std = filtered.std()
    if std == 0:
        return filtered
    arr = (filtered - filtered.mean()) / std

    if abs(float(np.percentile(arr, 5))) > abs(float(np.percentile(arr, 95))):
        arr = -arr

    arr = np.clip(arr, -4.0, 4.0)
    return arr


def _detect_peaks(signal: np.ndarray, sampling_rate: float):
    """预处理 + nk2 峰值检测 + ho2025 质量评估。

    Returns
    -------
    peaks : np.ndarray  检测到的峰值索引
    quality : np.ndarray  逐采样点质量分数（0/1，ho2025 方法）
    """
    preprocessed = _preprocess(signal, sampling_rate)
    signals, info = nk.ppg_process(preprocessed, sampling_rate=int(sampling_rate))
    quality = np.asarray(
        nk.ppg_quality(signals['PPG_Clean'],
                       peaks=info['PPG_Peaks'],
                       sampling_rate=int(sampling_rate),
                       method='ho2025'),
        dtype=float,
    )
    return info['PPG_Peaks'], quality


def ppg_compute_hr(
    ppg_signal: np.ndarray,
    sampling_rate: float,
    window_sec: float = 8.0,
    step_sec: float = 1.0,
    quality_threshold: float = 0.5,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
) -> tuple[np.ndarray, np.ndarray]:
    """滑动窗口计算心率，输出约 1 Hz 的 HR 序列。

    原理与 Apple Watch / BioVital 自带 HR 一致：在 window_sec 秒的窗口内
    收集所有有效 IBI（通过质量过滤和生理范围过滤），取中位数换算成 bpm。
    窗口每 step_sec 秒滑动一次。

    Parameters
    ----------
    ppg_signal : 1-D array
    sampling_rate : float
    window_sec : float
        滑动窗口长度（秒），默认 8s（约覆盖 8 个心跳，足以稳健估计均值）。
    step_sec : float
        窗口步长（秒），默认 1s（输出 1 Hz）。
    quality_threshold : float
        低于此值的峰值不参与计算。默认 0.5。
    ibi_min_ms / ibi_max_ms : float
        IBI 合理范围（ms），对应 33–150 bpm。超出范围的 IBI 直接丢弃。

    Returns
    -------
    t_hr : 1-D array  每个 HR 估计值对应的时间（秒，窗口中心）
    hr   : 1-D array  心率（bpm），无有效 IBI 的窗口为 NaN
    """
    peaks, quality = _detect_peaks(ppg_signal, sampling_rate)
    good_peaks = peaks[quality[peaks] >= quality_threshold]

    n = len(ppg_signal)
    win = int(window_sec * sampling_rate)
    step = int(step_sec * sampling_rate)

    t_hr, hr = [], []
    for start in range(0, n - win + 1, step):
        end = start + win
        w_peaks = good_peaks[(good_peaks >= start) & (good_peaks < end)]
        t_center = (start + win / 2) / sampling_rate
        if len(w_peaks) < 2:
            t_hr.append(t_center)
            hr.append(np.nan)
            continue
        ibis = np.diff(w_peaks) / sampling_rate * 1000.0
        valid = ibis[(ibis >= ibi_min_ms) & (ibis <= ibi_max_ms)]
        if len(valid) == 0:
            t_hr.append(t_center)
            hr.append(np.nan)
        else:
            t_hr.append(t_center)
            hr.append(60000.0 / np.median(valid))

    return np.array(t_hr), np.array(hr)


def ppg_compute_quality(
    ppg_signal: np.ndarray,
    sampling_rate: float,
) -> np.ndarray:
    """返回逐采样点的 PPG 信号质量分数（ho2025，0/1 二值）。"""
    _peaks, quality = _detect_peaks(ppg_signal, sampling_rate)
    return quality


def ppg_compute_hrv(
    ppg_signal: np.ndarray,
    sampling_rate: float,
    quality_threshold: float = 0.5,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
) -> dict:
    """从 PPG 信号计算 HRV 指标。

    仅使用高质量峰值，并在不合理 IBI 处切断序列，
    取最长的连续有效段进行 HRV 计算。
    """
    peaks, quality = _detect_peaks(ppg_signal, sampling_rate)
    good_peaks = peaks[quality[peaks] >= quality_threshold]
    if len(good_peaks) < 3:
        return {}

    ibis_ms = np.diff(good_peaks) / sampling_rate * 1000.0
    breaks = np.where((ibis_ms < ibi_min_ms) | (ibis_ms > ibi_max_ms))[0]
    split_at = np.concatenate([[-1], breaks, [len(good_peaks) - 1]])
    runs = []
    for i in range(len(split_at) - 1):
        run = good_peaks[split_at[i] + 1: split_at[i + 1] + 1]
        if len(run) >= 3:
            runs.append(run)
    if not runs:
        return {}

    best_run = max(runs, key=len)
    hrv_df = nk.hrv(best_run, sampling_rate=int(sampling_rate), show=False)
    return hrv_df.iloc[0].to_dict()


# ═════════════════════════════════════════════════════════════════════════════
# FFT 版本
# ═════════════════════════════════════════════════════════════════════════════


def ppg_compute_hr_fft(
    ppg_signal: np.ndarray,
    sampling_rate: float,
    window_sec: float = 8.0,
    step_sec: float = 1.0,
    freq_lo: float = 40.0 / 60.0,
    freq_hi: float = 3.0,
    nfft_mult: int = 4,
    half_rate_alpha: float = 0.6,
    tol_hz: float = 0.15,
) -> tuple[np.ndarray, np.ndarray]:
    """滑动窗口 FFT + half-rate correction 计算心率。

    每个窗口的处理流程：
      1. 4 阶 Butterworth 带通 freq_lo–freq_hi Hz（零相位 filtfilt）
      2. 乘以 Hann 窗
      3. 零填充至 nfft_mult 倍窗口长度后做 FFT
      4. 取功率谱（幅值平方）
      5. 在 freq_lo–freq_hi 范围内找最大功率频率 f0
      6. Half-rate correction：若 2*f0 仍在 freq_hi 内，
         且 P(2*f0) > alpha * P(f0)，则改选 2*f0
      7. HR = 60 × f_final

    Parameters
    ----------
    ppg_signal : 1-D array  原始 PPG 信号
    sampling_rate : float
    window_sec : float  窗口长度（秒），默认 8s
    step_sec : float  窗口步长（秒），默认 1s
    freq_lo / freq_hi : float  感兴趣频段（Hz），默认 0.667–3.0 对应 40–180 bpm
    nfft_mult : int  FFT 零填充倍数，默认 4
    half_rate_alpha : float  half-rate 判定阈值，默认 0.7
    tol_hz : float  在 2*f0 附近搜索峰值的容差（Hz），默认 0.15

    Returns
    -------
    t_hr : 1-D array  窗口中心时间（秒）
    hr   : 1-D array  心率（bpm）
    """
    signal = ppg_signal.astype(float)

    nyq = sampling_rate / 2.0
    b, a = butter(4, [freq_lo / nyq, freq_hi / nyq], btype='band')
    filtered = filtfilt(b, a, signal)

    n = len(filtered)
    win = int(window_sec * sampling_rate)
    step = int(step_sec * sampling_rate)
    nfft = win * nfft_mult
    hann = np.hanning(win)

    freqs = np.fft.rfftfreq(nfft, d=1.0 / sampling_rate)
    band_mask = (freqs >= freq_lo) & (freqs <= freq_hi)
    freqs_band = freqs[band_mask]

    t_hr, hr = [], []
    for start in range(0, n - win + 1, step):
        segment = filtered[start:start + win]
        windowed = segment * hann
        power = np.abs(np.fft.rfft(windowed, n=nfft)) ** 2

        power_band = power[band_mask]
        f0 = freqs_band[np.argmax(power_band)]
        p0 = power_band.max()

        f_final = f0
        f_double = 2.0 * f0
        if f_double <= freq_hi:
            mask_2f = (freqs >= f_double - tol_hz) & (freqs <= f_double + tol_hz)
            if mask_2f.any():
                p_2f = float(power[mask_2f].max())
                if p_2f > half_rate_alpha * p0:
                    f_final = freqs[mask_2f][np.argmax(power[mask_2f])]
        t_hr.append((start + win / 2) / sampling_rate)
        hr.append(60.0 * f_final)

    return np.array(t_hr), np.array(hr)


# ═════════════════════════════════════════════════════════════════════════════
# HeartPy 版本
# ═════════════════════════════════════════════════════════════════════════════


def ppg_compute_hr_heartpy(
    ppg_signal: np.ndarray,
    sampling_rate: float,
    window_sec: float = 8.0,
    step_sec: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """滑动窗口使用 heartpy 计算心率，输出约 1 Hz 的 HR 序列。

    Parameters
    ----------
    ppg_signal : 1-D array
    sampling_rate : float
    window_sec : float
        滑动窗口长度（秒），默认 8s。
    step_sec : float
        窗口步长（秒），默认 1s（输出 1 Hz）。

    Returns
    -------
    t_hr : 1-D array  每个 HR 估计值对应的时间（秒，窗口中心）
    hr   : 1-D array  心率（bpm），heartpy 处理失败的窗口为 NaN
    """
    preprocessed = _preprocess(ppg_signal, sampling_rate)

    n = len(preprocessed)
    win = int(window_sec * sampling_rate)
    step = int(step_sec * sampling_rate)

    t_hr, hr = [], []
    for start in range(0, n - win + 1, step):
        end = start + win
        segment = preprocessed[start:end]
        t_center = (start + win / 2) / sampling_rate
        try:
            wd, m = hp.process(segment, sample_rate=sampling_rate)
            bpm = m.get('bpm', np.nan)
            if bpm is None or bpm <= 0:
                bpm = np.nan
            t_hr.append(t_center)
            hr.append(float(bpm))
        except Exception:
            t_hr.append(t_center)
            hr.append(np.nan)

    return np.array(t_hr), np.array(hr)


def ppg_compute_hrv_heartpy(
    ppg_signal: np.ndarray,
    sampling_rate: float,
) -> dict:
    """使用 heartpy 对整段 PPG 信号计算 HRV 指标。

    Returns
    -------
    dict  包含 heartpy 输出的 HRV 相关 measures，处理失败返回空 dict。
    """
    preprocessed = _preprocess(ppg_signal, sampling_rate)
    try:
        wd, m = hp.process(preprocessed, sample_rate=sampling_rate)
    except Exception:
        return {}

    hrv_keys = [
        'bpm', 'ibi', 'sdnn', 'sdsd', 'rmssd', 'pnn20', 'pnn50',
        'hr_mad', 'sd1', 'sd2', 's', 'sd1/sd2',
        'breathingrate',
    ]
    result = {}
    for k in hrv_keys:
        v = m.get(k)
        if v is not None:
            result[k] = float(v)
    return result


# ═════════════════════════════════════════════════════════════════════════════
# HRVAS 版本
# ═════════════════════════════════════════════════════════════════════════════


def ppg_compute_hrv_hrvas(
    ppg_signal: np.ndarray,
    sampling_rate: float,
    quality_threshold: float = 0.5,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
    detrend_method: str = 'smoothness_priors',
    detrend_lambda: float = 500.0,
    outlier_method: str = 'percent',
    outlier_limit: float = 0.2,
) -> dict:
    """使用 HRVAS 包对 PPG 信号计算 HRV 指标。

    处理流程：
      1. 峰值检测 + ho2025 质量过滤（复用 _detect_peaks）
      2. IBI 生理范围过滤（ibi_min_ms ~ ibi_max_ms）
      3. HRVAS artifact 检测与替换（默认 percent 方法，±20% 阈值）
      4. HRVAS detrend（默认 smoothness_priors，去除低频趋势）
      5. 时域 HRV 指标计算（SDNN、RMSSD、pNN50 等）

    Parameters
    ----------
    ppg_signal : 1-D array
    sampling_rate : float
    quality_threshold : float
        低于此值的峰值不参与计算，默认 0.5。
    ibi_min_ms / ibi_max_ms : float
        IBI 生理合理范围（ms），超出范围的直接丢弃。
    detrend_method : str
        去趋势方法，传给 hrvas.preprocessing.detrend_ibi 的 method 参数。
        可选：'smoothness_priors'（默认）、'polynomial'、'wavelet'。
    detrend_lambda : float
        smoothness_priors 的正则化参数，默认 500。
    outlier_method : str
        伪迹检测方法，传给 hrvas.preprocessing.detect_outliers 的 method 参数。
        可选：'percent'（默认）、'malik'、'kamath'、'acar'。
    outlier_limit : float
        percent 方法的阈值，默认 0.2（即相邻 IBI 差异超过 20% 视为伪迹）。

    Returns
    -------
    dict  包含时域 HRV 指标（单位 ms，HR 单位 bpm）：
          mean_nni, sdnn, rmssd, pnn50, nni_50,
          mean_hr, sd_hr, min_hr, max_hr,
          以及 n_ibi（参与计算的 IBI 数量）。
          失败时返回空 dict。
    """
    from hrvas.preprocessing import detect_outliers, replace_outliers, detrend_ibi
    from hrvas.analysis.time_domain import calculate_standard_metrics

    peaks, quality = _detect_peaks(ppg_signal, sampling_rate)
    good_peaks = peaks[quality[peaks] >= quality_threshold]
    if len(good_peaks) < 4:
        return {}

    # IBI in seconds
    ibi_s = np.diff(good_peaks) / sampling_rate
    time_s = good_peaks[:-1] / sampling_rate

    # 生理范围过滤
    valid_mask = (ibi_s * 1000.0 >= ibi_min_ms) & (ibi_s * 1000.0 <= ibi_max_ms)
    ibi_s = ibi_s[valid_mask]
    time_s = time_s[valid_mask]
    if len(ibi_s) < 4:
        return {}

    # HRVAS 伪迹检测与替换
    try:
        outliers = detect_outliers(ibi_s, method=outlier_method, limit=outlier_limit)
        time_s, ibi_s = replace_outliers(time_s, ibi_s, outliers)
    except Exception:
        pass  # 若失败则跳过，直接用过滤后的 IBI

    # HRVAS 去趋势
    try:
        _, ibi_s = detrend_ibi(time_s, ibi_s, method=detrend_method, lambda_param=detrend_lambda)
    except Exception:
        pass  # 若失败则跳过去趋势步骤

    if len(ibi_s) < 4:
        return {}

    # 时域 HRV 计算
    try:
        results = calculate_standard_metrics(ibi_s)
    except Exception:
        return {}

    return {
        'mean_nni': results.mean_nni,
        'sdnn': results.sdnn,
        'rmssd': results.rmssd,
        'pnn50': results.pnn50,
        'nni_50': results.nni_50,
        'mean_hr': results.mean_hr,
        'sd_hr': results.sd_hr,
        'min_hr': results.min_hr,
        'max_hr': results.max_hr,
        'n_ibi': int(len(ibi_s)),
    }


# ═════════════════════════════════════════════════════════════════════════════
# 4 通道融合
# ═════════════════════════════════════════════════════════════════════════════


def _detect_peaks_multichannel(
    ppg_signals: np.ndarray,
    sampling_rate: float,
    tol_ms: float = 80.0,
    min_confident_channels: int = 2,
    ibi_min_ms: float = 400.0,
    gap_factor: float = 2.0,
    local_window_s: float = 15.0,
) -> tuple[np.ndarray, np.ndarray]:
    """4 通道共识峰值检测 + 自适应间隙填充。

    三个阶段：

    阶段一（全量检测）：
      对每个通道做 _preprocess + nk2 峰检测 + ho2025 质量评估。
      保留全部峰及其质量分，不做任何硬阈值过滤。

    阶段二（聚类评分）：
      将所有通道的峰合并后按时间排序，间距 ≤ tol_ms 的相邻峰归为同一簇。
      每簇计算：
        - 融合峰位置 = 簇内峰位置的中位数
        - n_ch = 簇内不同通道的数量
        - mean_qual = 簇内各峰 ho2025 质量分的均值
        - score = n_ch / 总通道数

    阶段三（两层筛选 + 自适应间隙填充）：
      置信层 — n_ch >= min_confident_channels 的簇无条件保留。
      间隙填充 — 遍历置信峰序列的相邻对，若间距超过
      gap_factor × 局部中位 IBI（从 ±local_window_s 内的置信峰估计），
      从间隙内选得分最高且满足最小间距约束的低置信簇插入。
      迭代直至无间隙可填或无合格候选。

    Parameters
    ----------
    ppg_signals : 2-D array, shape (n_samples, n_channels)
    sampling_rate : float
    tol_ms : float
        同一心跳的最大峰值偏差（ms），默认 80。
    min_confident_channels : int
        置信层所需最少通道数，默认 2。
    ibi_min_ms : float
        填充峰与两侧邻居的最小间距（ms），防止过密填充。默认 400（150 bpm）。
    gap_factor : float
        自适应间隙阈值倍数：间距 > gap_factor × 局部中位 IBI 时触发填充。
        默认 2.0（即缺失 ≥1 拍时填充）。
    local_window_s : float
        估计局部心率时的时间窗口半径（秒），默认 15。

    Returns
    -------
    fused_peaks : 1-D int array
        融合后峰值索引（已排序）。
    quality : 1-D float array, length = n_samples
        每个融合峰位置的值为 score = n_ch / total_channels，
        其余位置为 0。接口与 _detect_peaks 兼容。
    """
    n_samples, n_ch = ppg_signals.shape
    tol_samples = int(tol_ms / 1000.0 * sampling_rate)
    ibi_min_samples = int(ibi_min_ms / 1000.0 * sampling_rate)
    local_win_samples = int(local_window_s * sampling_rate)
    # 用于过滤：只有 [ibi_min, ibi_normal_max] 范围的 IBI 参与局部中位数计算
    ibi_normal_max_samples = int(1500.0 / 1000.0 * sampling_rate)  # 40 bpm

    # ── 阶段一：全通道峰值检测，保留全部 ─────────────────────────────────
    all_peaks: list[tuple[int, int, float]] = []
    for ch in range(n_ch):
        try:
            peaks_ch, quality_ch = _detect_peaks(ppg_signals[:, ch], sampling_rate)
            for p in peaks_ch:
                all_peaks.append((int(p), ch, float(quality_ch[p])))
        except Exception:
            continue

    if not all_peaks:
        return np.array([], dtype=int), np.zeros(n_samples)

    all_peaks.sort(key=lambda x: x[0])

    # ── 阶段二：贪心聚类 + 评分 ──────────────────────────────────────────
    raw_clusters: list[list[tuple[int, int, float]]] = [[all_peaks[0]]]
    for i in range(1, len(all_peaks)):
        if all_peaks[i][0] - raw_clusters[-1][-1][0] <= tol_samples:
            raw_clusters[-1].append(all_peaks[i])
        else:
            raw_clusters.append([all_peaks[i]])

    candidates = []
    for cluster in raw_clusters:
        unique_ch = set(c[1] for c in cluster)
        positions = [c[0] for c in cluster]
        qualities = [c[2] for c in cluster]
        candidates.append({
            'pos': int(np.median(positions)),
            'n_ch': len(unique_ch),
            'mean_qual': float(np.mean(qualities)),
            'score': len(unique_ch) / n_ch,
        })

    # ── 阶段三：置信层 + 自适应间隙填充 ──────────────────────────────────
    kept = [c for c in candidates if c['n_ch'] >= min_confident_channels]
    remaining = [c for c in candidates if c['n_ch'] < min_confident_channels]
    kept.sort(key=lambda c: c['pos'])

    def _local_median_ibi(gap_center: int) -> float:
        """从 gap_center 附近的置信峰间距估计局部中位 IBI。"""
        local_ibis = []
        for j in range(len(kept) - 1):
            ibi = kept[j + 1]['pos'] - kept[j]['pos']
            if not (ibi_min_samples <= ibi <= ibi_normal_max_samples):
                continue
            mid = (kept[j]['pos'] + kept[j + 1]['pos']) // 2
            if abs(mid - gap_center) < local_win_samples:
                local_ibis.append(ibi)
        if local_ibis:
            return float(np.median(local_ibis))
        return float(ibi_normal_max_samples)

    changed = True
    while changed and remaining:
        changed = False

        for i in range(len(kept) - 1):
            left_pos = kept[i]['pos']
            right_pos = kept[i + 1]['pos']
            gap_size = right_pos - left_pos

            threshold = gap_factor * _local_median_ibi((left_pos + right_pos) // 2)
            if gap_size <= threshold:
                continue

            in_gap = [
                u for u in remaining
                if (u['pos'] - left_pos >= ibi_min_samples
                    and right_pos - u['pos'] >= ibi_min_samples)
            ]
            if not in_gap:
                continue

            best = max(in_gap, key=lambda c: (c['n_ch'], c['mean_qual']))
            kept.append(best)
            remaining.remove(best)
            kept.sort(key=lambda c: c['pos'])
            changed = True
            break

    fused_peaks = np.array([c['pos'] for c in kept], dtype=int)
    quality = np.zeros(n_samples)
    for c in kept:
        p = c['pos']
        if 0 <= p < n_samples:
            quality[p] = c['score']

    return fused_peaks, quality


def ppg_compute_hr_4ch(
    ppg_signals: np.ndarray,
    sampling_rate: float,
    step_sec: float = 1.0,
    quality_threshold: float = 0.0,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
    tol_ms: float = 80.0,
    min_confident_channels: int = 2,
) -> tuple[np.ndarray, np.ndarray]:
    """4 通道融合心率计算（nk2 signal_rate）。

    先通过 _detect_peaks_multichannel 获取共识峰值（含间隙填充），
    再用 neurokit2 的 signal_rate 从峰间距计算瞬时心率（样条插值），
    最后按 step_sec 降采样输出。

    Parameters
    ----------
    ppg_signals : 2-D array, shape (n_samples, 4)
    sampling_rate : float
    step_sec : float
        输出时间分辨率（秒），默认 1.0（1 Hz）。
    quality_threshold : float
        融合质量低于此值的峰不参与计算，默认 0.0（信任融合结果）。
    ibi_min_ms / ibi_max_ms : float  IBI 生理范围（ms）
    tol_ms : float  融合容差（ms）
    min_confident_channels : int  置信层所需最少通道数，默认 2

    Returns
    -------
    t_hr : 1-D array  输出时间点（秒，相对信号起点）
    hr   : 1-D array  心率（bpm），超出生理范围的点为 NaN
    """
    peaks, quality = _detect_peaks_multichannel(
        ppg_signals, sampling_rate, tol_ms=tol_ms,
        min_confident_channels=min_confident_channels,
        ibi_min_ms=ibi_min_ms)
    good_peaks = peaks[quality[peaks] >= quality_threshold]

    n = len(ppg_signals)
    if len(good_peaks) < 2:
        step_samples = int(step_sec * sampling_rate)
        t_hr = np.arange(0, n, step_samples) / sampling_rate
        return t_hr, np.full(len(t_hr), np.nan)

    rate = nk.signal_rate(
        good_peaks, sampling_rate=int(sampling_rate), desired_length=n)

    hr_lo = 60000.0 / ibi_max_ms
    hr_hi = 60000.0 / ibi_min_ms
    rate[(rate < hr_lo) | (rate > hr_hi)] = np.nan

    step_samples = int(step_sec * sampling_rate)
    centers = np.arange(0, n, step_samples)
    t_hr = centers / sampling_rate
    hr = rate[centers]

    return t_hr, hr


def ppg_compute_hr_4ch_hrvas(
    ppg_signals: np.ndarray,
    sampling_rate: float,
    step_sec: float = 1.0,
    quality_threshold: float = 0.0,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
    tol_ms: float = 80.0,
    min_confident_channels: int = 2,
    detrend_method: str = 'smoothness_priors',
    detrend_lambda: float = 500.0,
    outlier_method: str = 'percent',
    outlier_limit: float = 0.2,
) -> tuple[np.ndarray, np.ndarray]:
    """4 通道融合心率计算（HRVAS pipeline 清洗 IBI → 插值 HR）。

    与 ppg_compute_hr_4ch 共享前端峰值融合，但后端改用 HRVAS 的
    伪迹检测/替换/去趋势来清洗 IBI 序列，再通过三次样条插值生成
    均匀采样的瞬时心率。

    Parameters
    ----------
    ppg_signals : 2-D array, shape (n_samples, 4)
    sampling_rate : float
    step_sec : float
        输出时间分辨率（秒），默认 1.0。
    quality_threshold : float
        融合质量低于此值的峰不参与计算，默认 0.0。
    ibi_min_ms / ibi_max_ms : float  IBI 生理范围（ms）
    tol_ms : float  融合容差（ms）
    min_confident_channels : int  置信层所需最少通道数
    detrend_method / detrend_lambda : HRVAS 去趋势参数
    outlier_method / outlier_limit : HRVAS 伪迹检测参数

    Returns
    -------
    t_hr : 1-D array  输出时间点（秒，相对信号起点）
    hr   : 1-D array  心率（bpm），无效区域为 NaN
    """
    from scipy.interpolate import CubicSpline
    from hrvas.preprocessing import detect_outliers, replace_outliers, detrend_ibi

    peaks, quality = _detect_peaks_multichannel(
        ppg_signals, sampling_rate, tol_ms=tol_ms,
        min_confident_channels=min_confident_channels,
        ibi_min_ms=ibi_min_ms)
    good_peaks = peaks[quality[peaks] >= quality_threshold]

    n = len(ppg_signals)
    step_samples = int(step_sec * sampling_rate)
    t_hr = np.arange(0, n, step_samples) / sampling_rate

    if len(good_peaks) < 4:
        return t_hr, np.full(len(t_hr), np.nan)

    ibi_s = np.diff(good_peaks) / sampling_rate
    beat_time = good_peaks[:-1] / sampling_rate  # IBI 对应的时间

    valid = (ibi_s * 1000.0 >= ibi_min_ms) & (ibi_s * 1000.0 <= ibi_max_ms)
    ibi_s = ibi_s[valid]
    beat_time = beat_time[valid]
    if len(ibi_s) < 4:
        return t_hr, np.full(len(t_hr), np.nan)

    try:
        outliers = detect_outliers(ibi_s, method=outlier_method, limit=outlier_limit)
        beat_time, ibi_s = replace_outliers(beat_time, ibi_s, outliers)
    except Exception:
        pass

    try:
        _, ibi_s = detrend_ibi(beat_time, ibi_s, method=detrend_method,
                               lambda_param=detrend_lambda)
    except Exception:
        pass

    if len(ibi_s) < 4:
        return t_hr, np.full(len(t_hr), np.nan)

    hr_at_beat = 60.0 / ibi_s

    hr_lo = 60000.0 / ibi_max_ms
    hr_hi = 60000.0 / ibi_min_ms
    phys_ok = (hr_at_beat >= hr_lo) & (hr_at_beat <= hr_hi)
    beat_time = beat_time[phys_ok]
    hr_at_beat = hr_at_beat[phys_ok]
    if len(hr_at_beat) < 4:
        return t_hr, np.full(len(t_hr), np.nan)

    cs = CubicSpline(beat_time, hr_at_beat, extrapolate=False)
    hr = cs(t_hr)

    hr = np.where(np.isnan(hr), np.nan, hr)
    out_range = (~np.isnan(hr)) & ((hr < hr_lo) | (hr > hr_hi))
    hr[out_range] = np.nan

    return t_hr, hr


def ppg_compute_hrv_4ch(
    ppg_signals: np.ndarray,
    sampling_rate: float,
    quality_threshold: float = 0.0,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
    tol_ms: float = 80.0,
    min_confident_channels: int = 2,
    detrend_method: str = 'smoothness_priors',
    detrend_lambda: float = 500.0,
    outlier_method: str = 'percent',
    outlier_limit: float = 0.2,
) -> dict:
    """4 通道融合 HRV 计算（整段，走 HRVAS pipeline）。

    Parameters
    ----------
    ppg_signals : 2-D array, shape (n_samples, 4)
    quality_threshold : float
        融合质量低于此值的峰不参与计算，默认 0.0（信任融合结果）。
    其余参数含义与 ppg_compute_hrv_hrvas 一致。

    Returns
    -------
    dict  时域 HRV 指标，失败返回空 dict。
    """
    from hrvas.preprocessing import detect_outliers, replace_outliers, detrend_ibi
    from hrvas.analysis.time_domain import calculate_standard_metrics

    peaks, quality = _detect_peaks_multichannel(
        ppg_signals, sampling_rate, tol_ms=tol_ms,
        min_confident_channels=min_confident_channels,
        ibi_min_ms=ibi_min_ms)
    good_peaks = peaks[quality[peaks] >= quality_threshold]
    if len(good_peaks) < 4:
        return {}

    ibi_s = np.diff(good_peaks) / sampling_rate
    time_s = good_peaks[:-1] / sampling_rate

    valid_mask = (ibi_s * 1000.0 >= ibi_min_ms) & (ibi_s * 1000.0 <= ibi_max_ms)
    ibi_s = ibi_s[valid_mask]
    time_s = time_s[valid_mask]
    if len(ibi_s) < 4:
        return {}

    try:
        outliers = detect_outliers(ibi_s, method=outlier_method, limit=outlier_limit)
        time_s, ibi_s = replace_outliers(time_s, ibi_s, outliers)
    except Exception:
        pass

    try:
        _, ibi_s = detrend_ibi(time_s, ibi_s, method=detrend_method,
                               lambda_param=detrend_lambda)
    except Exception:
        pass

    if len(ibi_s) < 4:
        return {}

    try:
        results = calculate_standard_metrics(ibi_s)
    except Exception:
        return {}

    return {
        'mean_nni': results.mean_nni,
        'sdnn': results.sdnn,
        'rmssd': results.rmssd,
        'pnn50': results.pnn50,
        'nni_50': results.nni_50,
        'mean_hr': results.mean_hr,
        'sd_hr': results.sd_hr,
        'min_hr': results.min_hr,
        'max_hr': results.max_hr,
        'n_ibi': int(len(ibi_s)),
    }


def ppg_compute_hrv_timeseries_4ch(
    ppg_signals: np.ndarray,
    sampling_rate: float,
    window_sec: float = 60.0,
    step_sec: float = 10.0,
    quality_threshold: float = 0.0,
    min_quality_ratio: float = 0.5,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
    tol_ms: float = 80.0,
    min_confident_channels: int = 2,
    detrend_method: str = 'smoothness_priors',
    detrend_lambda: float = 500.0,
    outlier_method: str = 'percent',
    outlier_limit: float = 0.2,
    min_ibi_count: int = 8,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """4 通道融合滑动窗口 HRV 时间序列。

    先通过 _detect_peaks_multichannel 获取共识峰值（含间隙填充），
    再以滑动窗口走 HRVAS pipeline 计算 RMSSD/SDNN。

    Parameters
    ----------
    ppg_signals : 2-D array, shape (n_samples, 4)
    quality_threshold : float
        融合质量低于此值的峰不参与计算，默认 0.0（信任融合结果）。
    其余参数含义与 ppg_compute_hrv_timeseries 一致，
    新增 tol_ms / min_confident_channels 控制融合行为。

    Returns
    -------
    t_hrv   : 1-D array  窗口中心时间（秒）
    rmssd   : 1-D array  RMSSD（ms），无效窗口为 NaN
    sdnn    : 1-D array  SDNN（ms），无效窗口为 NaN
    quality : 1-D array  窗口内融合质量均值 [0,1]
    """
    from hrvas.preprocessing import detect_outliers, replace_outliers, detrend_ibi
    from hrvas.analysis.time_domain import calculate_standard_metrics

    peaks, quality = _detect_peaks_multichannel(
        ppg_signals, sampling_rate, tol_ms=tol_ms,
        min_confident_channels=min_confident_channels,
        ibi_min_ms=ibi_min_ms)
    good_peaks = peaks[quality[peaks] >= quality_threshold]

    n = len(ppg_signals)
    win = int(window_sec * sampling_rate)
    step = int(step_sec * sampling_rate)

    t_hrv, rmssd_out, sdnn_out, quality_out = [], [], [], []
    for start in range(0, n - win + 1, step):
        end = start + win
        t_center = (start + win / 2) / sampling_rate
        win_quality = float(quality[start:end].mean()) if quality[start:end].any() else 0.0

        if min_quality_ratio > 0.0 and win_quality < min_quality_ratio:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(np.nan)
            continue

        w_peaks = good_peaks[(good_peaks >= start) & (good_peaks < end)]
        if len(w_peaks) < min_ibi_count + 1:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)
            continue

        ibi_s = np.diff(w_peaks) / sampling_rate
        time_s = w_peaks[:-1] / sampling_rate

        valid = (ibi_s * 1000.0 >= ibi_min_ms) & (ibi_s * 1000.0 <= ibi_max_ms)
        ibi_s = ibi_s[valid]
        time_s = time_s[valid]
        if len(ibi_s) < min_ibi_count:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)
            continue

        try:
            outliers = detect_outliers(ibi_s, method=outlier_method, limit=outlier_limit)
            time_s, ibi_s = replace_outliers(time_s, ibi_s, outliers)
        except Exception:
            pass

        try:
            _, ibi_s = detrend_ibi(time_s, ibi_s, method=detrend_method,
                                   lambda_param=detrend_lambda)
        except Exception:
            pass

        if len(ibi_s) < min_ibi_count:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)
            continue

        try:
            res = calculate_standard_metrics(ibi_s)
            t_hrv.append(t_center)
            rmssd_out.append(res.rmssd)
            sdnn_out.append(res.sdnn)
            quality_out.append(win_quality)
        except Exception:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)

    return np.array(t_hrv), np.array(rmssd_out), np.array(sdnn_out), np.array(quality_out)


def ppg_compute_hrv_timeseries(
    ppg_signal: np.ndarray,
    sampling_rate: float,
    window_sec: float = 60.0,
    step_sec: float = 10.0,
    quality_threshold: float = 0.5,
    min_quality_ratio: float = 0.5,
    ibi_min_ms: float = 400.0,
    ibi_max_ms: float = 1800.0,
    detrend_method: str = 'smoothness_priors',
    detrend_lambda: float = 500.0,
    outlier_method: str = 'percent',
    outlier_limit: float = 0.2,
    min_ibi_count: int = 8,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """滑动窗口计算 HRV 时间序列，每个窗口走完整 HRVAS pipeline。

    每个窗口：信号质量检查 → 峰值质量过滤 → IBI 范围过滤 →
              HRVAS outlier 替换 → detrend → RMSSD/SDNN 计算。

    Parameters
    ----------
    ppg_signal : 1-D array
    sampling_rate : float
    window_sec : float
        窗口长度（秒），默认 60s。
    step_sec : float
        窗口步长（秒），默认 10s。
    quality_threshold : float
        ho2025 逐峰质量阈值，低于此值的峰值不参与 IBI 计算，默认 0.5。
    min_quality_ratio : float
        窗口级质量门控：窗口内质量分数均值低于此值时整个窗口输出 NaN，默认 0.5。
        设为 0.0 可关闭此过滤。
    ibi_min_ms / ibi_max_ms : float
        IBI 生理范围（ms），默认 400–1800ms。
    detrend_method : str
        HRVAS 去趋势方法，默认 'smoothness_priors'。
    detrend_lambda : float
        smoothness_priors 正则化参数，默认 500。
    outlier_method : str
        HRVAS 伪迹检测方法，默认 'percent'。
    outlier_limit : float
        percent 方法阈值，默认 0.2。
    min_ibi_count : int
        窗口内有效 IBI 数量下限，低于此值输出 NaN，默认 8。

    Returns
    -------
    t_hrv   : 1-D array  每个窗口中心的时间（秒，相对信号起点）
    rmssd   : 1-D array  RMSSD（ms），无效窗口为 NaN
    sdnn    : 1-D array  SDNN（ms），无效窗口为 NaN
    quality : 1-D array  窗口内逐采样点质量均值 [0, 1]，被质量门控丢弃的窗口为 NaN
    """
    from hrvas.preprocessing import detect_outliers, replace_outliers, detrend_ibi
    from hrvas.analysis.time_domain import calculate_standard_metrics

    # 整段信号做一次峰值检测，避免在每个窗口重复完整检测
    peaks, quality = _detect_peaks(ppg_signal, sampling_rate)
    good_peaks = peaks[quality[peaks] >= quality_threshold]

    n = len(ppg_signal)
    win = int(window_sec * sampling_rate)
    step = int(step_sec * sampling_rate)
    total = max(1, len(range(0, n - win + 1, step)))

    t_hrv, rmssd_out, sdnn_out, quality_out = [], [], [], []
    for i, start in enumerate(range(0, n - win + 1, step)):
        end = start + win
        t_center = (start + win / 2) / sampling_rate
        win_quality = float(quality[start:end].mean())

        # 窗口级质量门控：窗口内逐采样点质量均值必须达标
        if min_quality_ratio > 0.0 and win_quality < min_quality_ratio:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(np.nan)
            continue

        w_peaks = good_peaks[(good_peaks >= start) & (good_peaks < end)]
        if len(w_peaks) < min_ibi_count + 1:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)
            continue

        ibi_s = np.diff(w_peaks) / sampling_rate
        time_s = w_peaks[:-1] / sampling_rate

        # 生理范围过滤
        valid = (ibi_s * 1000.0 >= ibi_min_ms) & (ibi_s * 1000.0 <= ibi_max_ms)
        ibi_s = ibi_s[valid]
        time_s = time_s[valid]
        if len(ibi_s) < min_ibi_count:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            continue

        # HRVAS outlier 替换
        try:
            outliers = detect_outliers(ibi_s, method=outlier_method, limit=outlier_limit)
            time_s, ibi_s = replace_outliers(time_s, ibi_s, outliers)
        except Exception:
            pass

        # HRVAS detrend
        try:
            _, ibi_s = detrend_ibi(time_s, ibi_s, method=detrend_method,
                                   lambda_param=detrend_lambda)
        except Exception:
            pass

        if len(ibi_s) < min_ibi_count:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)
            continue

        try:
            res = calculate_standard_metrics(ibi_s)
            t_hrv.append(t_center)
            rmssd_out.append(res.rmssd)
            sdnn_out.append(res.sdnn)
            quality_out.append(win_quality)
        except Exception:
            t_hrv.append(t_center)
            rmssd_out.append(np.nan)
            sdnn_out.append(np.nan)
            quality_out.append(win_quality)

    return np.array(t_hrv), np.array(rmssd_out), np.array(sdnn_out), np.array(quality_out)