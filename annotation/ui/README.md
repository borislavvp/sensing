<div align="center">
<img width="96px" height="96px" src="public/img/logo.svg" alt="Vidat logo">

# Vidat

_An in-browser video annotation tool developed by [ANU CVML](https://github.com/anucvml)._

[![Stable Release](https://img.shields.io/github/v/release/anucvml/vidat?sort=semver&label=Stable)](https://github.com/anucvml/vidat/releases)
[![Latest Release](https://img.shields.io/github/v/release/anucvml/vidat?include_prereleases&label=Latest&sort=semver)](https://github.com/anucvml/vidat/releases)
[![CD Status](https://github.com/anucvml/vidat/actions/workflows/cd.yaml/badge.svg)](https://github.com/anucvml/vidat/actions/workflows/cd.yaml)
[![Star](https://img.shields.io/github/stars/anucvml/vidat?style=social)](https://github.com/anucvml/vidat)

[![ANU Host](https://img.shields.io/badge/ANU-Host-b97d1c?style=for-the-badge)](https://users.cecs.anu.edu.au/~sgould/vidat2/)
[![ANU Demo](https://img.shields.io/badge/ANU-Demo-b97d1c?style=for-the-badge)](https://users.cecs.anu.edu.au/~sgould/vidat2/?annotation=annotation/example.json)
[![Aliyun Host](https://img.shields.io/badge/Aliyun-Host-45d3ff?style=for-the-badge)](https://vidat2.davidz.cn/)
[![Aliyun Demo](https://img.shields.io/badge/Aliyun-Demo-45d3ff?style=for-the-badge)](https://vidat2.davidz.cn/?annotation=/annotation/example.json)
[![Youtube Tutorials](https://img.shields.io/badge/Youtube-Tutorials-ff0000?style=for-the-badge)](https://www.youtube.com/playlist?list=PLD-7XrNHCcFLv938DO4yYcTrgaff9BJjN)

</div>

The aim of this project is to develop a high-quality video annotation tool for computer vision and machine learning
applications with the following desiderata:

1. Simple and efficient to use for a non-expert.
2. Supports multiple annotation types including temporal segments, object bounding boxes, semantic and instance regions,
   tracklets, and human pose (skeleton).
3. Runs in a browser without external libraries or need for server-side processing. But easy to plug-in a back-end for
   heavy "in-the-loop" processing (e.g., segments from bounding boxes or frame completion from partial labels).
4. Integrates easily with crowd-sourced annotation services (e.g., Amazon Mechanical Turk).
5. Compatible with all (most) modern browsers and operating systems including tablets.
6. Secure. Data does not need to leave the local machine (since there is no server-side processing).
7. Open-source.

## Screenshots

### Object

![Object](doc/img/object.gif)

### Region

![Region](doc/img/region.gif)

### Skeleton

![Skeleton](doc/img/skeleton.gif)

### Skeleton Type

![Skeleton Type](doc/img/skeleton-type.gif)

### Action

![Action](doc/img/action.gif)

## Usage

### Annotate local videos

Just open [Host](https://vidat2.davidz.cn) and open a local video, you are good to go!

### Annotate remote videos

You need to [deploy](#deployment) Vidat first, and then use [URL parameters](#url-parameters) to load the video into
Vidat. Please note that Vidat does **not** support online YouTube videos due
to [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS).

### Integrate with Amazon Mechanical Turk (MTurk)

1. **Prepare tasks**
   1. [Deploy](#deployment) Vidat on a server which can access to the videos and annotation (config) files.
   2. Generate URLs for each task,
      e.g. `https://example.com?annotation=task1.json&submitURL=http%3A%2F%2Fexample2.com%3Ftoken%3D123456`.
2. **Dispatch tasks on MTurk**
   1. Create a new MTurk task with survey template, replace the survey link with task link.
   2. Create a batch with generated URLs.
3. **Collect submissions**
   1. Build up an independent API backend (see `/tools/backend/` for a simple implementation) that handles submissions.

Submission API:

**Request**

```text
POST <submitURL>
content-type: application/json
<annotation>
```

**Respond**

```text
content-type: application/json
{
    type: '' // color: "primary" (default) | "secondary" | "accent" | "dark" | "positive" | "negative" | "info" | "warning"
    message: '' // notify the user (required)
    clipboard: '' // copy to user's clipboard (optional)
}
```

## Deployment

> Note that this is only necessary if you want to do development or host your own version of the tool. If you just want to label videos then you can use one of the host servers linked to above (data will remain on your local machine; it will not be sent to the host server).

1. Download our latest [release](https://github.com/anucvml/vidat/releases). Note that the `pre-release` is
   automatically generated and should **not** be used in production.
2. Unzip all files and put them behind a web server ([Nginx](http://nginx.org/), [Apache](http://httpd.apache.org/),
   etc.). Note that open `index.html` in your explorer does **not** work.
3. Open in your favourite browser.

## URL Parameters

<details>

<summary>Click to expand</summary>

> All the keys and values are **not** case-sensitive.
>
> **Note** if you are using an external URL for `annotation`, `video`, `config` or `submitURL`,
> please make sure you are following [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS).
> And they need to be [URL encoded](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/encodeURI) if there is any special characters.

### `annotation`

**Default** `null`

**Example** `/annotation/exmaple.json`, `http://exmaple/static/annotation/exmaple.json`

Path to the annotation file. Vidat will load the video, annotation and configurations from this file. This parameter has
higher priority than `video`, `config`, `defaultFPS` and `defaultFPK`. Please refer
to [File Formats - Annotation](#file-formats) for format details.

### `video`

**Default** `null`

**Example** `/video/exmaple.mp4`, `http://exmaple/static/video/exmaple.json`

Path to the video file. Please refer to [`decoder`](#decoder) for more information.

### `config`

**Default** `null`

**Example** `/config/exmaple.json`, `http://exmaple/static/config/exmaple.json`

Path to the video file. Please refer to [File Formats - Config](#file-formats) for format details.

### `mode`

**Default** `null`

**Example** `object` | `region` | `skeleton`

Specify current mode for Vidat.

### `zoom`

**Default** `false`

**Example** `true` | `false`

Whether toggle zoom on.

### `sensitivity`

**Default** `hasTouch ? 10 : 5`

**Example** `Integer >= 1`

When detecting points / edges, the number of pixel(s) between you mouse and the annotation.

### `defaultFPS`

**Default** `10`

**Example** `1 <= Integer <= 60`

The default frame per second used when extracting frames from the given video.

### `defaultFPK`

**Default** `50`

**Example** `Integer >= 1`

The default frame per keyframe used when generating keyframes.

### `decoder`

**Default** `auto`

**Example** `auto` | `v1` | `v2`

The video decoder used for frame extracting.

`v1` uses `<canvas>` as a video decoder,
by [`pause` - `draw` - `play` - `wait for timeupdate` strategy](https://stackoverflow.com/revisions/32708998/5). It is
the most reliable and compatible methods for most cases. But it is slow and computational inefficient.

`v2` uses [`WebCodecs.VideoDecoder`](https://developer.mozilla.org/en-US/docs/Web/API/VideoDecoder), it takes the
advantages of native video decoder built inside the browser. It is way faster than `v1` but lack of support from old
browsers.

`auto` Vidat will determine which one to use for you.

See [VideoLoader Wiki](https://github.com/anucvml/vidat/wiki/VideoLoader) for details.

### `showObjects`

**Default** `true`

**Example** `true` | `false`

Whether to show `object` mode related components.

### `showRegions`

**Default** `true`

**Example** `true` | `false`

Whether to show `region` mode related components.

### `showSkeletons`

**Default** `true`

**Example** `true` | `false`

Whether to show `skeleton` mode related components.

### `showActions`

**Default** `true`

**Example** `true` | `false`

Whether to show `action` related components.

### `muted`

**Default** `true`

**Example** `true` | `false`

Whether to mute the video when playing.

### `grayscale`

**Default** `false`

**Example** `true` | `false`

Whether to grayscale the video.

### `showPopup`

**Default** `true`

**Example** `true` | `false`

Whether to show quick popup when finishing annotating an object/region/skeleton.

### `submitURL`

**Default** `null`

**Example** `submitURL=http%3A%2F%2Fexample.com%3Ftoken%3D123456`

URL used for submitting annotation.

### Examples

```
http://example.com?showObjects=false&showRegions=false&showSkeletons=false
```

This will show action only.

```
http://example.com?mode=skeleton&showPopup=false
```

This will set the current mode to skeleton and disable popup window.

```
http://example.com/index.html?submitURL=http%3A%2F%2Fexample.com%3Ftoken%3D123456
```

There will be a button shown in the side menu which will `POST` the annotation file to
`http://example.com?token=123456`.

</details>

## File Formats

<details>

<summary><strong>Config</strong></summary>

```json
{
  "objectLabelData": [
    {
      "id": 0,
      "name": "default",
      "color": "<color>"
    }
  ],
  "actionLabelData": [
    {
      "id": 0,
      "name": "default",
      "color": "<color>",
      "objects": [0]
    }
  ],
  "skeletonTypeData": [
    {
      "id": 0,
      "name": "default",
      "description": "",
      "color": "<color>",
      "pointList": [
        {
          "id": 0,
          "name": "point 1",
          "x": -10,
          "y": 0
        },
        {
          "id": 0,
          "name": "point 2",
          "x": 10,
          "y": 0
        }
      ],
      "edgeList": [
        {
          "id": 0,
          "from": 0,
          "to": 1
        }
      ]
    }
  ]
}
```

See [`public/config/example.json`](public/config/example.json) for am example.

</details>

<details>

<summary><strong>Annotation</strong></summary>

```json
{
  "version": "2.0.0",
  "annotation": {
    "video": {
      "src": "<path to video>",
      "fps": "fps",
      "frames": 0,
      "duration": 0,
      "height": 0,
      "width": 0
    },
    "keyframeList": [0],
    "objectAnnotationListMap": {
      "0": [
        {
          "instance": 0,
          "score": 0,
          "labelId": 0,
          "color": "<color>",
          "x": 0,
          "y": 0,
          "width": 0,
          "height": 0
        }
      ]
    },
    "regionAnnotationListMap": {
      "0": [
        {
          "instance": 0,
          "score": 0,
          "labelId": 0,
          "color": "<color>",
          "pointList": [
            {
              "x": 0,
              "y": 0
            },
            {
              "x": 0,
              "y": 0
            },
            {
              "x": 0,
              "y": 0
            }
          ]
        }
      ]
    },
    "skeletonAnnotationListMap": {
      "0": [
        {
          "instance": 0,
          "score": 0,
          "centerX": 0,
          "centerY": 0,
          "typeId": 0,
          "color": "<color>",
          "_ratio": 1,
          "pointList": [
            {
              "id": -1,
              "name": "center",
              "x": 0,
              "y": 0
            },
            {
              "id": 0,
              "name": "point 1",
              "x": -10,
              "y": 0
            },
            {
              "id": 1,
              "name": "point 2",
              "x": 10,
              "y": 0
            }
          ]
        }
      ]
    },
    "actionAnnotationList": [
      {
        "start": 0,
        "end": 0,
        "action": 0,
        "object": 0,
        "color": "<color>",
        "description": ""
      }
    ]
  },
  "config": "<config>"
}
```

See [`public/annotation/example.json`](public/annotation/example.json) for am example.

</details>

## Development

See [Wiki](https://github.com/anucvml/vidat/wiki#further-development) for details.

## Design

See [Design Wiki](https://github.com/anucvml/vidat/wiki/Design) for details.

## Citing

If you use Vidat for your research and wish to reference it, please use the following BibTex entry:

```
@misc{zhang2020vidat,
  author =       {Jiahao Zhang and Stephen Gould and Itzik Ben-Shabat},
  title =        {Vidat---{ANU} {CVML} Video Annotation Tool},
  howpublished = {\url{https://github.com/anucvml/vidat}},
  year =         {2020}
}
```

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=anucvml/vidat&type=Date)](https://star-history.com/#anucvml/vidat&Date)


## Retest（第一轮重标）

选择任务后点击 **Retest Upload · 重标导入**，上传原文件，再打开对应的原视频。
旧答案会清空；再次导入会开始新一轮重标，请先保存当前结果。

- **1.1**：上传含 `recorded` 的原标注。保留事件、拍照／录像提示和原时间；重填原因、目标及其他字段。
- **1.2**：上传原情绪标注数组。固定时间和原情绪条数，各行类别、强度、描述留空。
- **2.1**：上传原 VQA 导出（`start`、`end`、`text`、`expected response`）。重填问题；按原条目提示是否需要重填 expected response、重画 bbox（原来未填则不要求）。旧答案和框不展示，原事件不可删除或重新切段。界面只显示重填提示，完成状态根据必填内容自动计算，不需要手动选择。
- **2.2.1 / PTJ**：上传原 forbidden segments，固定区间，只重填理由。
- **2.2.2**：优先上传当时的原始 `recommendations` 文件（`proactive_recommendations`）。也支持带 ID 且候选完整的新版导出。缺失候选或 ID 的旧 accepted 导出会拒绝导入，不能重新生成候选。原选择、修改内容、accepted 时间和对象不会恢复。可再点击“导入旧接受数量”上传原 accepted 标注；按时间窗口匹配，只显示上次接受数量与本次已选数量，不限制本次数量，也不清空当前选择。导出会记录数量提示的来源和数值。每个场景应标记完成状态；检查后零接受与尚未检查分开记录，零接受也能保存。
- **3.1**：点击“开始口述 Retest”，填写组织者提供的原任务提示，用原录音工具录制并单独保存新音频。页面记录新录音文件名、状态和补测信息；不导入旧回忆、不录音、不上传音频。
- **3.2**：上传原 memory 导出。保留 short-term、long-term events/audio/objects 的条目身份及时间，重填原 metadata 字段，评分不预填。此轮为 `metadata_only`，不重画框、也不导出旧 bbox；对象条目通过原时间位置定位。

在事件／场景上标记“已完成”“记不清”或“无法判断”，可填写备注。
剩余任务页面的 **Save Retest** 与侧栏保存入口使用同一导出逻辑，默认文件名带 `_retest`。
保存包含来源 ID／路径、补测信息及完成状态；未填写的分数保持 `null`。
这是一轮重标结果，不是恢复旧标注的入口。先保存并提交，再按 protocol 进行第二轮核验。

回归检查：在仓库根目录运行 `node --test vidat/tests/*.test.mjs`；在 `vidat` 目录运行 `npm run build`。
