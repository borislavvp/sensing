# all devices should be aligned to the video!!!


import argparse
import json
import copy
import numpy as np

from typing import Dict, List

parser = argparse.ArgumentParser()
parser.add_argument("--ring_folder", type=str, required=True)
parser.add_argument("--glasses_folder", type=str, required=True)
parser.add_argument("--watch_folder", type=str, required=True)

parser.add_argument("--ring_marker_path", type=str, required=True)
parser.add_argument("--glasses_marker_path", type=str, required=True)
parser.add_argument("--watch_marker_path", type=str, required=True)
args = parser.parse_args()


def jianying_time_parser(time_str):
    """
    hh:mm:ss.fff -> seconds
    hour or minutes can be skipped if equals to 0
    fff is the frame count, fps is 30, so fff / 30 is the milliseconds
    """
    parts = time_str.split(':')
    
    # The last part will always contain seconds and frames
    sec_frames_part = parts[-1]
    
    # Split seconds and frames
    if '.' in sec_frames_part:
        seconds_str, frames_str = sec_frames_part.split('.')
        seconds = int(seconds_str)
        frames_in_seconds = int(frames_str) / 30.0
    else:
        seconds = int(sec_frames_part)
        frames_in_seconds = 0.0
        
    total_seconds = seconds + frames_in_seconds
    
    # Calculate minutes if they exist
    if len(parts) > 1:
        minutes = int(parts[-2])
        total_seconds += minutes * 60
        
    # Calculate hours if they exist
    if len(parts) > 2:
        hours = int(parts[-3])
        total_seconds += hours * 3600
        
    return total_seconds
    
def audacity_label_parser(file_path, is_interval=False):
    """
    parse audacity label file
    """
    with open(file_path, 'r') as f:
        lines = f.readlines()
    labels = []
    for line in lines:
        parts = line.split('\t')
        if is_interval:
            labels.append((float(parts[0]), float(parts[1]), parts[2]))
        else:
            labels.append(float(parts[0]))
    return labels

def parse_glasses_marker(file_path):
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    # Create a deep copy to modify, preserving the original structure
    parsed_data = copy.deepcopy(data) 
    
    # Iterate through the nested dictionary structure
    for top_level_key, inner_dict in parsed_data.items():
        if isinstance(inner_dict, dict):
            for inner_key, time_list in inner_dict.items():
                if isinstance(time_list, list):
                    # Use a list comprehension to parse each time string in the list
                    parsed_list = [jianying_time_parser(time_str) for time_str in time_list]
                    # Replace the original list with the new list of floats
                    inner_dict[inner_key] = parsed_list
                    
    return parsed_data
    
def align_devices2glasses(glasses_marker, devices_markers: Dict[str, List[float]]):
    """
    This function:
    (1) find the start and end time of all devices' data
    (2) check if the provided alignment markers are valid
    (3) inform the experimentor of the time drift between devices and glasses
    
    return:
    list of devices' start time and end time in their own data.
    the start and end time of glasses' video is the last marker of start and the first marker of end
    """
    device_start_end_time = {}
    for device_name, markers in devices_markers.items():
        # check the length of the provided markers
        if len(markers) != len(glasses_marker['start']) + len(glasses_marker['end']):
            raise ValueError(f"The length of the provided markers for {device_name} is not valid: {len(markers)} != {len(glasses_marker['start']) + len(glasses_marker['end'])}")

        start_time_diff = np.mean(np.array(markers[0:len(glasses_marker['start'])]) - np.array(glasses_marker['start']))
        end_time_diff = np.mean(np.array(markers[len(glasses_marker['start']):]) - np.array(glasses_marker['end']))
        start_time_std = np.std(np.array(markers[0:len(glasses_marker['start'])]) - np.array(glasses_marker['start']))
        end_time_std = np.std(np.array(markers[len(glasses_marker['start']):]) - np.array(glasses_marker['end']))
        if start_time_std > 0.1 or end_time_std > 0.1:
            raise ValueError(f"The time drift between {device_name} and glasses is too large: {start_time_std} and {end_time_std}\nPlease check the markers for aligning {device_name}")
        
        print(f"开始时间：{device_name}比眼镜早{start_time_diff}秒开始录制 - {device_name} begins recording {start_time_diff} seconds earlier than glasses")
        print(f"结束时时间差为{end_time_diff}秒，说明{device_name}比眼镜的时钟快{end_time_diff - start_time_diff}秒")
        print(f"{device_name} is {end_time_diff - start_time_diff} faster than glasses through {markers[len(glasses_marker['start'])] - markers[0]} seconds of recording")
        
        device_start_end_time[device_name] = {
            "start": glasses_marker['start'][-1] + start_time_diff,
            "end": glasses_marker['end'][0] + end_time_diff
        }
      
    device_start_end_time["glasses"] = {
        "start": glasses_marker['start'][-1],
        "end": glasses_marker['end'][0]
    }
        
    return device_start_end_time
        
        
        
        
        
# 提供两种对齐方式
# 第一种是使用imu + 拍手动作把所有设备都对齐
# 第二种是使用imu + 拍手对齐戒指和眼镜，然后ppg+移动对齐手表和眼镜（因为现在手表的imu稍微有点问题）
glasses_markers = parse_glasses_marker(args.glasses_marker_path)
watch_markers = audacity_label_parser(args.watch_marker_path, is_interval=False)
device_start_end_time = align_devices2glasses(glasses_markers["watch2glasses"], {"watch2glasses": watch_markers})