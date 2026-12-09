## Task3.1 标注信息&数据格式

### 功能
1. **大时间段**：按场景转变划分大时间段（Scenes）
2. **小时间段**：在每个大时间段内切割并编辑 vivid_details，含 template 中的事件信息

### 输出格式
```json
{
  "scenes": [
    {
      "scene_id": 1,
      "start_time": 0,
      "end_time": 120,
      "location": "地点",
      "participants": ["参与者"],
      "main_activities": "主要活动",
      "key_objects": [
        { "label": "关键物品名称", "bbox": [x1, y1, x2, y2], "frame": 帧号 }
      ],
      "vague_events": "模糊的地方",
      "why_cannot_remember": "为什么想不起来了",
      "emotion": "情绪",
      "vivid_details": [
        {
          "vivid_id": 1,
          "start_time": 12.5,
          "end_time": 25.8,
          "vivid_detail": "生动的细节",
          "is_correct": true
        }
      ]
    }
  ]
}
```

- **key_objects**：在视频画布上框选关键物品，每项含 `label`（标签）、`bbox`（[x1,y1,x2,y2] 像素坐标）、`frame`（帧号）
- **vivid_details[].is_correct**：判断该生动细节是否正确，`true`=正确 / `false`=错误 / `null`=未判断


