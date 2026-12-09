<template>
  <div
    class="segment-indicator"
    :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
  >
    <div
      v-for="(seg, idx) in segmentList"
      :key="idx"
      class="segment"
      :style="{ left: seg.leftPercent, right: seg.rightPercent, 'background-color': '#2979FF' }"
      :title="`Video Segment\nStart: ${seg.start}s\nEnd: ${seg.end}s`"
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

const segmentList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.task11VideoSegments) return []
  const entries = Object.values(mainStore.task11VideoSegments)
  const list = []
  for (const seg of entries) {
    if (seg && typeof seg.start === 'number' && typeof seg.end === 'number' && seg.start >= 0 && seg.end >= 0) {
      const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
      const leftFrame = utils.time2index(seg.start)
      const rightFrame = utils.time2index(seg.end)
      const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
      const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
      list.push({ start: seg.start, end: seg.end, leftPercent, rightPercent })
    }
  }
  return list
})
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
  transition: all 0.2s ease-in-out;
}
.segment:hover {
  opacity: 0.85;
}
</style>


