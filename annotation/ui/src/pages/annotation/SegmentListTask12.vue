<template>
  <q-card
    flat
    class="q-pa-md q-mb-md"
  >
    <div class="row items-center q-mb-md">
      <div class="col text-subtitle1">Video Segments</div>
      <div v-if="!mainStore.task12Retest" class="col-auto">
        <q-btn
          outline
          color="primary"
          icon="add"
          label="confirm segment"
          @click="handleConfirm"
        />
      </div>
    </div>
    <q-table
      dense
      flat
      :rows="segmentList"
      row-key="id"
      :columns="columns"
      :pagination="{ rowsPerPage: 0 }"
    >
      <template v-slot:body="props">
        <q-tr
          :props="props"
          :class="{ 'bg-blue-1': props.row.id === mainStore.selectedSegmentId }"
          @click="handleSelectSegment(props.row.id)"
        >
          <q-td auto-width>
            <q-radio
              :model-value="mainStore.selectedSegmentId"
              :val="props.row.id"
              @update:model-value="handleSelectSegment"
            />
          </q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.start) }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.end) }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.duration) }}</q-td>
          <q-td class="text-center">{{ props.row.emotionCount || 0 }}</q-td>
          <q-td class="text-center">{{ props.row.objectCount || 0 }}</q-td>
          <q-td auto-width>
            <div v-if="mainStore.task12Retest" @click.stop style="min-width: 220px">
              <div class="text-caption">ID: {{ props.row.source_item_id }} · {{ statusLabel(props.row) }}</div>
              <q-select dense outlined :model-value="props.row.retest_status" :options="retestOptions" emit-value map-options
                @update:model-value="value => updateRetest(props.row.id, 'retest_status', value)" />
              <q-input dense :model-value="props.row.retest_note" label="备注 / Notes (optional)"
                @update:model-value="value => updateRetest(props.row.id, 'retest_note', value)" />
            </div>
            <q-btn
              v-else
              flat
              dense
              icon="delete"
              color="negative"
              @click.stop="handleDelete(props.row.id)"
            />
          </q-td>
        </q-tr>
      </template>
    </q-table>
  </q-card>
</template>

<script setup>
import { computed } from 'vue'

import { task12RetestStatus } from '~/libs/task12Retest.mjs'
import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const retestOptions = [
  { label: '正常重标 / Re-annotate', value: '' },
  { label: '记不清 / Cannot remember', value: 'cannot_remember' },
  { label: '无法判断 / Cannot judge', value: 'unable_to_judge' }
]
function updateRetest(id, field, value) {
  const segment = mainStore.task12Segments.find(s => s.id === id)
  if (segment) segment[field] = value
}
function statusLabel(segment) {
  const emotions = annotationStore.emotionAnnotationList.filter(e => e.segmentId === segment.id)
  return { annotated: '已填写 / Completed', pending: '待填写 / Pending', cannot_remember: '记不清 / Cannot remember', unable_to_judge: '无法判断 / Cannot judge' }[task12RetestStatus(segment, emotions)]
}
const columns = [
  { name: 'select', align: 'center', label: '', field: 'select' },
  { name: 'start', align: 'center', label: 'start (s)', field: 'start', sortable: true },
  { name: 'end', align: 'center', label: 'end (s)', field: 'end', sortable: true },
  { name: 'duration', align: 'center', label: 'duration (s)', field: 'duration', sortable: true },
  { name: 'emotions', align: 'center', label: 'emotions', field: 'emotionCount' },
  { name: 'objects', align: 'center', label: 'objects', field: 'objectCount' },
  { name: 'operation', align: 'center', label: 'operation', field: 'operation' }
]


const segmentList = computed(() => {
  return mainStore.task12Segments.map((segment) => {
    // Count emotions and objects for this segment
    const emotionCount = annotationStore.emotionAnnotationList.filter(
      (emotion) => emotion.segmentId === segment.id
    ).length
    const objectCount = getObjectCountForSegment(segment)
    return {
      ...segment,
      emotionCount,
      objectCount
    }
  })
})

const getObjectCountForSegment = (segment) => {
  if (!annotationStore.video.frames) return 0
  const startF = utils.time2index(segment.start)
  const endF = utils.time2index(segment.end)
  let count = 0
  for (let f = startF; f <= endF; f++) {
    const list = annotationStore.objectAnnotationListMap[f] || []
    count += list.length
  }
  return count
}


const handleConfirm = () => {
  if (mainStore.task12Retest) return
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
  const duration = end - start
  const newSegment = {
    id: Date.now() + Math.random(),
    start: parseFloat(start.toFixed(2)),
    end: parseFloat(end.toFixed(2)),
    duration: parseFloat(duration.toFixed(2))
  }
  mainStore.task12Segments.push(newSegment)
  // Auto-select the new segment
  handleSelectSegment(newSegment.id)
  utils.notify('Segment confirmed!', 'positive')
}

const handleSelectSegment = (segmentId) => {
  if (segmentId) {
    mainStore.selectedSegmentId = segmentId
    const segment = mainStore.task12Segments.find((s) => s.id === segmentId)
    if (segment) {
      // Jump to the segment's start time
      annotationStore.leftCurrentFrame = utils.time2index(segment.start)
      annotationStore.rightCurrentFrame = utils.time2index(segment.end)
    }
  }
}

const handleDelete = (segmentId) => {
  if (mainStore.task12Retest) return
  utils.confirm('Are you sure to delete this segment? This will also delete all emotions and objects associated with it.').onOk(() => {
    // Remove emotions associated with this segment
    annotationStore.emotionAnnotationList = annotationStore.emotionAnnotationList.filter(
      (emotion) => emotion.segmentId !== segmentId
    )
    // Remove objects in this segment's time range
    const segment = mainStore.task12Segments.find((s) => s.id === segmentId)
    if (segment && annotationStore.video.frames) {
      const startF = utils.time2index(segment.start)
      const endF = utils.time2index(segment.end)
      for (let f = startF; f <= endF; f++) {
        if (annotationStore.objectAnnotationListMap[f]) {
          annotationStore.objectAnnotationListMap[f] = []
        }
      }
    }
    // Remove segment
    mainStore.task12Segments = mainStore.task12Segments.filter((s) => s.id !== segmentId)
    if (mainStore.selectedSegmentId === segmentId) {
      mainStore.selectedSegmentId = null
    }
  })
}
</script>

