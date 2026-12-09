<template>
  <q-card
    flat
    class="q-pa-md"
  >
    <div
      v-if="!selectedScene"
      class="text-grey-6"
    >
      Please select a scene to edit
    </div>
    <div
      v-else
      class="q-gutter-md"
    >
      <!-- Scene Info / 大场景信息 -->
      <q-expansion-item
        label="Scene Info / 大场景信息"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-12">
                <q-input
                  v-model="selectedScene.location"
                  label="Location / 地点"
                  filled
                  dense
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="participantsText"
                  label="Participants / 参与者 (comma separated)"
                  filled
                  dense
                  @update:model-value="updateParticipants"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedScene.main_activities"
                  label="Main Activities / 主要活动"
                  type="textarea"
                  filled
                  rows="2"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedScene.emotion"
                  label="Emotion / 情绪"
                  filled
                  dense
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Vivid Details (小时间段) -->
      <q-expansion-item
        label="Vivid Details (生动细节)"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row items-center q-mb-md">
              <div class="col text-caption text-grey-7">Step 2: Mark time ranges where vivid details occur. Time ranges must not overlap with vague details.</div>
              <div class="col-auto">
                <q-btn
                  outline
                  size="sm"
                  color="primary"
                  icon="add"
                  label="Add vivid detail"
                  @click="handleAddVividDetail"
                />
              </div>
            </div>
            <q-list
              v-if="selectedScene.vivid_details && selectedScene.vivid_details.length > 0"
              bordered
              separator
            >
              <q-item
                v-for="vivid in selectedScene.vivid_details"
                :key="vivid.vivid_id"
                clickable
                :active="vivid.vivid_id === mainStore.selectedVividId"
                active-class="bg-blue-1"
                @click="handleSelectVivid(vivid.vivid_id)"
              >
                <q-item-section>
                  <q-item-label>
                    {{ utils.toFixed2(vivid.start_time) }}s - {{ utils.toFixed2(vivid.end_time) }}s
                  </q-item-label>
                  <q-item-label
                    caption
                    lines="2"
                  >
                    {{ vivid.vivid_detail || '(no content)' }}
                  </q-item-label>
                </q-item-section>
                <q-item-section side>
                  <q-btn
                    flat
                    dense
                    icon="delete"
                    color="negative"
                    size="sm"
                    @click.stop="handleDeleteVivid(vivid.vivid_id)"
                  />
                </q-item-section>
              </q-item>
            </q-list>
            <div
              v-else
              class="text-grey-6 text-center q-py-md"
            >
              No vivid details yet. Select a time range within this scene and click "Add vivid detail".
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Vivid Detail Editor (when one is selected) -->
      <q-expansion-item
        v-if="selectedVivid"
        label="Edit Vivid Detail / 编辑生动细节"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-6">
                <q-input
                  v-model.number="selectedVivid.start_time"
                  type="number"
                  step="0.1"
                  label="Start (s)"
                  filled
                  dense
                />
              </div>
              <div class="col-6">
                <q-input
                  v-model.number="selectedVivid.end_time"
                  type="number"
                  step="0.1"
                  label="End (s)"
                  filled
                  dense
                />
              </div>
              <div class="col-12">
                <q-btn
                  outline
                  size="sm"
                  label="Apply current time range"
                  @click="applyCurrentTimeToVivid"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedVivid.vivid_detail"
                  label="Vivid Detail / 生动的细节"
                  type="textarea"
                  filled
                  rows="3"
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Vague Details (模糊片段，按时间段划分) -->
      <q-expansion-item
        label="Vague Details (模糊片段)"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row items-center q-mb-md">
              <div class="col text-caption text-grey-7">Mark time ranges for vague/fuzzy parts, each with its why_cannot_remember. Time ranges must not overlap with vivid details.</div>
              <div class="col-auto">
                <q-btn
                  outline
                  size="sm"
                  color="orange"
                  icon="add"
                  label="Add vague detail"
                  @click="handleAddVagueDetail"
                />
              </div>
            </div>
            <q-list
              v-if="selectedScene.vague_details && selectedScene.vague_details.length > 0"
              bordered
              separator
            >
              <q-item
                v-for="vague in selectedScene.vague_details"
                :key="vague.vague_id"
                clickable
                :active="vague.vague_id === mainStore.selectedVagueId"
                active-class="bg-orange-1"
                @click="handleSelectVague(vague.vague_id)"
              >
                <q-item-section>
                  <q-item-label>
                    {{ utils.toFixed2(vague.start_time) }}s - {{ utils.toFixed2(vague.end_time) }}s
                  </q-item-label>
                  <q-item-label
                    caption
                    lines="2"
                  >
                    {{ vague.fuzzy_part || '(no fuzzy part)' }} → {{ vague.why_cannot_remember || '(no reason)' }}
                  </q-item-label>
                </q-item-section>
                <q-item-section side>
                  <q-btn
                    flat
                    dense
                    icon="delete"
                    color="negative"
                    size="sm"
                    @click.stop="handleDeleteVague(vague.vague_id)"
                  />
                </q-item-section>
              </q-item>
            </q-list>
            <div
              v-else
              class="text-grey-6 text-center q-py-md"
            >
              No vague details yet. Select a time range within this scene and click "Add vague detail".
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Vague Detail Editor (when one is selected) -->
      <q-expansion-item
        v-if="selectedVague"
        label="Edit Vague Detail / 编辑模糊片段"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-6">
                <q-input
                  v-model.number="selectedVague.start_time"
                  type="number"
                  step="0.1"
                  label="Start (s)"
                  filled
                  dense
                />
              </div>
              <div class="col-6">
                <q-input
                  v-model.number="selectedVague.end_time"
                  type="number"
                  step="0.1"
                  label="End (s)"
                  filled
                  dense
                />
              </div>
              <div class="col-12">
                <q-btn
                  outline
                  size="sm"
                  label="Apply current time range"
                  @click="applyCurrentTimeToVague"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedVague.fuzzy_part"
                  label="Fuzzy Part / 模糊的地方"
                  type="textarea"
                  filled
                  rows="2"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedVague.why_cannot_remember"
                  label="Why Cannot Remember / 为什么想不起来了"
                  type="textarea"
                  filled
                  rows="2"
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>
    </div>
  </q-card>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const selectedScene = computed(() => {
  if (!mainStore.selectedSceneId) return null
  return mainStore.task31Scenes.find((s) => s.scene_id === mainStore.selectedSceneId)
})

const selectedVivid = computed(() => {
  if (!selectedScene.value || !mainStore.selectedVividId) return null
  return selectedScene.value.vivid_details?.find((v) => v.vivid_id === mainStore.selectedVividId)
})

const selectedVague = computed(() => {
  if (!selectedScene.value || !mainStore.selectedVagueId) return null
  return selectedScene.value.vague_details?.find((v) => v.vague_id === mainStore.selectedVagueId)
})

const participantsText = ref('')

// 检查时间段是否与另一组重叠（vivid 与 vague 互不重复）
const hasTimeOverlap = (start, end, others, excludeId, idKey) => {
  return (others || []).some((o) => {
    if (excludeId != null && o[idKey] === excludeId) return false
    return start < o.end_time && end > o.start_time
  })
}

watch(
  () => selectedScene.value,
  (scene) => {
    if (scene) {
      participantsText.value = (scene.participants || []).join(', ')
      // Migrate old format: vague_events + why_cannot_remember -> vague_details
      if (!scene.vague_details && (scene.vague_events || scene.why_cannot_remember)) {
        scene.vague_details = [{
          vague_id: 1,
          start_time: scene.start_time,
          end_time: scene.end_time,
          fuzzy_part: scene.vague_events || '',
          why_cannot_remember: scene.why_cannot_remember || ''
        }]
        delete scene.vague_events
        delete scene.why_cannot_remember
      }
      if (!Array.isArray(scene.vague_details)) {
        scene.vague_details = []
      }
    } else {
      participantsText.value = ''
    }
  },
  { immediate: true }
)

const updateParticipants = (value) => {
  if (selectedScene.value) {
    selectedScene.value.participants = value
      .split(',')
      .map((p) => p.trim())
      .filter((p) => p.length > 0)
  }
}

const handleAddVividDetail = () => {
  if (!selectedScene.value) return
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
  if (start < selectedScene.value.start_time || end > selectedScene.value.end_time) {
    utils.notify('Vivid detail must be within the selected scene time range!', 'warning')
    return
  }
  if (hasTimeOverlap(start, end, selectedScene.value.vague_details, null, 'vague_id')) {
    utils.notify('Vivid detail time must not overlap with vague details!', 'warning')
    return
  }
  const vividDetails = selectedScene.value.vivid_details || []
  const vividId =
    vividDetails.length > 0 ? Math.max(...vividDetails.map((v) => v.vivid_id)) + 1 : 1
  const newVivid = {
    vivid_id: vividId,
    start_time: parseFloat(start.toFixed(2)),
    end_time: parseFloat(end.toFixed(2)),
    vivid_detail: ''
  }
  vividDetails.push(newVivid)
  selectedScene.value.vivid_details = vividDetails
  mainStore.selectedVividId = vividId
  mainStore.selectedVagueId = null
  annotationStore.leftCurrentFrame = utils.time2index(newVivid.start_time)
  annotationStore.rightCurrentFrame = utils.time2index(newVivid.end_time)
  utils.notify('Vivid detail added!', 'positive')
}

const applyCurrentTimeToVivid = () => {
  if (!selectedVivid.value || !selectedScene.value) return
  const start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  if (start >= end) {
    utils.notify('Start time must be less than end time!', 'warning')
    return
  }
  if (start < selectedScene.value.start_time || end > selectedScene.value.end_time) {
    utils.notify('Time range must be within the selected scene!', 'warning')
    return
  }
  if (hasTimeOverlap(start, end, selectedScene.value.vague_details, null, 'vague_id')) {
    utils.notify('Vivid detail time must not overlap with vague details!', 'warning')
    return
  }
  selectedVivid.value.start_time = parseFloat(start.toFixed(2))
  selectedVivid.value.end_time = parseFloat(end.toFixed(2))
  utils.notify('Time range updated!', 'positive')
}

const handleSelectVivid = (vividId) => {
  mainStore.selectedVividId = vividId
  mainStore.selectedVagueId = null
  const vivid = selectedScene.value?.vivid_details?.find((v) => v.vivid_id === vividId)
  if (vivid) {
    annotationStore.leftCurrentFrame = utils.time2index(vivid.start_time)
    annotationStore.rightCurrentFrame = utils.time2index(vivid.end_time)
  }
}

const handleAddVagueDetail = () => {
  if (!selectedScene.value) return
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
  if (start < selectedScene.value.start_time || end > selectedScene.value.end_time) {
    utils.notify('Vague detail must be within the selected scene time range!', 'warning')
    return
  }
  if (hasTimeOverlap(start, end, selectedScene.value.vivid_details, null, 'vivid_id')) {
    utils.notify('Vague detail time must not overlap with vivid details!', 'warning')
    return
  }
  const vagueDetails = selectedScene.value.vague_details || []
  const vagueId =
    vagueDetails.length > 0 ? Math.max(...vagueDetails.map((v) => v.vague_id)) + 1 : 1
  const newVague = {
    vague_id: vagueId,
    start_time: parseFloat(start.toFixed(2)),
    end_time: parseFloat(end.toFixed(2)),
    fuzzy_part: '',
    why_cannot_remember: ''
  }
  vagueDetails.push(newVague)
  selectedScene.value.vague_details = vagueDetails
  mainStore.selectedVagueId = vagueId
  mainStore.selectedVividId = null
  annotationStore.leftCurrentFrame = utils.time2index(newVague.start_time)
  annotationStore.rightCurrentFrame = utils.time2index(newVague.end_time)
  utils.notify('Vague detail added!', 'positive')
}

const applyCurrentTimeToVague = () => {
  if (!selectedVague.value || !selectedScene.value) return
  const start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  if (start >= end) {
    utils.notify('Start time must be less than end time!', 'warning')
    return
  }
  if (start < selectedScene.value.start_time || end > selectedScene.value.end_time) {
    utils.notify('Time range must be within the selected scene!', 'warning')
    return
  }
  if (hasTimeOverlap(start, end, selectedScene.value.vivid_details, null, 'vivid_id')) {
    utils.notify('Vague detail time must not overlap with vivid details!', 'warning')
    return
  }
  selectedVague.value.start_time = parseFloat(start.toFixed(2))
  selectedVague.value.end_time = parseFloat(end.toFixed(2))
  utils.notify('Time range updated!', 'positive')
}

const handleSelectVague = (vagueId) => {
  mainStore.selectedVagueId = vagueId
  mainStore.selectedVividId = null
  const vague = selectedScene.value?.vague_details?.find((v) => v.vague_id === vagueId)
  if (vague) {
    annotationStore.leftCurrentFrame = utils.time2index(vague.start_time)
    annotationStore.rightCurrentFrame = utils.time2index(vague.end_time)
  }
}

const handleDeleteVague = (vagueId) => {
  utils.confirm('Delete this vague detail?').onOk(() => {
    if (selectedScene.value) {
      selectedScene.value.vague_details = (selectedScene.value.vague_details || []).filter(
        (v) => v.vague_id !== vagueId
      )
      if (mainStore.selectedVagueId === vagueId) {
        mainStore.selectedVagueId = null
      }
    }
  })
}

const handleDeleteVivid = (vividId) => {
  utils.confirm('Delete this vivid detail?').onOk(() => {
    if (selectedScene.value) {
      selectedScene.value.vivid_details = selectedScene.value.vivid_details.filter(
        (v) => v.vivid_id !== vividId
      )
      if (mainStore.selectedVividId === vividId) {
        mainStore.selectedVividId = null
      }
    }
  })
}
</script>
