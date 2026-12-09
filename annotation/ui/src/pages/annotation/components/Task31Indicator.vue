<template>
  <div class="task31-indicator-wrapper">
    <!-- Row 1: Large scenes (场景) -->
    <div
      class="task31-indicator task31-scenes"
      :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.15)' : 'rgba(0, 0, 0, 0.15)' }"
    >
      <div
        v-for="scene in sceneList"
        :key="scene.scene_id"
        class="segment scene-segment"
        :class="{ active: scene.scene_id === mainStore.selectedSceneId }"
        :style="{
          left: scene.leftPercent,
          right: scene.rightPercent,
          'background-color': scene.scene_id === mainStore.selectedSceneId ? '#1976D2' : '#757575'
        }"
        :title="`Scene ${scene.scene_id}: ${utils.toFixed2(scene.start_time)}s - ${utils.toFixed2(scene.end_time)}s`"
        @click="handleSceneClick(scene.scene_id)"
      >
        <span class="segment-label">{{ scene.scene_id }}</span>
      </div>
    </div>
    <!-- Row 2: Vivid details within selected scene -->
    <div
      v-if="mainStore.selectedSceneId && vividDetailList.length > 0"
      class="task31-indicator task31-vivid"
      :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)' }"
    >
      <div
        v-for="vivid in vividDetailList"
        :key="vivid.vivid_id"
        class="segment vivid-segment"
        :class="{ active: vivid.vivid_id === mainStore.selectedVividId }"
        :style="{
          left: vivid.leftPercent,
          right: vivid.rightPercent,
          'background-color': vivid.vivid_id === mainStore.selectedVividId ? '#388E3C' : '#689F38'
        }"
        :title="`Vivid: ${utils.toFixed2(vivid.start_time)}s - ${utils.toFixed2(vivid.end_time)}s`"
        @click.stop="handleVividClick(vivid.vivid_id)"
      >
        <span class="segment-label">{{ vivid.vivid_id }}</span>
      </div>
    </div>
    <!-- Row 3: Vague details within selected scene -->
    <div
      v-if="mainStore.selectedSceneId && vagueDetailList.length > 0"
      class="task31-indicator task31-vague"
      :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.1)' : 'rgba(0, 0, 0, 0.1)' }"
    >
      <div
        v-for="vague in vagueDetailList"
        :key="vague.vague_id"
        class="segment vague-segment"
        :class="{ active: vague.vague_id === mainStore.selectedVagueId }"
        :style="{
          left: vague.leftPercent,
          right: vague.rightPercent,
          'background-color': vague.vague_id === mainStore.selectedVagueId ? '#E65100' : '#FF9800'
        }"
        :title="`Vague: ${utils.toFixed2(vague.start_time)}s - ${utils.toFixed2(vague.end_time)}s`"
        @click.stop="handleVagueClick(vague.vague_id)"
      >
        <span class="segment-label">{{ vague.vague_id }}</span>
      </div>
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
  if (!annotationStore.video.frames || !mainStore.task31Scenes) {
    return []
  }
  const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
  return mainStore.task31Scenes.map((scene) => {
    const leftFrame = utils.time2index(scene.start_time)
    const rightFrame = utils.time2index(scene.end_time)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    return {
      ...scene,
      leftPercent,
      rightPercent
    }
  })
})

const vividDetailList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.selectedSceneId) return []
  const scene = mainStore.task31Scenes.find((s) => s.scene_id === mainStore.selectedSceneId)
  if (!scene || !scene.vivid_details || scene.vivid_details.length === 0) return []
  const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
  return scene.vivid_details.map((vivid) => {
    const leftFrame = utils.time2index(vivid.start_time)
    const rightFrame = utils.time2index(vivid.end_time)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    return {
      ...vivid,
      leftPercent,
      rightPercent
    }
  })
})

const vagueDetailList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.selectedSceneId) return []
  const scene = mainStore.task31Scenes.find((s) => s.scene_id === mainStore.selectedSceneId)
  if (!scene || !scene.vague_details || scene.vague_details.length === 0) return []
  const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
  return scene.vague_details.map((vague) => {
    const leftFrame = utils.time2index(vague.start_time)
    const rightFrame = utils.time2index(vague.end_time)
    const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
    const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
    return {
      ...vague,
      leftPercent,
      rightPercent
    }
  })
})

const handleSceneClick = (sceneId) => {
  mainStore.selectedSceneId = sceneId
  mainStore.selectedVividId = null
  mainStore.selectedVagueId = null
  const scene = mainStore.task31Scenes.find((s) => s.scene_id === sceneId)
  if (scene) {
    annotationStore.leftCurrentFrame = utils.time2index(scene.start_time)
    annotationStore.rightCurrentFrame = utils.time2index(scene.end_time)
  }
}

const handleVividClick = (vividId) => {
  mainStore.selectedVividId = vividId
  mainStore.selectedVagueId = null
  const scene = mainStore.task31Scenes.find((s) => s.scene_id === mainStore.selectedSceneId)
  if (scene) {
    const vivid = scene.vivid_details?.find((v) => v.vivid_id === vividId)
    if (vivid) {
      annotationStore.leftCurrentFrame = utils.time2index(vivid.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(vivid.end_time)
    }
  }
}

const handleVagueClick = (vagueId) => {
  mainStore.selectedVagueId = vagueId
  mainStore.selectedVividId = null
  const scene = mainStore.task31Scenes.find((s) => s.scene_id === mainStore.selectedSceneId)
  if (scene) {
    const vague = scene.vague_details?.find((v) => v.vague_id === vagueId)
    if (vague) {
      annotationStore.leftCurrentFrame = utils.time2index(vague.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(vague.end_time)
    }
  }
}
</script>

<style scoped>
.task31-indicator-wrapper {
  margin-top: 4px;
}

.task31-indicator {
  position: relative;
  height: 14px;
  border-radius: 6px;
  margin-top: 6px;
}

.task31-indicator .segment {
  position: absolute;
  top: 0;
  bottom: 0;
  opacity: 0.75;
  cursor: pointer;
  transition: all 0.2s ease-in-out;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.task31-indicator .segment:hover {
  opacity: 0.95;
  transform: scaleY(1.15);
}

.task31-indicator .segment.active {
  opacity: 0.95;
  transform: scaleY(1.2);
  box-shadow: 0 0 4px rgba(0, 0, 0, 0.4);
}

.segment-label {
  color: white;
  font-size: 10px;
  font-weight: bold;
  text-shadow: 1px 1px 1px rgba(0, 0, 0, 0.5);
}
</style>
