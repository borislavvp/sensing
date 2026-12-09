<template>
  <div>
    <q-table
      v-if="segmentRow.length"
      dense
      flat
      :rows="segmentRow"
      row-key="id"
      :columns="columns"
      :pagination="{ rowsPerPage: 0 }"
    >
      <template #top>
        <div class="row items-center full-width">
          <div class="col text-subtitle1">Non Recorded Video Segments</div>
        </div>
      </template>

      <template #body-cell-view="props">
        <q-td :props="props">
          <q-btn
            dense
            flat
            color="primary"
            label="View"
            @click="handleSegmentSelect(props.row.id)"
          />
        </q-td>
      </template>

      <template #body-cell-start="props">
        <q-td :props="props">
          <q-input
            dense
            borderless
            type="number"
            v-model.number="mainStore.task11NonRecordedSegments[props.row.id].start"
            :debounce="300"
            @mousewheel.prevent
          />
        </q-td>
      </template>

      <template #body-cell-end="props">
        <q-td :props="props">
          <q-input
            dense
            borderless
            type="number"
            v-model.number="mainStore.task11NonRecordedSegments[props.row.id].end"
            :debounce="300"
            @mousewheel.prevent
          />
        </q-td>
      </template>

      <template #body-cell-type="props">
        <q-td :props="props">
          <q-select
            dense
            outlined
            v-model="mainStore.task11NonRecordedSegments[props.row.id].type"
            :options="[
              'Already Recorded',
              'No Intention',
              'Privacy Concern',
              'Emotionally Negative',
              'Hesitant to Record',
              'Other'
            ]"
          />
        </q-td>
      </template>
    </q-table>
  </div>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
import utils from '~/libs/utils.js'

const mainStore = useMainStore()
const annotationStore = useAnnotationStore()

// --- main logic ---
watch(
  () => mainStore.task11VideoSegments,
  (newVal) => {
    const segments = Object.values(newVal).sort((a, b) => a.start - b.start)

    if (!segments.length || segments[0]?.start < 0) {
      mainStore.task11NonRecordedSegments.splice(0) // ✅ clear while keeping reference
      return
    }

    const duration = utils.index2time(annotationStore.video.duration)
    const uncovered = []
    let current = 0

    for (const seg of segments) {
      if (seg.start > current) {
        uncovered.push({ start: current, end: seg.start, type: '' || ''})
      }
      current = Math.max(current, seg.end)
    }

    if (current < duration) {
      uncovered.push({ start: current, end: duration, type: '', emotion: '' })
    }

    // ✅ replace array content but keep same reactive reference
    mainStore.task11NonRecordedSegments.splice(0, mainStore.task11NonRecordedSegments.length, ...uncovered)
  },
  { deep: true, immediate: true }
)

function handleSegmentSelect(id) {
  const seg = mainStore.task11NonRecordedSegments[id]
  annotationStore.leftCurrentFrame = utils.time2index(seg.start)
  annotationStore.rightCurrentFrame = utils.time2index(seg.end)
}

const columns = [
  { name: 'view', align: 'left', label: 'view', field: 'view' },
  { name: 'start', align: 'left', label: 'start (s)', field: 'start' },
  { name: 'end', align: 'left', label: 'end (s)', field: 'end' },
  { name: 'type', align: 'left', label: 'non recorded reason', field: 'type' },
]

const segmentRow = computed(() =>
  mainStore.task11NonRecordedSegments.map((s, i) => ({ id: i, ...s }))
)
</script>
