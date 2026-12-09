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
      <div class="col-6 q-table__title">Objects in selected command</div>
    </template>
    <template v-slot:body-cell-view="props">
      <q-td :props="props">
          <q-btn
              dense
              flat
              color="primary"
              label="View"
              @click="handleObjectSelect(props)"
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

const selected = computed(() => {
  if (!mainStore.task11CommandData) return null
  return mainStore.task11CommandData.find((it) => it.id === mainStore.selectedCommandItemId) || null
})

function handleObjectSelect(obj) {
  if (typeof obj.row.time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(obj.row.time)
    annotationStore.rightCurrentFrame = utils.time2index(obj.row.time)
  }
}
// Build rows directly from command's object_list without iterating frames
const rows = computed(() => {
  if (!selected.value) return []
  const refs = Array.isArray(selected.value.object_list) ? selected.value.object_list : []
  const list = []
  for (const ref of refs) {
    const f = ref.frame
    const arr = annotationStore.objectAnnotationListMap[f] || []
    const obj = arr.find(o => o && o._vid === ref.id)
    if (obj) {
      list.push({
        id: `${ref.id}`,
        frame: f,
        time: utils.index2time(f),
        x: obj.x,
        y: obj.y,
        width: obj.width,
        height: obj.height,
        label: obj.labelText || (configurationStore.objectLabelData.find((l) => l.id === obj.labelId)?.name || ''),
        color: obj.color,
        expectedResponse: obj.expectedResponse || ''
      })
    }
  }
  return list
})

const columns = [
  { name: 'view', align: 'center', label: 'view', field: 'view'},
  { name: 'frame', align: 'center', label: 'frame', field: 'frame', sortable: true },
  { name: 'time', align: 'center', label: 'time (s)', field: 'time', sortable: true },
  { name: 'label', align: 'center', label: 'label', field: 'label' },
  { name: 'x', align: 'center', label: 'x', field: 'x' },
  { name: 'y', align: 'center', label: 'y', field: 'y' },
  { name: 'width', align: 'center', label: 'width', field: 'width' },
  { name: 'height', align: 'center', label: 'height', field: 'height' },
  { name: 'color', align: 'center', label: 'color', field: 'color' },
  { name: 'expectedResponse', align: 'left', label: 'expectation', field: 'expectedResponse' },
  { name: 'delete', align: 'center', label: '', field: 'delete' }
]

function handleDelete(row) {
  const cmd = selected.value
  if (!cmd) return
  // 1) remove pointer from command.object_list
  if (Array.isArray(cmd.object_list)) {
    const refIndex = cmd.object_list.findIndex(ref => ref.id === row.id)
    if (refIndex !== -1) {
      cmd.object_list.splice(refIndex, 1)
    }
  }
  // 2) remove original object from annotation store
  const frame = row.frame
  const arr = annotationStore.objectAnnotationListMap[frame] || []
  const objIndex = arr.findIndex(o => o && o._vid === row.id)
  if (objIndex !== -1) {
    arr.splice(objIndex, 1)
  }
}
</script>


