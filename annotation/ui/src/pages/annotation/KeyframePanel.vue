<template>
  <div
    class="row justify-between items-center q-pt-lg"
    :class="{ 'q-pb-lg q-px-lg': $q.screen.lt.md }"
  >
    <div>
      <q-btn-group flat>
        <!-- 新增：添加和删除按钮 -->
        <q-btn
          v-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1'"
          outline
          icon="add"
          color="positive"
          @click="handleAddForbiddenSegment"
          v-show="mainStore.retestSession?.task !== '2.2.1'"
          :disable="!annotationStore.video.frames"
        >
          <q-tooltip>Add forbidden segment (A)</q-tooltip>
        </q-btn>
        <q-btn
          outline
          :icon="isPaused ? 'play_arrow' : 'pause'"
          @click="handlePlayPause"
          :disable="!annotationStore.video.frames"
        >
          <q-tooltip>{{ isPaused ? 'play (p)' : 'pause (p)' }}</q-tooltip>
        </q-btn>
        <q-btn
          outline
          icon="stop"
          :disabled="!showVideoPlayer"
          @click="handleStop"
        >
          <q-tooltip v-if="showVideoPlayer">stop</q-tooltip>
        </q-btn>
        <q-btn
          outline
          :icon="showEdit ? 'done' : 'edit'"
          @click="showEdit = !showEdit"
          :disable="!annotationStore.video.frames"
        >
          <q-tooltip>{{ showEdit ? 'done' : 'edit' }}</q-tooltip>
        </q-btn>
      </q-btn-group>
      <q-select
        v-if="!$q.screen.lt.md"
        class="q-my-md"
        label="Playback Rate"
        outlined
        dense
        options-dense
        emit-value
        map-options
        :disable="!isStopped"
        v-model="annotationStore.videoPlaybackRate"
        :options="videoPlaybackRateOptions"
      />
    </div>
    <q-select
      v-if="$q.screen.lt.md"
      class="q-my-md"
      style="width: 162px"
      label="Playback Rate"
      outlined
      dense
      options-dense
      emit-value
      map-options
      :disable="!isStopped"
      v-model="annotationStore.videoPlaybackRate"
      :options="videoPlaybackRateOptions"
    />
    <div
      class="col-grow"
      :class="[{ 'col-12': $q.screen.lt.md, 'q-px-lg': !$q.screen.lt.md }]"
      :style="{ order: !$q.screen.lt.md ? 0 : -1 }"
    >
      <!-- 第一行：视频进度条 -->
      <div class="timeline-wrapper">
        <!-- 固定显示当前时间，始终可见 -->
        <div
          v-if="annotationStore.video.frames"
          class="timeline-time-display text-caption q-mb-xs"
        >
          <span class="q-mr-md">
            L: {{ currentFrameRange.min }} | {{ utils.toFixed2(utils.index2time(currentFrameRange.min)) }} s
          </span>
          <span>
            R: {{ currentFrameRange.max }} | {{ utils.toFixed2(utils.index2time(currentFrameRange.max)) }} s
          </span>
        </div>
        <div class="timeline-scroll" :class="{ 'enable-scroll': scrollScale > 1 }">
          <div class="timeline-inner" :style="timelineInnerStyle">
          <q-range
            class="custom-range"
            :class="{ 'hide-right-marker': currentFocus === 'left', 'hide-left-marker': currentFocus === 'right' }"
            :style="rangeStyle"
            label-always
            drag-range
            snap
            track-size="8px"
            :min="rangeMin"
            :max="rangeMax"
            :step="1"
            left-label-text-color="white"
            right-label-text-color="white"
            left-label-color="primary"
            right-label-color="primary"
            :left-label-value="
              'L: ' + currentFrameRange.min + ' | ' + utils.toFixed2(utils.index2time(currentFrameRange.min)) + ' s'
            "
            :right-label-value="
              'R: ' + currentFrameRange.max + ' | ' + utils.toFixed2(utils.index2time(currentFrameRange.max)) + ' s'
            "
            :model-value="currentFrameRange"
            @update:model-value="handleInput"
            :disable="!annotationStore.video.frames"
          />
          <ActionIndicator
            v-if="preferenceStore.actions && mainStore.selectedTask !== 'Task 2.1 VQA' && mainStore.selectedTask !== 'Task 1.1 moment prediction' && mainStore.selectedTask !== 'Task 1.2 emotion' && mainStore.selectedTask !== 'Task 2.2 request recommendation' && mainStore.selectedTask !== 'Task 3.1 memory annotation' && mainStore.selectedTask !== 'Task 3.2 memory agent'"
            style="margin-top: -10px"
          />
          <Task31Indicator
            v-if="mainStore.selectedTask === 'Task 3.1 memory annotation'"
            style="margin-top: -10px"
          />
          <VQAIndicator
            v-if="mainStore.selectedTask === 'Task 2.1 VQA'"
            style="margin-top: -10px"
          />

          <CommandIndicator
            v-if="mainStore.selectedTask === 'Task 1.1 moment prediction'"
            style="margin-top: -10px"
          />
          <SegmentIndicatorTask12
            v-if="mainStore.selectedTask === 'Task 1.2 emotion'"
            style="margin-top: -10px"
          />
          <ForbiddenSegmentIndicator
            v-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1'"
            style="margin-top: -10px"
          />

          <AcceptedRecommendationIndicator
            v-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2'"
            style="margin-top: -10px"
          />
          <SceneSegmentIndicator
            v-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2'"
            style="margin-top: 10px"
          />
        </div>
        </div>
      </div>
    </div>
    <q-btn-group flat>
      <q-btn
        outline
        icon="keyboard_arrow_left"
        @click="handlePreviousKeyframe"
        :disable="!annotationStore.video.frames"
      >
        <q-tooltip>previous keyframe (&lt)</q-tooltip>
      </q-btn>
      <q-btn
        outline
        icon="gps_fixed"
        @click="handleNearestKeyframe"
        :disable="!annotationStore.video.frames"
      >
        <q-tooltip>locate nearest keyframe</q-tooltip>
      </q-btn>
      <q-btn
        outline
        icon="keyboard_arrow_right"
        @click="handleNextKeyframe"
        :disable="!annotationStore.video.frames"
      >
        <q-tooltip>next keyframe (&gt)</q-tooltip>
      </q-btn>
    </q-btn-group>
  </div>
  <KeyframeTable v-if="showEdit" />
</template>



<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import { frameIndicator } from '~/hooks/frameIndicator.js'
import utils from '~/libs/utils.js'
import ActionIndicator from '~/pages/annotation/components/ActionIndicator.vue'
import KeyframeTable from '~/pages/annotation/components/KeyframeTable.vue'
import SegmentIndicatorTask12 from '~/pages/annotation/components/SegmentIndicatorTask12.vue'
import VQAIndicator from '~/pages/annotation/components/VQAIndicator.vue'
import CommandIndicator from '~/pages/annotation/components/CommandIndicator.vue'
import ForbiddenSegmentIndicator from '~/pages/annotation/components/ForbiddenSegmentIndicator.vue'
import AcceptedRecommendationIndicator from '~/pages/annotation/components/AcceptedRecommendationIndicator.vue'
import { useAnnotationStore } from '~/store/annotation.js'
import { usePreferenceStore } from '~/store/preference.js'
import { useMainStore } from '~/store/index.js'
import SceneSegmentIndicator from '~/pages/annotation/components/SceneSegmentIndicator.vue'
import Task31Indicator from '~/pages/annotation/components/Task31Indicator.vue'

const annotationStore = useAnnotationStore()
const preferenceStore = usePreferenceStore()
const mainStore = useMainStore()

// left buttons
const isPaused = ref(true)
const isStopped = ref(true)
const showVideoPlayer = ref(false)
const showEdit = ref(false)
let videoPlayTimeout
let videoPlayInterval
let lastLeftCurrentFrame

const play = () => {
  const videoPlayer = document.getElementById('video-player')
  isPaused.value = false
  isStopped.value = false
  videoPlayer.playbackRate = annotationStore.videoPlaybackRate
  videoPlayer.play()
  const duration =
    ((utils.index2time(annotationStore.rightCurrentFrame) - videoPlayer.currentTime) * 1000) / videoPlayer.playbackRate
  videoPlayTimeout = setTimeout(() => {
    handleStop()
  }, duration)
  videoPlayInterval = setInterval(
    () => {
      moveLeftFrame(1)
    },
    1000 / annotationStore.video.fps / videoPlayer.playbackRate
  )
}
const pause = () => {
  clearTimeout(videoPlayTimeout)
  clearInterval(videoPlayInterval)
  isPaused.value = true
  const videoPlayer = document.getElementById('video-player')
  videoPlayer.pause()
}
const stop = () => {
  const videoPlayer = document.getElementById('video-player')
  videoPlayer.style.display = 'none'
  videoPlayer.pause()
  videoPlayer.currentTime = utils.index2time(lastLeftCurrentFrame)
  showVideoPlayer.value = false
  isPaused.value = true
  isStopped.value = true
  clearTimeout(videoPlayTimeout)
  clearInterval(videoPlayInterval)
}
const handlePlayPause = () => {
  const videoPlayer = document.getElementById('video-player')
  if (!showVideoPlayer.value) {
    showVideoPlayer.value = true
    lastLeftCurrentFrame = annotationStore.leftCurrentFrame
    videoPlayer.style.display = 'block'
    videoPlayer.currentTime = utils.index2time(annotationStore.leftCurrentFrame)
    play()
  } else {
    if (isPaused.value) {
      play()
    } else {
      pause()
    }
  }
}
const handleStop = () => {
  stop()
  annotationStore.leftCurrentFrame = lastLeftCurrentFrame
}

// 新增：添加禁止片段处理函数
const handleAddForbiddenSegment = () => {
  if (mainStore.retestSession?.task === '2.2.1') return
  const startTime = utils.index2time(annotationStore.leftCurrentFrame)
  const endTime = utils.index2time(annotationStore.rightCurrentFrame)
  
  if (startTime >= endTime) {
    utils.notify('Invalid time range: start time must be less than end time', 'negative')
    return
  }

  // 检查是否与现有片段重叠
  const isOverlapping = mainStore.forbiddenSegments.some(segment => 
    (startTime < segment.end_time && endTime > segment.start_time)
  )

  if (isOverlapping) {
    utils.notify('This segment overlaps with existing forbidden segments', 'warning')
    return
  }

  // 弹出对话框让用户输入理由
  utils.prompt('Add Forbidden Segment', 'Please enter the reason for forbidding this segment:', '').onOk((reason) => {
    if (!reason || reason.trim() === '') {
      utils.notify('Reason is required', 'negative')
      return
    }

    const newSegment = {
      id: Date.now(), // 使用时间戳作为唯一ID
      start_time: startTime,
      end_time: endTime,
      text: reason.trim()
    }

    // 添加到列表并排序
    mainStore.forbiddenSegments.push(newSegment)
    mainStore.forbiddenSegments.sort((a, b) => a.start_time - b.start_time)
    
    utils.notify('Forbidden segment added successfully', 'positive')
  })
}

// options
const videoPlaybackRateOptions = [
  {
    label: '0.5x',
    value: 0.5
  },
  {
    label: '0.75x',
    value: 0.75
  },
  {
    label: '1.0x',
    value: 1.0
  },
  {
    label: '1.25x',
    value: 1.25
  },
  {
    label: '1.5x',
    value: 1.5
  },
  {
    label: '2.0x',
    value: 2.0
  }
]

// right buttons
const nearestKeyframe = (currentFrame) => {
  let min = annotationStore.video.frames
  let nearestKeyframe = currentFrame
  for (let i = 0; i < annotationStore.keyframeList.length; i++) {
    let distance = Math.abs(currentFrame - annotationStore.keyframeList[i])
    if (distance < min) {
      min = distance
      nearestKeyframe = annotationStore.keyframeList[i]
    }
  }
  return nearestKeyframe
}
const handlePreviousKeyframe = () => {
  // base on right most one
  const leftCurrentKeyFrame = nearestKeyframe(annotationStore.leftCurrentFrame)
  const rightCurrentKeyFrame = nearestKeyframe(annotationStore.rightCurrentFrame)
  const leftCurrentKeyFrameIndex = annotationStore.keyframeList.indexOf(leftCurrentKeyFrame)
  const rightCurrentKeyFrameIndex = annotationStore.keyframeList.indexOf(rightCurrentKeyFrame)
  if (leftCurrentKeyFrameIndex <= 0 || rightCurrentKeyFrameIndex <= 0) {
    annotationStore.leftCurrentFrame = 0
    annotationStore.rightCurrentFrame = annotationStore.keyframeList[1] || 0
  } else if (leftCurrentKeyFrameIndex === rightCurrentKeyFrameIndex) {
    annotationStore.leftCurrentFrame = annotationStore.keyframeList[rightCurrentKeyFrameIndex - 1]
    annotationStore.rightCurrentFrame = rightCurrentKeyframe
  } else if (leftCurrentKeyFrameIndex < rightCurrentKeyFrameIndex) {
    if (rightCurrentKeyFrameIndex - 2 < 0) {
      annotationStore.leftCurrentFrame = 0
      annotationStore.rightCurrentFrame = annotationStore.keyframeList[1] || 0
    } else {
      annotationStore.leftCurrentFrame = annotationStore.keyframeList[rightCurrentKeyFrameIndex - 2]
      annotationStore.rightCurrentFrame = annotationStore.keyframeList[rightCurrentKeyFrameIndex - 1]
    }
  } else {
    annotationStore.leftCurrentFrame = rightCurrentKeyframe
    annotationStore.rightCurrentFrame = leftCurrentKeyframe
  }
}
const handleNearestKeyframe = () => {
  const leftCurrentKeyFrame = nearestKeyframe(annotationStore.leftCurrentFrame)
  const rightCurrentKeyFrame = nearestKeyframe(annotationStore.rightCurrentFrame)
  const leftCurrentKeyFrameIndex = annotationStore.keyframeList.indexOf(leftCurrentKeyFrame)
  const rightCurrentKeyFrameIndex = annotationStore.keyframeList.indexOf(rightCurrentKeyFrame)
  if (rightCurrentKeyFrameIndex - leftCurrentKeyFrameIndex === 1) {
    annotationStore.leftCurrentFrame = leftCurrentKeyFrame
    annotationStore.rightCurrentFrame = rightCurrentKeyFrame
  } else {
    annotationStore.leftCurrentFrame = leftCurrentKeyFrame
    annotationStore.rightCurrentFrame =
      annotationStore.keyframeList[leftCurrentKeyFrameIndex + 1] || leftCurrentKeyFrame
  }
}
const handleNextKeyframe = () => {
  // base on left most one
  const leftCurrentKeyFrame = nearestKeyframe(annotationStore.leftCurrentFrame)
  const rightCurrentKeyFrame = nearestKeyframe(annotationStore.rightCurrentFrame)
  const leftCurrentKeyFrameIndex = annotationStore.keyframeList.indexOf(leftCurrentKeyFrame)
  const rightCurrentKeyFrameIndex = annotationStore.keyframeList.indexOf(rightCurrentKeyFrame)
  const lastIndex = annotationStore.keyframeList.length - 1
  if (leftCurrentKeyFrameIndex >= lastIndex || rightCurrentKeyFrameIndex >= lastIndex) {
    annotationStore.leftCurrentFrame =
      lastIndex - 1 >= 0 ? annotationStore.keyframeList[lastIndex - 1] : annotationStore.keyframeList[lastIndex]
    annotationStore.rightCurrentFrame = annotationStore.keyframeList[lastIndex]
  } else if (leftCurrentKeyFrameIndex === rightCurrentKeyFrameIndex) {
    annotationStore.leftCurrentFrame = leftCurrentKeyFrame
    annotationStore.rightCurrentFrame = annotationStore.keyframeList[leftCurrentKeyFrameIndex + 1]
  } else if (leftCurrentKeyFrameIndex < rightCurrentKeyFrameIndex) {
    if (leftCurrentKeyFrameIndex + 2 > lastIndex) {
      annotationStore.leftCurrentFrame =
        lastIndex - 1 >= 0 ? annotationStore.keyframeList[lastIndex - 1] : annotationStore.keyframeList[lastIndex]
      annotationStore.rightCurrentFrame = annotationStore.keyframeList[lastIndex]
    } else {
      annotationStore.leftCurrentFrame = annotationStore.keyframeList[leftCurrentKeyFrameIndex + 1]
      annotationStore.rightCurrentFrame = annotationStore.keyframeList[leftCurrentKeyFrameIndex + 2]
    }
  } else {
    annotationStore.leftCurrentFrame = leftCurrentKeyFrame
    annotationStore.rightCurrentFrame = annotationStore.keyframeList[leftCurrentKeyFrameIndex + 1]
  }
}

// key bindings
const moveLeftFrame = (delta) => {
  const newFrame = annotationStore.leftCurrentFrame + delta
  
  if (newFrame >= 0 && newFrame <= annotationStore.video.frames) {
    if (newFrame > annotationStore.rightCurrentFrame) {
      annotationStore.leftCurrentFrame = annotationStore.rightCurrentFrame
      annotationStore.rightCurrentFrame = newFrame
      currentFocus.value = 'right'
    } else {
      annotationStore.leftCurrentFrame = newFrame
    }
  }
}

const moveRightFrame = (delta) => {
  const newFrame = annotationStore.rightCurrentFrame + delta
  
  if (newFrame >= 0 && newFrame <= annotationStore.video.frames) {
    if (newFrame < annotationStore.leftCurrentFrame) {
      annotationStore.rightCurrentFrame = annotationStore.leftCurrentFrame
      annotationStore.leftCurrentFrame = newFrame
      currentFocus.value = 'left'
    } else {
      annotationStore.rightCurrentFrame = newFrame
    }
  }
}

const moveRange = (interval) => {
  if (interval < 0) {
    if (Math.min(annotationStore.leftCurrentFrame, annotationStore.rightCurrentFrame) + interval >= 0) {
      annotationStore.leftCurrentFrame += interval
      annotationStore.rightCurrentFrame += interval
    }
  } else {
    if (
      Math.max(annotationStore.leftCurrentFrame, annotationStore.rightCurrentFrame) + interval <=
      annotationStore.video.frames
    ) {
      annotationStore.leftCurrentFrame += interval
      annotationStore.rightCurrentFrame += interval
    }
  }
}

const handleKeyup = (event) => {
  event.stopPropagation()
  if (event.target.nodeName.toLowerCase() === 'input' || event.target.nodeName.toLowerCase() === 'textarea' || event.target.tabIndex === 0) {
    return false
  }
  if (event.code === 'KeyP') {
    handlePlayPause()
  }
  // 新增：A 键添加禁止片段
  if (event.code === 'KeyA' && mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1') {
    handleAddForbiddenSegment()
  }
}
const currentFocus = ref('range') // 'left', 'right', 'range'
const handleInput = (value) => {
  if (currentFrameRange.value.min !== value.min && currentFrameRange.value.max !== value.max) {
    currentFocus.value = 'range'
  } else if (currentFrameRange.value.min !== value.min) {
    currentFocus.value = 'left'
  } else {
    currentFocus.value = 'right'
  }
  currentFrameRange.value = value
}
const handleKeydown = (event) => {
  event.stopPropagation()
  if (showVideoPlayer.value) {
    return
  }
  if (event.target.nodeName.toLowerCase() === 'input' || event.target.nodeName.toLowerCase() === 'textarea' || event.target.tabIndex === 0) {
    return false
  }
  if (event.code === 'ArrowLeft' || event.code === 'KeyA') {
    event.preventDefault()
    const delta = -1
    if (currentFocus.value === 'range') {
      moveRange(delta)
    } else if (currentFocus.value === 'left') {
      moveLeftFrame(delta)
    } else if (currentFocus.value === 'right') {
      moveRightFrame(delta)
    }
  } else if (event.code === 'ArrowRight' || event.code === 'KeyD') {
    event.preventDefault()
    const delta = 1
    if (currentFocus.value === 'range') {
      moveRange(delta)
    } else if (currentFocus.value === 'left') {
      moveLeftFrame(delta)
    } else if (currentFocus.value === 'right') {
      moveRightFrame(delta)
    }
  } else if (event.code === 'ArrowUp' || event.code === 'KeyW') {
    event.preventDefault()
    if (currentFocus.value === 'left') return
    currentFocus.value = {
      range: 'left',
      right: 'range'
    }[currentFocus.value]
  } else if (event.code === 'ArrowDown' || event.code === 'KeyS') {
    event.preventDefault()
    if (currentFocus.value === 'right') return
    currentFocus.value = {
      left: 'range',
      range: 'right'
    }[currentFocus.value]
  } else if (event.code === 'PageUp') {
    event.preventDefault()
    const delta = Math.round(-0.1 * annotationStore.video.frames)
    if (currentFocus.value === 'range') {
      moveRange(delta)
    } else if (currentFocus.value === 'left') {
      moveLeftFrame(delta)
    } else if (currentFocus.value === 'right') {
      moveRightFrame(delta)
    }
  } else if (event.code === 'PageDown') {
    event.preventDefault()
    const delta = Math.round(0.1 * annotationStore.video.frames)
    if (currentFocus.value === 'range') {
      moveRange(delta)
    } else if (currentFocus.value === 'left') {
      moveLeftFrame(delta)
    } else if (currentFocus.value === 'right') {
      moveRightFrame(delta)
    }
  } else if (event.code === 'Comma') {
    event.preventDefault()
    handlePreviousKeyframe()
  } else if (event.code === 'Period') {
    event.preventDefault()
    handleNextKeyframe()
  }
}
onMounted(() => {
  window.addEventListener('keyup', handleKeyup, true)
  window.addEventListener('keydown', handleKeydown, true)
})
onUnmounted(() => {
  window.removeEventListener('keyup', handleKeyup, true)
  window.removeEventListener('keydown', handleKeydown, true)
})

// middle range
const currentFrameRange = computed({
  get: () => {
    return {
      min: annotationStore.leftCurrentFrame,
      max: annotationStore.rightCurrentFrame
    }
  },
  set: (value) => {
    if (showVideoPlayer.value) {
      stop()
    }
    annotationStore.leftCurrentFrame = value.min
    annotationStore.rightCurrentFrame = value.max
  }
})
const { rangeStyle } = frameIndicator()

// Dynamic min/max for range slider - 对于 Task 2.2.2 的时间设置，不使用场景范围限制
const rangeMin = computed(() => {
  // 对于 Task 2.2.2 的时间设置，不使用场景范围限制
  return 0
})

const rangeMax = computed(() => {
  return annotationStore.video.frames - 1
})

// timeline scroll scale: >30min 时扩大内部宽度并允许横向滚动
const durationSeconds = computed(() => {
  if (!annotationStore.video.frames || !annotationStore.video.fps) return 0
  return annotationStore.video.frames / annotationStore.video.fps
})
const scrollScale = computed(() => {
  const THIRTY_MIN = 30 * 60
  const dur = durationSeconds.value
  if (!dur) return 1
  return Math.max(1, dur / THIRTY_MIN)
})

// compensate width for left/right label paddings when scrolling enabled
const EXTRA_PADDING_PX = 60
const timelineInnerStyle = computed(() => {
  if (scrollScale.value > 1) {
    return { width: `calc(${scrollScale.value * 100}% + ${EXTRA_PADDING_PX * 2}px)` }
  }
  return {}
})
</script>

<style>
.custom-range .q-slider__track-container--h {
  height: var(--marker-height);
  background-image: var(--marker-bg-image);
  background-position: var(--marker-bg-position);
  background-size: var(--marker-bg-size);
  background-repeat: no-repeat;
  background-blend-mode: multiply;
}

.hide-left-marker .q-slider__thumb:nth-child(3) .q-slider__pin {
  display: none;
}

.hide-right-marker .q-slider__thumb:last-child .q-slider__pin {
  display: none;
}

.q-slider__thumb:nth-child(3) .q-slider__text-container {
  transform: translateX(-41%) !important;
}

.q-slider__thumb:last-child .q-slider__text-container {
  transform: translateX(41%) !important;
}

/* Ensure time labels stay visible above indicators */
.custom-range .q-slider__thumb .q-slider__text-container {
  z-index: 2;
  position: relative;
}

/* timeline horizontal scroll container - only affects progress lines */
.timeline-scroll {
  width: 100%;
  overflow-x: hidden;
}
.timeline-scroll.enable-scroll {
  overflow-x: auto;
  overflow-y: hidden;
  /* reserve space for q-range labels so they are not clipped */
  padding-top: 22px;
  padding-left: 60px;
  padding-right: 60px;
}
.timeline-inner {
  min-width: 100%;
}

.timeline-wrapper {
  width: 100%;
}

.timeline-time-display {
  color: rgba(0, 0, 0, 0.87);
  font-weight: 500;
  min-height: 20px;
  flex-shrink: 0;
}
.body--dark .timeline-time-display {
  color: rgba(255, 255, 255, 0.87);
}
</style>