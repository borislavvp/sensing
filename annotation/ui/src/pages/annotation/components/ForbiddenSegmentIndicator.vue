<template>
  <div
    class="action-indicator"
    :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
  >
    <div
      v-for="segment in forbiddenSegmentList"
      :key="segment.id"
      class="action"
      :style="{
        left: segment.leftPercent,
        right: segment.rightPercent,
        'background-color': '#ff4444'
      }"
      :title="`${segment.text}\nStart: ${utils.toFixed2(segment.start_time)}s\nEnd: ${utils.toFixed2(segment.end_time)}s`"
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

const q = useQuasar()
const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const forbiddenSegmentList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.forbiddenSegments) return []
  return mainStore.forbiddenSegments.map((segment) => {
    const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
    const leftFrame = utils.time2index(segment.start_time)
    const rightFrame = utils.time2index(segment.end_time)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    return {
      ...segment,
      leftPercent,
      rightPercent
    }
  })
})

const handleClick = (segment) => {
  const startFrame = utils.time2index(segment.start_time)
  const endFrame = utils.time2index(segment.end_time)
  annotationStore.leftCurrentFrame = startFrame
  annotationStore.rightCurrentFrame = endFrame
}
</script>

<style scoped>
.action-indicator {
  position: relative;
  height: 8px;
  border-radius: 4px;
}

.action {
  position: absolute;
  top: 0;
  bottom: 0;
  opacity: 0.6;
  cursor: pointer;
  transition: all 0.2s ease-in-out;
}

.action:hover {
  opacity: 0.8;
  transform: scaleY(1.2);
}
</style>