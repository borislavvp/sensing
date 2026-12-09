<template>
  <q-table
    dense
    flat
    :rows="rows"
    row-key="id"
    :columns="columns"
    :pagination="{ rowsPerPage: 0 }"
  >
    <template v-slot:top>
      <div class="col-12 q-table__title">Objects in selected VQA segment</div>
      <div v-if="mainStore.retestSession?.task === '2.1'" class="col-12 q-mt-sm text-body2">
        <span v-if="!selectedSegment">请先选择一个提问事件。 / Select a question segment first.</span>
        <span v-else-if="selectedSegment.retest_requirements?.bbox" class="text-primary">此条原来有 bbox，需要重新框选；旧框和标签已清空，数量不固定。 / This item originally had boxes. Redraw the targets; old boxes and labels are cleared, and the box count is not fixed.</span>
        <span v-else class="text-grey">此条原来无框，本轮无需框选。 / No original boxes; no boxes are required for this retest.</span>
      </div>
    </template>
    <template v-slot:body-cell-view="props">
      <q-td :props="props">
        <q-btn
          dense
          flat
          color="primary"
          label="View"
          @click="handleObjectSelect(props.row)"
        />
      </q-td>
    </template>
    <template v-slot:body-cell-color="props">
      <q-td :props="props">
        <q-chip dense outline :style="{ 'border-color': props.row.color, color: props.row.color }">
          {{ props.row.color?.toUpperCase?.() || '-' }}
        </q-chip>
      </q-td>
    </template>
    <template v-slot:body-cell-label="props">
      <q-td :props="props">{{ props.row.label }}</q-td>
    </template>
    <template v-slot:body-cell-expectedResponse="props">
      <q-td :props="props">
        <q-input
          dense
          borderless
          type="textarea"
          autogrow
          :debounce="300"
          v-model="annotationStore.objectAnnotationListMap[props.row.frame][props.row.index].expectedResponse"
        />
      </q-td>
    </template>
    <template v-slot:body-cell-delete="props">
      <q-td :props="props">
        <q-btn
          dense
          flat
          round
          color="negative"
          icon="delete"
          @click="handleDelete(props.row)"
        />
      </q-td>
    </template>
  </q-table>
  
</template>

<script setup>
import { computed } from 'vue'
import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const configurationStore = useConfigurationStore()
const mainStore = useMainStore()

const selectedSegment = computed(() => {
  if (!mainStore.vqaData) return null
  return mainStore.vqaData.find((it) => it.id === mainStore.selectedVQAItemId) || null
})

// Build rows from VQA item's object pointers (no frame iteration)
const rows = computed(() => {
  if (!selectedSegment.value) return []
  const refs = Array.isArray(selectedSegment.value.object_list) ? selectedSegment.value.object_list : []
  const list = []
  for (const ref of refs) {
    const f = ref.frame
    const arr = annotationStore.objectAnnotationListMap[f] || []
    const idx = arr.findIndex(o => o && o._vid === ref.id)
    if (idx !== -1) {
      const obj = arr[idx]
      list.push({
        id: `${ref.id}`,
        frame: f,
        index: idx,
        time: utils.index2time(f),
        x: obj.x,
        y: obj.y,
        width: obj.width,
        height: obj.height,
        label: obj.labelText || getLabelName(obj.labelId),
        color: obj.color,
        expectedResponse: obj.expectedResponse || ''
      })
    }
  }
  return list
})

const getLabelName = (id) => {
  const found = configurationStore.objectLabelData.find((l) => l.id === id)
  return found ? found.name : ''
}

const columns = [
  { name: 'view', align: 'center', label: 'view', field: 'view' },
  { name: 'frame', align: 'center', label: 'frame', field: 'frame', sortable: true },
  { name: 'time', align: 'center', label: 'time (s)', field: 'time', sortable: true },
  { name: 'label', align: 'center', label: 'label', field: 'label' },
  { name: 'x', align: 'center', label: 'x', field: 'x' },
  { name: 'y', align: 'center', label: 'y', field: 'y' },
  { name: 'width', align: 'center', label: 'width', field: 'width' },
  { name: 'height', align: 'center', label: 'height', field: 'height' },
  { name: 'color', align: 'center', label: 'color', field: 'color' },
  { name: 'expectedResponse', align: 'left', label: 'expected response', field: 'expectedResponse' },
  { name: 'delete', align: 'center', label: '', field: 'delete' }
]

function handleObjectSelect(row) {
  if (typeof row.time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.time)
    annotationStore.rightCurrentFrame = utils.time2index(row.time)
  }
}

function handleDelete(row) {
  // remove pointer from VQA segment
  const seg = selectedSegment.value
  if (seg && Array.isArray(seg.object_list)) {
    const idx = seg.object_list.findIndex(ref => ref.id === row.id)
    if (idx !== -1) seg.object_list.splice(idx, 1)
  }
  // remove original object
  const arr = annotationStore.objectAnnotationListMap[row.frame] || []
  const objIdx = arr.findIndex(o => o && o._vid === row.id)
  if (objIdx !== -1) {
    arr.splice(objIdx, 1)
  }
}
</script>


