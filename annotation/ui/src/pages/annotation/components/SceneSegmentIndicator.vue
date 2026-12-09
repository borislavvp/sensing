<template>
  <div
    class="scene-segment-indicator"
    :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
  >
    <div
      v-for="scene in sceneList"
      :key="scene.index"
      class="scene-segment"
      :class="{ active: scene.index === mainStore.task222SelectedSceneIndex }"
      :style="{
        left: scene.leftPercent,
        right: scene.rightPercent,
        'background-color': scene.index === mainStore.task222SelectedSceneIndex ? '#FF9800' : '#9E9E9E'
      }"
      :title="`Segment ${scene.index + 1}: ${utils.toFixed2(scene.start_time)}s - ${utils.toFixed2(scene.end_time)}s`"
      @click="handleSceneClick(scene.index)"
    >
      <span class="segment-label">{{ scene.index + 1 }}</span>
    </div>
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

const sceneList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.recommendationData) {
    return []
  }
  
  return mainStore.recommendationData.map((scene, index) => {
    const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
    const leftFrame = utils.time2index(scene.start_time)
    const rightFrame = utils.time2index(scene.end_time)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    
    return {
      index,
      start_time: scene.start_time,
      end_time: scene.end_time,
      leftPercent,
      rightPercent
    }
  })
})

const handleSceneClick = (sceneIndex) => {
  mainStore.task222SelectedSceneIndex = sceneIndex
  mainStore.task222EditingTimeRecommendationId = null
  mainStore.task222EditingObjectsRecommendationId = []
  if (mainStore.recommendationData[sceneIndex]) {
    const scene = mainStore.recommendationData[sceneIndex]
    annotationStore.leftCurrentFrame = utils.time2index(scene.start_time)
    annotationStore.rightCurrentFrame = utils.time2index(scene.end_time)
  }
}
</script>

<style scoped>
.scene-segment-indicator {
  position: relative;
  height: 16px;
  border-radius: 8px;
  margin-top: 10px;
}

.scene-segment {
  position: absolute;
  top: 0;
  bottom: 0;
  opacity: 0.7;
  cursor: pointer;
  transition: all 0.2s ease-in-out;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.scene-segment:hover {
  opacity: 0.9;
  transform: scaleY(1.1);
}

.scene-segment.active {
  opacity: 0.9;
  transform: scaleY(1.2);
  box-shadow: 0 0 4px rgba(0,0,0,0.5);
}

.segment-label {
  color: white;
  font-size: 10px;
  font-weight: bold;
  text-shadow: 1px 1px 1px rgba(0,0,0,0.5);
}
</style>