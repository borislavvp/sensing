## Task3.2 标注信息&数据格式
框选关键信息
截取事件片段
语义解释：为什么重要/需要记住

记忆类型：任务提醒（appointment/schedule）、收获（经验/教训）、knowledge(e.g. fun facts,interesting sayings)、possibly useful info(e.g. a new restaurant might want to try/a beautiful dress a stranger weared)、永久珍存的回忆、自定义（用户自己输入）


对象角色：购买的商品/重要人物/打卡地点->什么对象值的学习
对象类别：人/物/地点
重要性：主观评分1-5

分成两个大板块：短时vs长时记忆
两个板块彼此独立，短时记忆模块根据上传的transcript完成对特定时间段的标注
```
[
  {
     "short_term_memory": [
    {
      "memory_unit_id": "stm_1762308000001",
      "start_time": 30,
      "end_time": 130.6,
      "memory_reason": "happy moment",
      "memory_type": ["emotional_moment"],
      "importance_score":3,
      <!-- usage_time为该记忆信息被使用的时间 -->
      "usage_time": {
        "start_time": 45,
        "end_time": 60
      },

      "event_context":  "feed duck",

      <!-- audio_flag字段为是否需要记忆音频信息，需要置1，不需要置0 -->
      "audio_flag": 1,                                
      

      "object": {
        "object_id": "obj_1762307158549_0",
        "role": "important item",
        "bbox": [
          338.6122448979592,
          292.7603305785124,
          397.29446064139944,
          348.297520661157
        ],
        "frame": 1697,
        "time": 169.7
      },

      "timestamp_created": "2025-11-05T01:38:16.166Z"
    }
  ]
    "long_term_memory": [
      {
        "events": [
          {
            "event_id": 1762306696166,
            "start_time": 30,
            "end_time": 130.6,
            "event_context": "feed duck",
            "memory_reason": "happy moment",
            "memory_type": ["emotional_moment"],
            "importance_score": 3,
            "timestamp_created": "2025-11-05T01:38:16.166Z"
          }
        ],
        "audio_info": [
          {
            "start_time": 45,
            "end_time": 60,
            "memory_reason": "happy moment",
            "memory_type": ["emotional_moment"],
            "importance_score": 3,
            "timestamp_created": "2025-11-05T01:38:16.166Z"
          }
        ],
        "objects": [
          {
            "object_id": "obj_1762307158549_0",
            "role": "important item",
            "memory_reason": "happy moment",
            "memory_type": ["emotional_moment"],
            "importance_score": 3,
            "bbox": [
              338.6122448979592,
              292.7603305785124,
              397.29446064139944,
              348.297520661157
            ],
            "frame": 1697,
            "time": 169.7,
            "timestamp_created": "2025-11-05T01:45:58.549Z"
          },
          {
            "object_id": "obj_1762307231130_0",
            "role": "cute animal",
            "memory_reason": "happy moment",
            "memory_type": ["emotional_moment"],
            "importance_score": 3,
            "bbox": [
              18.239067055393587,
              418.9090909090909,
              357.64431486880466,
              636.297520661157
            ],
            "frame": 2057,
            "time": 205.7,
            "timestamp_created": "2025-11-05T01:47:11.130Z"
          }
        ]
      }
    ]
  }
]
```