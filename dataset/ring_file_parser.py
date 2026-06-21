#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
智能BIN文件解析器
自动识别并解析Android应用保存的不同格式的BIN文件
"""

import re
import struct
import os
import csv
import json
import math
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple, Union
import logging

# 注意：numpy/scipy 属于可选依赖，且某些环境里在“模块导入阶段”加载 C 扩展可能触发崩溃。
# 因此这里不做顶层 import；只在真正执行 IMU→WAV 时再懒加载。

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(levelname)s:%(name)s:%(message)s')
logger = logging.getLogger(__name__)

class SmartBinParser:
    """智能BIN文件解析器 - 自动识别文件格式"""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def parse_file(self, file_path: str) -> Dict[str, Any]:
        """
        智能解析文件 - 自动识别格式
        """
        result = {
            'file_name': os.path.basename(file_path),
            'file_path': file_path,
            'file_size': 0,
            'success': False,
            'error_message': '',
            'format_type': 'unknown',
            'data_points': [],
            'metadata': {}
        }
        
        try:
            if not os.path.exists(file_path):
                result['error_message'] = f"文件不存在: {file_path}"
                return result
            
            result['file_size'] = os.path.getsize(file_path)
            print(f"📁 开始解析文件: {os.path.basename(file_path)}")
            print(f"📊 文件大小: {result['file_size']:,} 字节")
            
            # 检测文件格式
            format_type = self._detect_file_format(file_path)
            result['format_type'] = format_type
            print(f"🔍 检测到文件格式: {format_type}")
            
            # 根据格式选择解析方法
            if format_type == 'hex_text':
                result = self._parse_hex_text_format(file_path, result)
            elif format_type == 'pure_binary':
                result = self._parse_pure_binary_format(file_path, result)
            elif format_type == 'mixed':
                result = self._parse_mixed_format(file_path, result)
            elif format_type == 'unknown':
                # 对于未知格式，尝试所有解析方法
                result = self._parse_mixed_format(file_path, result)
            
            if result['success']:
                result['metadata'] = self._calculate_metadata(result['data_points'])
                print(f"✅ 解析成功: {len(result['data_points'])} 个数据点")
            
        except Exception as e:
            result['success'] = False
            result['error_message'] = f"解析异常: {str(e)}"
            self.logger.error(f"解析失败: {e}", exc_info=True)
        
        return result
    
    def _detect_file_format(self, file_path: str) -> str:
        """
        检测文件格式
        """
        try:
            # 读取文件前1KB用于格式检测
            with open(file_path, 'rb') as f:
                header_data = f.read(1024)
            
            # 尝试以文本方式解码
            try:
                text_content = header_data.decode('utf-8', errors='ignore')
                
                # 检查是否包含文件信息注释
                if ('# 文件名:' in text_content or '# File name:' in text_content) and ('# 原始数据:' in text_content or '# Raw data:' in text_content):
                    return 'hex_text'
                elif re.search(r'# (原始数据|Raw data): [0-9A-Fa-f]+', text_content):
                    return 'hex_text'
                elif len(text_content.strip()) > 0 and all(c in '0123456789ABCDEFabcdef \n\r\t#:' for c in text_content.replace('原始数据', '').replace('文件名', '')):
                    return 'mixed'
            except:
                pass
            
            # 检查是否为纯二进制格式
            # 查找文件数据帧特征: 00XX3611
            for i in range(len(header_data) - 3):
                if (header_data[i] == 0x00 and 
                    header_data[i + 2] == 0x36 and 
                    header_data[i + 3] == 0x11):
                    return 'pure_binary'
            
            return 'unknown'
            
        except Exception as e:
            self.logger.error(f"格式检测失败: {e}")
            return 'unknown'
    
    def _parse_hex_text_format(self, file_path: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析十六进制文本格式
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            print(f"📋 解析十六进制文本格式")
            
            # 解析文件头信息
            file_info = self._extract_file_info(content)
            result['metadata'].update(file_info)
            
            # 提取十六进制数据
            hex_lines = re.findall(r'# (?:原始数据|Raw data): ([0-9A-Fa-f]+)', content)
            print(f"🔍 找到 {len(hex_lines)} 行十六进制数据")
            
            all_data_points = []
            
            for i, hex_line in enumerate(hex_lines, 1):
                try:
                    points = self._parse_hex_line(hex_line, i)
                    if points:
                        all_data_points.extend(points)
                        if i <= 3:  # 只显示前3行的详细信息
                            print(f"✅ 数据行 {i}: 解析出 {len(points)} 个数据点")
                except Exception as e:
                    if i <= 3:
                        print(f"⚠️ 数据行 {i}: 解析失败 - {e}")
            
            result['data_points'] = all_data_points
            result['success'] = len(all_data_points) > 0
            
            if not result['success']:
                result['error_message'] = "未找到有效的传感器数据"
            
        except Exception as e:
            result['error_message'] = f"十六进制文本解析失败: {str(e)}"
            self.logger.error(f"十六进制文本解析异常: {e}")
        
        return result
    
    def _parse_pure_binary_format(self, file_path: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析纯二进制格式
        """
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            
            print(f"📋 解析纯二进制格式")
            
            # 查找所有文件数据帧
            frames = self._find_binary_frames(data)
            print(f"🔍 找到 {len(frames)} 个二进制数据帧")
            
            all_data_points = []
            
            for i, frame_data in enumerate(frames, 1):
                try:
                    points = self._parse_binary_frame(frame_data, i)
                    if points:
                        all_data_points.extend(points)
                        if i <= 3:
                            print(f"✅ 帧 {i}: 解析出 {len(points)} 个数据点")
                except Exception as e:
                    if i <= 3:
                        print(f"⚠️ 帧 {i}: 解析失败 - {e}")
            
            result['data_points'] = all_data_points
            result['success'] = len(all_data_points) > 0
            
            if not result['success']:
                result['error_message'] = "未找到有效的传感器数据"
            
        except Exception as e:
            result['error_message'] = f"纯二进制解析失败: {str(e)}"
            self.logger.error(f"纯二进制解析异常: {e}")
        
        return result
    
    def _parse_mixed_format(self, file_path: str, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        解析混合格式 (二进制中包含一些文本信息)
        """
        print(f"📋 解析混合格式 - 尝试多种方法")
        
        # 先尝试十六进制文本方式
        hex_result = self._parse_hex_text_format(file_path, result.copy())
        if hex_result['success']:
            return hex_result
        
        # 再尝试纯二进制方式
        binary_result = self._parse_pure_binary_format(file_path, result.copy())
        if binary_result['success']:
            return binary_result
        
        # 都失败了，返回错误
        result['error_message'] = "混合格式解析失败 - 尝试了十六进制文本和纯二进制方式都无效"
        return result
    
    def _extract_file_info(self, content: str) -> Dict[str, str]:
        """提取文件信息"""
        info = {}
        
        patterns = {
            'original_filename': r'# (?:文件名|File name): (.+)',
            'file_type': r'# (?:文件类型|File type): (.+)',
            'user_id': r'# (?:用户ID|User ID): (.+)',
            'device_time': r'# (?:时间|Time): (.+)',
            'download_time': r'# (?:下载时间|Download time): (.+)',
            'total_packets': r'# (?:总包数|Total packets): (\d+)'
        }
        
        for key, pattern in patterns.items():
            match = re.search(pattern, content)
            if match:
                info[key] = match.group(1).strip()
        
        return info
    
    def _parse_hex_line(self, hex_string: str, line_index: int) -> List[Dict[str, Any]]:
        """
        解析单行十六进制数据 - 兼容新旧两种格式
        """
        try:
            # 移除空格并转换为字节
            hex_clean = re.sub(r'\s+', '', hex_string)
            data = bytes.fromhex(hex_clean)
            
            
            # 根据数据长度判断格式类型
            # 新格式(英文): 175字节 = 17字节头部 + 8字节时间戳 + 150字节传感器数据
            # 旧格式(中文): 179字节 = 21字节头部 + 8字节时间戳 + 150字节传感器数据
            if len(data) == 175:
                # 新格式
                timestamp_offset = 17
            elif len(data) == 179:
                # 旧格式
                timestamp_offset = 21
            else:
                # 尝试旧格式的逻辑（兼容性）
                if len(data) >= 29:
                    # 验证是否为旧格式的帧头
                    if data[2] == 0x36 and data[3] == 0x11:
                        # 旧格式的解析逻辑
                        timestamp = struct.unpack('<Q', data[21:29])[0]
                        sensor_data_start = 29
                        available_data = len(data) - sensor_data_start
                        num_points = min(5, available_data // 30)
                        
                        
                        data_points = []
                        for i in range(num_points):
                            point_offset = sensor_data_start + i * 30
                            if point_offset + 30 <= len(data):
                                point = self._parse_sensor_point(data, point_offset, timestamp, i, line_index)
                                if point:
                                    data_points.append(point)
                        return data_points
                
                return []
            
            # 新格式解析逻辑
            if len(data) < timestamp_offset + 8 + 30:  # 最少需要一个数据点
                return []
            
            timestamp = struct.unpack('<Q', data[timestamp_offset:timestamp_offset + 8])[0]
            
            # 解析传感器数据
            sensor_data_start = timestamp_offset + 8
            available_data = len(data) - sensor_data_start
            num_points = min(5, available_data // 30)
            
            data_points = []
            
            for i in range(num_points):
                point_offset = sensor_data_start + i * 30
                
                if point_offset + 30 <= len(data):
                    point = self._parse_sensor_point(data, point_offset, timestamp, i, line_index)
                    if point:
                        data_points.append(point)
            
            return data_points
            
        except Exception as e:
            self.logger.debug(f"解析十六进制行失败: {e}")
            return []
    
    def _find_binary_frames(self, data: bytes) -> List[bytes]:
        """查找二进制数据帧"""
        frames = []
        offset = 0
        
        while offset < len(data) - 4:
            if (data[offset] == 0x00 and 
                data[offset + 2] == 0x36 and 
                data[offset + 3] == 0x11):
                
                frame_data = self._extract_binary_frame(data, offset)
                if frame_data:
                    frames.append(frame_data)
                    offset += len(frame_data)
                else:
                    offset += 4
            else:
                offset += 1
        
        return frames
    
    def _extract_binary_frame(self, data: bytes, start_offset: int) -> Optional[bytes]:
        """提取单个二进制帧"""
        try:
            if start_offset + 29 > len(data):
                return None
            
            # 计算帧长度 (29字节头部 + 传感器数据)
            sensor_data_length = min(150, len(data) - start_offset - 29)  # 5个数据点 × 30字节
            
            if sensor_data_length < 30:
                return None
            
            total_length = 29 + sensor_data_length
            return data[start_offset:start_offset + total_length]
            
        except:
            return None
    
    def _parse_binary_frame(self, frame_data: bytes, frame_index: int) -> List[Dict[str, Any]]:
        """解析二进制帧"""
        try:
            if len(frame_data) < 29:
                return []
            
            timestamp = struct.unpack('<Q', frame_data[21:29])[0]
            
            sensor_data_start = 29
            available_data = len(frame_data) - sensor_data_start
            num_points = available_data // 30
            
            data_points = []
            
            for i in range(num_points):
                point_offset = sensor_data_start + i * 30
                
                if point_offset + 30 <= len(frame_data):
                    point = self._parse_sensor_point(frame_data, point_offset, timestamp, i, frame_index)
                    if point:
                        data_points.append(point)
            
            return data_points
            
        except Exception as e:
            self.logger.debug(f"解析二进制帧失败: {e}")
            return []
    
    def _parse_sensor_point(self, data: bytes, offset: int, frame_timestamp: int, 
                          point_index: int, container_index: int) -> Optional[Dict[str, Any]]:
        """
        解析30字节传感器数据点
        """
        try:
            # PPG数据 (0-11字节)
            green = struct.unpack('<I', data[offset:offset + 4])[0]
            red = struct.unpack('<I', data[offset + 4:offset + 8])[0]
            ir = struct.unpack('<I', data[offset + 8:offset + 12])[0]
            
            # 加速度数据 (12-17字节)
            acc_x = struct.unpack('<h', data[offset + 12:offset + 14])[0]
            acc_y = struct.unpack('<h', data[offset + 14:offset + 16])[0]
            acc_z = struct.unpack('<h', data[offset + 16:offset + 18])[0]
            
            # 陀螺仪数据 (18-23字节)
            gyro_x = struct.unpack('<h', data[offset + 18:offset + 20])[0]
            gyro_y = struct.unpack('<h', data[offset + 20:offset + 22])[0]
            gyro_z = struct.unpack('<h', data[offset + 22:offset + 24])[0]
            
            # 温度数据 (24-29字节)
            temp0 = struct.unpack('<h', data[offset + 24:offset + 26])[0]
            temp1 = struct.unpack('<h', data[offset + 26:offset + 28])[0]
            temp2 = struct.unpack('<h', data[offset + 28:offset + 30])[0]
            
            # 保留原始时间戳，不进行差值计算
            point_timestamp = frame_timestamp
            
            return {
                'container_index': container_index,  # 帧或行索引
                'point_index': point_index,
                'timestamp': point_timestamp,
                'frame_timestamp': frame_timestamp,
                'formatted_time': self._format_timestamp(point_timestamp),
                
                # PPG数据
                'green': green,
                'red': red,
                'ir': ir,
                
                # 加速度数据
                'acc_x': acc_x,
                'acc_y': acc_y,
                'acc_z': acc_z,
                
                # 陀螺仪数据
                'gyro_x': gyro_x,
                'gyro_y': gyro_y,
                'gyro_z': gyro_z,
                
                # 温度数据
                'temp0': temp0,
                'temp1': temp1,
                'temp2': temp2
            }
            
        except Exception as e:
            self.logger.debug(f"解析传感器数据点失败: {e}")
            return None
    
    def _calculate_metadata(self, data_points: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算元数据"""
        if not data_points:
            return {}
        
        timestamps = [p['timestamp'] for p in data_points]
        start_time = min(timestamps)
        end_time = max(timestamps)
        duration = (end_time - start_time) / 1000.0
        data_rate = len(data_points) / duration if duration > 0 else 0
        
        return {
            'total_data_points': len(data_points),
            'start_time': self._format_timestamp(start_time),
            'end_time': self._format_timestamp(end_time),
            'duration_seconds': duration,
            'data_rate_hz': data_rate
        }
    
    def _format_timestamp(self, timestamp_ms: int) -> str:
        """格式化时间戳"""
        try:
            dt_utc = datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc)
            dt_china = dt_utc.astimezone(timezone(timedelta(hours=8)))
            return dt_china.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3] + ' CST'
        except:
            return str(timestamp_ms)
    
    def export_to_csv(self, result: Dict[str, Any], output_path: str) -> bool:
        """导出到CSV"""
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = [
                    'timestamp', 'formatted_time', 'container_index', 'point_index',
                    'green', 'red', 'ir',
                    'acc_x', 'acc_y', 'acc_z',
                    'gyro_x', 'gyro_y', 'gyro_z',
                    'temp0', 'temp1', 'temp2'
                ]
                
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                
                for point in result['data_points']:
                    row = {field: point.get(field, '') for field in fieldnames}
                    writer.writerow(row)
            
            print(f"📄 CSV文件已保存: {output_path}")
            return True
            
        except Exception as e:
            print(f"❌ CSV导出失败: {e}")
            return False

    def export_imu_to_wav_after_parse(
        self,
        result: Dict[str, Any],
        parsed_csv_path: str,
        output_sample_rate: int = 100,
    ) -> Optional[str]:
        """
        解析完成后的最后一步：
        - 基于解析出的 IMU(ACC+GYRO) 计算采样率/每秒样本数统计
        - 将 6 通道 IMU 重采样到固定频率并写出 WAV（用于标注/对齐）

        返回输出 wav 路径；若依赖缺失或数据不足则返回 None。
        """
        data_points = result.get('data_points') or []
        if len(data_points) < 2:
            print("⚠️ IMU→WAV 跳过：数据点过少")
            return None

        # 1) 基础信息：用 timestamp(ms) 计算总时长与估算采样率
        try:
            ts_ms = [int(p["timestamp"]) for p in data_points if "timestamp" in p]
        except Exception:
            print("⚠️ IMU→WAV 跳过：timestamp 字段异常")
            return None

        if len(ts_ms) < 2:
            print("⚠️ IMU→WAV 跳过：timestamp 数据不足")
            return None

        start_ms, end_ms = min(ts_ms), max(ts_ms)
        total_time_span = (end_ms - start_ms) / 1000.0
        if total_time_span <= 0:
            print("⚠️ IMU→WAV 跳过：时间跨度无效")
            return None

        total_samples = len(ts_ms)
        estimated_sample_rate = total_samples / total_time_span

        print("\n--- Ring IMU Sampling Analysis ---")
        print(f"Total samples: {total_samples}")
        print(f"Total time span: {total_time_span:.2f} seconds")
        print(f"Estimated Sample Rate: {estimated_sample_rate:.2f} Hz")

        # 2) 每秒样本数均匀性统计（近似复刻 ring_data_analysis.py）
        sec_buckets: Dict[int, int] = {}
        for t in ts_ms:
            sec = int(math.floor(t / 1000.0))
            sec_buckets[sec] = sec_buckets.get(sec, 0) + 1

        samples_per_second = list(sec_buckets.values())
        if samples_per_second:
            # std 退化为总体标准差；如 numpy 可用则使用其实现
            mean_sps = sum(samples_per_second) / len(samples_per_second)
            var = sum((x - mean_sps) ** 2 for x in samples_per_second) / len(samples_per_second)
            std_sps = math.sqrt(var)
            try:
                import numpy as _np  # type: ignore

                mean_sps = float(_np.mean(samples_per_second))
                std_sps = float(_np.std(samples_per_second))
            except Exception:
                pass

            print(f"Average samples per second: {mean_sps:.2f}")
            print(f"Standard deviation of samples per second: {std_sps:.2f}")

        # 3) 组装 IMU 矩阵 (N x 6)
        imu_cols = ("acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z")
        imu_rows: List[List[float]] = []
        for p in data_points:
            try:
                imu_rows.append([float(p[c]) for c in imu_cols])
            except Exception:
                # 缺字段就跳过该点，避免直接失败
                continue

        if len(imu_rows) < 2:
            print("⚠️ IMU→WAV 跳过：有效 IMU 数据点过少")
            return None

        # 4) 重采样到固定 output_sample_rate，并写 WAV
        num_output_samples = int(math.ceil(total_time_span * float(output_sample_rate)))
        if num_output_samples <= 1:
            print("⚠️ IMU→WAV 跳过：输出样本数无效")
            return None

        base_name = os.path.splitext(os.path.basename(parsed_csv_path))[0]
        output_wav_path = os.path.join(os.path.dirname(parsed_csv_path), f"{base_name}_imu_synced.wav")

        try:
            wav_path = self._resample_and_write_wav(
                imu_rows=imu_rows,
                num_output_samples=num_output_samples,
                output_sample_rate=output_sample_rate,
                output_wav_path=output_wav_path,
            )
        except Exception as e:
            print(f"❌ IMU→WAV 失败: {e}")
            return None

        print("\n--- IMU to Time-Synced WAV Conversion ---")
        print(f"Original data duration: {total_time_span:.2f} seconds with {len(imu_rows)} samples.")
        print(f"Resampled to {num_output_samples} samples to fit a {output_sample_rate} Hz timeline.")
        print(f"Output WAV file duration will also be approximately {total_time_span:.2f} seconds.")
        print(f"File saved at: {wav_path}")
        return wav_path

    def _resample_and_write_wav(
        self,
        imu_rows: List[List[float]],
        num_output_samples: int,
        output_sample_rate: int,
        output_wav_path: str,
    ) -> str:
        """
        将 (N x 6) 的 IMU 序列重采样到指定长度并写入 WAV。
        - 优先用 scipy.signal.resample + scipy.io.wavfile.write
        - 否则用 numpy 线性插值（若可用）+ 标准库 wave 写 16-bit PCM
        """
        # 懒加载 numpy / scipy：避免在脚本启动阶段加载 C 扩展导致崩溃
        try:
            import numpy as np  # type: ignore
        except Exception as e:
            raise RuntimeError("缺少 numpy，无法重采样写 IMU WAV；请安装 numpy") from e

        try:
            from scipy.signal import resample as scipy_resample  # type: ignore
        except Exception:
            scipy_resample = None  # type: ignore

        try:
            from scipy.io.wavfile import write as scipy_write_wav  # type: ignore
        except Exception:
            scipy_write_wav = None  # type: ignore

        data = np.asarray(imu_rows, dtype=np.float64)  # shape (N, 6)

        # 重采样
        if scipy_resample is not None:
            resampled = scipy_resample(data, num_output_samples, axis=0)
        else:
            # 线性插值兜底：按“样本索引”均匀映射（与原脚本基于总时长的思路一致）
            x_old = np.linspace(0.0, 1.0, num=data.shape[0], endpoint=True)
            x_new = np.linspace(0.0, 1.0, num=num_output_samples, endpoint=True)
            resampled = np.vstack([np.interp(x_new, x_old, data[:, ch]) for ch in range(data.shape[1])]).T

        # 归一化到 int16
        max_val = float(np.max(np.abs(resampled))) if resampled.size else 0.0
        if max_val > 0:
            normalized = resampled / max_val
        else:
            normalized = resampled
        scaled = (normalized * 32767.0).astype(np.int16)

        # 写 WAV：优先 scipy，否则用标准库 wave
        os.makedirs(os.path.dirname(output_wav_path), exist_ok=True)
        if scipy_write_wav is not None:
            scipy_write_wav(output_wav_path, int(output_sample_rate), scaled)
            return output_wav_path

        # 标准库 wave：多通道 16-bit PCM，小端
        import wave

        n_channels = scaled.shape[1] if scaled.ndim == 2 else 1
        with wave.open(output_wav_path, "wb") as wf:
            wf.setnchannels(int(n_channels))
            wf.setsampwidth(2)  # int16
            wf.setframerate(int(output_sample_rate))
            wf.writeframes(scaled.tobytes(order="C"))
        return output_wav_path
    
    def export_to_json(self, result: Dict[str, Any], output_path: str) -> bool:
        """导出到JSON"""
        try:
            with open(output_path, 'w', encoding='utf-8') as jsonfile:
                json.dump(result, jsonfile, indent=2, ensure_ascii=False)
            
            print(f"📋 JSON文件已保存: {output_path}")
            return True
            
        except Exception as e:
            print(f"❌ JSON导出失败: {e}")
            return False

def show_data_preview(result: Dict[str, Any], num_points: int = 5):
    """显示数据预览"""
    data_points = result['data_points']
    if not data_points:
        return
    
    print(f"\n📋 前{min(num_points, len(data_points))}个数据点预览:")
    print("-" * 80)
    
    for i, point in enumerate(data_points[:num_points]):
        print(f"数据点 {i+1} (容器{point['container_index']}-点{point['point_index']}):")
        print(f"  时间: {point['formatted_time']}")
        print(f"  PPG:  绿光={point['green']:>8}, 红光={point['red']:>8}, 红外={point['ir']:>8}")
        print(f"  加速度: X={point['acc_x']:>6}, Y={point['acc_y']:>6}, Z={point['acc_z']:>6}")
        print(f"  陀螺仪: X={point['gyro_x']:>6}, Y={point['gyro_y']:>6}, Z={point['gyro_z']:>6}")
        print(f"  温度:   0={point['temp0']:>6}, 1={point['temp1']:>6}, 2={point['temp2']:>6}")
        print()
    
    if len(data_points) > num_points:
        print(f"... (还有 {len(data_points) - num_points} 个数据点)")

def main():
    """主函数"""
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python smart_bin_parser.py <文件路径> [输出目录]")
        print("示例: python smart_bin_parser.py 010203040506_2025_06_26_09_20_43_7.bin")
        return 1
    
    input_file = sys.argv[1]
    default_output_dir = os.path.join(os.path.dirname(input_file), 'output')
    output_dir = sys.argv[2] if len(sys.argv) > 2 else default_output_dir
    
    # 创建输出目录
    os.makedirs(output_dir, exist_ok=True)
    
    # 解析文件
    parser = SmartBinParser()
    result = parser.parse_file(input_file)
    
    if not result['success']:
        print(f"❌ 解析失败: {result['error_message']}")
        return 1
    
    # 显示结果
    metadata = result['metadata']
    print(f"\n🎉 解析成功!")
    print(f"📁 文件名: {result['file_name']}")
    print(f"📋 格式类型: {result['format_type']}")
    print(f"📊 数据点: {metadata.get('total_data_points', 0):,}")
    print(f"⏱️ 时间范围: {metadata.get('start_time', 'N/A')} ~ {metadata.get('end_time', 'N/A')}")
    print(f"📈 持续时间: {metadata.get('duration_seconds', 0):.1f} 秒")
    print(f"📊 数据速率: {metadata.get('data_rate_hz', 0):.1f} Hz")
    
    # 显示文件信息
    if 'original_filename' in result['metadata']:
        print(f"📁 原始文件名: {result['metadata']['original_filename']}")
    if 'user_id' in result['metadata']:
        print(f"👤 用户ID: {result['metadata']['user_id']}")
    if 'device_time' in result['metadata']:
        print(f"🕐 设备时间: {result['metadata']['device_time']}")
    
    # 显示数据预览
    show_data_preview(result)
    
    # 导出文件
    base_name = os.path.splitext(result['file_name'])[0]
    
    csv_path = os.path.join(output_dir, f"{base_name}_parsed.csv")
    csv_ok = parser.export_to_csv(result, csv_path)
    
    json_path = os.path.join(output_dir, f"{base_name}_parsed.json")
    parser.export_to_json(result, json_path)

    # ✅ 解析后的最后一步：IMU → time-synced WAV（用于标注/对齐）
    if csv_ok:
        parser.export_imu_to_wav_after_parse(result, csv_path, output_sample_rate=100)
    
    print(f"\n✨ 解析完成! 输出文件保存在: {output_dir}")
    
    return 0

if __name__ == "__main__":
    exit(main())