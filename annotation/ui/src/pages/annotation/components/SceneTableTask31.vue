<template>
  <q-card
    flat
    class="q-pa-md q-mb-md"
  >
    <div class="text-caption text-grey-7 q-mb-sm">Step 1: Divide timeline by major scene changes</div>
    <div class="row items-center q-mb-md">
      <div class="col text-subtitle1">Scenes (大时间段)</div>
      <div class="col-auto">
        <q-btn
          outline
          color="primary"
          icon="add"
          label="Confirm scene"
          @click="handleConfirmScene"
        />
      </div>
    </div>
    <q-table
      dense
      flat
      :rows="sceneList"
      row-key="scene_id"
      :columns="columns"
      :pagination="{ rowsPerPage: 0 }"
    >
      <template v-slot:body="props">
        <q-tr
          :props="props"
          :class="{ 'bg-blue-1': props.row.scene_id === mainStore.selectedSceneId }"
          @click="handleSelectScene(props.row.scene_id)"
        >
          <q-td auto-width>
            <q-radio
              :model-value="mainStore.selectedSceneId"
              :val="props.row.scene_id"
              @update:model-value="handleSelectScene"
            />
          </q-td>
          <q-td class="text-center">{{ props.row.scene_id }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.start_time) }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.end_time) }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.end_time - props.row.start_time) }}</q-td>
          <q-td class="text-center">{{ (props.row.vivid_details || []).length }} / {{ (props.row.vague_details || []).length }}</q-td>
          <q-td auto-width>
            <q-btn
              flat
              dense
              icon="delete"
              color="negative"
              @click.stop="handleDeleteScene(props.row.scene_id)"
            />
          </q-td>
        </q-tr>
      </template>
    </q-table>
  </q-card>
</template>

<script setup>
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const columns = [
  { name: 'select', align: 'center', label: '', field: 'select' },
  { name: 'scene_id', align: 'center', label: 'Scene ID', field: 'scene_id', sortable: true },
  { name: 'start_time', align: 'center', label: 'start (s)', field: 'start_time', sortable: true },
  { name: 'end_time', align: 'center', label: 'end (s)', field: 'end_time', sortable: true },
  { name: 'duration', align: 'center', label: 'duration (s)', field: 'duration', sortable: true },
  { name: 'vivid_count', align: 'center', label: 'vivid / vague', field: 'vivid_count' },
  { name: 'operation', align: 'center', label: '', field: 'operation' }
]

const sceneList = computed(() => {
  return mainStore.task31Scenes || []
})

const handleConfirmScene = () => {
  if (!annotationStore.video.frames) {
    utils.notify('Please load a video first!', 'warning')
    return
  }
  const start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  if (start >= end) {
    utils.notify('Start time must be less than end time!', 'warning')
    return
  }
  const sceneId =
    mainStore.task31Scenes.length > 0
      ? Math.max(...mainStore.task31Scenes.map((s) => s.scene_id)) + 1
      : 1
  const newScene = {
    scene_id: sceneId,
    start_time: parseFloat(start.toFixed(2)),
    end_time: parseFloat(end.toFixed(2)),
    location: '',
    participants: [],
    main_activities: '',
    emotion: '',
    vivid_details: [],
    vague_details: []
  }
  mainStore.task31Scenes.push(newScene)
  mainStore.selectedSceneId = sceneId
  mainStore.selectedVividId = null
  mainStore.selectedVagueId = null
  utils.notify('Scene confirmed!', 'positive')
}

const handleSelectScene = (sceneId) => {
  if (sceneId) {
    mainStore.selectedSceneId = sceneId
    mainStore.selectedVividId = null
    mainStore.selectedVagueId = null
    const scene = mainStore.task31Scenes.find((s) => s.scene_id === sceneId)
    if (scene) {
      annotationStore.leftCurrentFrame = utils.time2index(scene.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(scene.end_time)
    }
  }
}

const handleDeleteScene = (sceneId) => {
  utils.confirm('Are you sure to delete this scene and all its vivid/vague details?').onOk(() => {
    mainStore.task31Scenes = mainStore.task31Scenes.filter((s) => s.scene_id !== sceneId)
    if (mainStore.selectedSceneId === sceneId) {
      mainStore.selectedSceneId = null
      mainStore.selectedVividId = null
      mainStore.selectedVagueId = null
    }
  })
}
</script>
