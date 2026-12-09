<template>
  <div
    class="segment-indicator"
    :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
  >
    <div
      v-for="(segment, index) in segmentIndicatorList"
      :key="segment.id"
      :title="`Segment ${index + 1}\nStart: ${segment.start}s\nEnd: ${segment.end}s\nDuration: ${segment.duration}s`"
      class="segment"
      :class="{ 'selected-segment': segment.id === mainStore.selectedSegmentId }"
      :style="{
        left: segment.leftPercent,
        right: segment.rightPercent,
        'background-color': segment.color
      }"
      @click="handleClick(segment)"
    ></div>
  </div>
</template>

<script setup>
import { useQuasar } from 'quasar'
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()
const q = useQuasar()

// Generate colors for segments
const generateColor = (index) => {
  const colors = [
    '#2979FF', // Blue
    '#E53935', // Red
    '#43A047', // Green
    '#FB8C00', // Orange
    '#8E24AA', // Purple
    '#00ACC1', // Cyan
    '#FDD835', // Yellow
    '#E91E63', // Pink
    '#5D4037', // Brown
    '#0097A7'  // Teal
  ]
  return colors[index % colors.length]
}

const segmentIndicatorList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.task12Segments) {
    return []
  }
  return mainStore.task12Segments.map((segment, index) => {
    const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
    const leftFrame = utils.time2index(segment.start)
    const rightFrame = utils.time2index(segment.end)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    return {
      ...segment,
      leftPercent,
      rightPercent,
      color: generateColor(index)
    }
  })
})

const handleClick = (segment) => {
  const startFrame = utils.time2index(segment.start)
  const endFrame = utils.time2index(segment.end)
  annotationStore.leftCurrentFrame = startFrame
  annotationStore.rightCurrentFrame = endFrame
  mainStore.selectedSegmentId = segment.id
}
</script>

<style scoped>
.segment-indicator {
  position: relative;
  height: 8px;
  border-radius: 4px;
}

.segment {
  position: absolute;
  top: 0;
  bottom: 0;
  opacity: 0.6;
  cursor: pointer;
  transition: all 0.2s ease-in-out;
  background-blend-mode: multiply;
}

.segment:hover {
  opacity: 0.85;
  transform: scaleY(1.5);
}

.selected-segment {
  opacity: 0.9;
  border: 2px solid #fff;
  box-shadow: 0 0 4px rgba(0, 0, 0, 0.3);
}
</style>

