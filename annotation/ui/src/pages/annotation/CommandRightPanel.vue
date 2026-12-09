<template>
  <div class="col-12 col-md-6">
      <q-table
        dense
        flat
        :rows="segmentRow"
        row-key="id"
        :columns="columns"
        :pagination="{ rowsPerPage: 0 }"
      >
        <template v-slot:top>
          <div class="row items-center full-width">
            <div class="col q-table__title">
              <span :class="needSegmentWarning ? 'text-negative' : ''">
                {{ needSegmentWarning ? 'Video Segment (REQUIRED for video recording)' : 'Video Segment (for selected command)' }}
              </span>
            </div>
            <div v-if="!mainStore.task11Retest" class="col-auto">
              <q-btn outline color="primary" size="md" style="margin-top:-10px" label="confirm" @click="handleConfirm" />
            </div>
          </div>
        </template>
        <template v-slot:body-cell-view="props">
          <q-td :props="props">
            <q-btn
              dense
              flat
              color="primary"
              label="View"
              :disable="segment.start < 0 || segment.end < 0"
              @click="handleSegmentSelect()"
            />
          </q-td>
        </template>
        <template v-slot:body-cell-start="props">
          <q-td :props="props">
            <q-input dense borderless type="number" autogrow :readonly="!!mainStore.task11Retest" v-model.number="segment.start" :debounce="500" @mousewheel.prevent />
          </q-td>
        </template>
        <template v-slot:body-cell-end="props">
          <q-td :props="props">
            <q-input dense borderless type="number" autogrow :readonly="!!mainStore.task11Retest" v-model.number="segment.end" :debounce="500" @mousewheel.prevent />
          </q-td>
        </template>
        <template v-slot:body-cell-actionDescription="props">
          <q-td :props="props">
            <q-input dense borderless type="textarea" autogrow v-model="segment.actionDescription" />
          </q-td>
        </template>
        <template v-slot:body-cell-type="props">
          <q-td :props="props">
          <q-select
              dense
              outlined
              v-model="segment.type"
              :options="['Information Moment', 'Visual Aestethic Curiousity', 'Emotional Reaction', 
              'Social Interaction', 'Task/Goal Oriented']"
            />
          </q-td>
        </template>
        <template v-slot:body-cell-attention="props">
          <q-td :props="props">
          <q-select
              dense
              outlined
              v-model="segment.attention"
              :options="['High', 'Normal', 'Low']"
            />
          </q-td>
        </template>
        <template v-slot:body-cell-intention="props">
          <q-td :props="props">
          <q-select
              dense
              outlined
              v-model="segment.intention"
              :options="['Pre Planned', 'On-the-spot Plan', 'Spontaneous']"
            />
          </q-td>
        </template>
      </q-table>
    <CommandObjectTable style="margin-top: 82px;" />
  </div>
  
</template>

<script setup>
import { computed } from 'vue'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
import utils from '~/libs/utils.js'
import CommandObjectTable from '~/pages/annotation/CommandObjectTable.vue'

const mainStore = useMainStore()
const annotationStore = useAnnotationStore()

const selected = computed(() => {
  if (!mainStore.task11CommandData) return null
  return mainStore.task11CommandData.find((it) => it.id === mainStore.selectedCommandItemId) || null
})

// Show warning when command is "record a video" and segment not specified
const needSegmentWarning = computed(() => {
  if (!selected.value) return false
  const isVideo = selected.value.command === 'record a video'
  const seg = (mainStore.task11VideoSegments && mainStore.task11VideoSegments[selected.value.id]) || null
  const specified = !!(seg && typeof seg.start === 'number' && typeof seg.end === 'number' && seg.start >= 0 && seg.end >= 0)
  return isVideo && !specified
})

const segment = computed({
  get: () => {
    const id = mainStore.selectedCommandItemId
    if (id === null || id === undefined || !selected.value) return { start: -1, end: -1, actionDescription: '' }
    const existing = mainStore.task11VideoSegments[id]
    if (existing) return existing
    const init = {
      start: -1,
      end: -1,
      actionDescription: '',
      type: 'Information Moment',
      attention: 'Normal',
      intention: 'On-the-spot Plan'
    }
    mainStore.task11VideoSegments[id] = init
    return init
  },
  set: (val) => {
    const id = mainStore.selectedCommandItemId
    if (id === null || id === undefined) return
    mainStore.task11VideoSegments[id] = val
  }
})

function handleSegmentSelect() {
  annotationStore.leftCurrentFrame = utils.time2index(segment.value.start)
  annotationStore.rightCurrentFrame = utils.time2index(segment.value.end)
}

const columns = [
  { name: 'view', align: 'left', label: 'view', field: 'view' },
  { name: 'start', align: 'left', label: 'start (s)', field: 'start' },
  { name: 'end', align: 'left', label: 'end (s)', field: 'end' },
  { name: 'actionDescription', align: 'left', label: 'action description', field: 'actionDescription' },
  { name: 'type', align: 'left', label: 'type', field: 'type' },
  { name: 'attention', align: 'left', label: 'attention', field: 'attention' },
  { name: 'intention', align: 'left', label: 'intention', field: 'intention' },
]

const segmentRow = computed(() => selected.value ? [{ id: 'row', ...segment.value }] : [])

const handleConfirm = () => {
  if (mainStore.task11Retest) return
  if (!annotationStore.video.frames) return
  let start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  if(selected.value.start_time !== undefined && start> selected.value.start_time) {
      start = Number((selected.value.start_time).toFixed())
  }
  segment.value = { ...segment.value, start, end }
  annotationStore.leftCurrentFrame = start
  annotationStore.rightCurrentFrame = end
}
</script>
