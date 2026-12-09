<template>
  <div
    class="action-indicator"
    :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
  >
    <div
      v-for="(item, index) in vqaIndicatorList"
      :key="index"
      :title="`Text: ${item.text}\nStart: ${item.start_time}s\nEnd: ${item.end_time}s`"
      class="action"
      :style="{
        left: item.leftPercent,
        right: item.rightPercent,
        'background-color': item.color || '#FF0000'
      }"
      @click="handleClick(item)"
    ></div>
  </div>
</template>

<script setup>
import { useQuasar } from 'quasar'
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()
const configurationStore = useConfigurationStore()
const q = useQuasar()

const vqaIndicatorList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.vqaData) {
    return []
  }
  return mainStore.vqaData.map((item) => {
    const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
    const leftFrame = utils.time2index(item.start_time)
    const rightFrame = utils.time2index(item.end_time)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    return {
      ...item,
      leftPercent,
      rightPercent
    }
  })
})

const handleClick = (item) => {
  const startFrame = utils.time2index(item.start_time)
  const endFrame = utils.time2index(item.end_time)
  annotationStore.leftCurrentFrame = startFrame
  annotationStore.rightCurrentFrame = endFrame
}
</script>

<style scoped>
.action-indicator {
  position: relative;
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
