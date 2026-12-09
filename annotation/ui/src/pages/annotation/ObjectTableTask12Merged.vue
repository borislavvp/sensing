<template>
  <q-table
    dense
    flat
    :rows="mergedObjectList"
    row-key="id"
    :columns="columnList"
    :pagination="{ rowsPerPage: 0 }"
  >
    <template v-slot:top="props">
      <div class="col-6 q-table__title">Objects</div>
      <q-space></q-space>
      <q-btn
        size="sm"
        outline
        icon="clear_all"
        label="clear"
        @click="handleClearAll"
      >
        <q-tooltip>Bulk clear all objects</q-tooltip>
      </q-btn>
    </template>
    <template v-slot:body="props">
      <q-tr
        :class="{ highlighted: props.row.highlight }"
        @mouseenter="props.row.highlight = true"
        @mouseleave="props.row.highlight = false"
      >
        <q-td class="text-center">{{ props.row.frame }}</q-td>
        <q-td class="text-center">{{ utils.toFixed2(props.row.time) }}</q-td>
        <q-td>
          <q-input
            v-model.number="props.row._originalObject.x"
            dense
            borderless
            type="number"
            :debounce="1500"
            @mousewheel.prevent
          />
        </q-td>
        <q-td>
          <q-input
            v-model.number="props.row._originalObject.y"
            dense
            borderless
            type="number"
            :debounce="1500"
            @mousewheel.prevent
          />
        </q-td>
        <q-td>
          <q-input
            v-model.number="props.row._originalObject.width"
            dense
            borderless
            type="number"
            :debounce="1500"
            @mousewheel.prevent
          />
        </q-td>
        <q-td>
          <q-input
            v-model.number="props.row._originalObject.height"
            dense
            borderless
            type="number"
            :debounce="1500"
            @mousewheel.prevent
          />
        </q-td>
        <q-td>
          <q-input
            v-model="props.row._originalObject.labelText"
            dense
            borderless
            type="text"
          />
        </q-td>
        <q-td>
          <q-input
            v-model="props.row._originalObject.instance"
            dense
            borderless
            type="text"
          />
        </q-td>
        <q-td auto-width>
          <q-btn-group
            spread
            flat
          >
            <q-btn
              flat
              dense
              icon="delete"
              color="negative"
              style="width: 100%"
              @click="handleDelete(props.row)"
            ></q-btn>
          </q-btn-group>
        </q-td>
      </q-tr>
    </template>
  </q-table>
</template>

<script setup>
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const columnList = [
  {
    name: 'frame',
    align: 'center',
    label: 'frame',
    field: 'frame',
    sortable: true
  },
  {
    name: 'time',
    align: 'center',
    label: 'time (s)',
    field: 'time',
    sortable: true
  },
  {
    name: 'x',
    align: 'center',
    label: 'x',
    field: 'x',
    type: 'number'
  },
  {
    name: 'y',
    align: 'center',
    label: 'y',
    field: 'y',
    type: 'number'
  },
  {
    name: 'width',
    align: 'center',
    label: 'width',
    field: 'width',
    type: 'number'
  },
  {
    name: 'height',
    align: 'center',
    label: 'height',
    field: 'height',
    type: 'number'
  },
  {
    name: 'label',
    align: 'center',
    label: 'label',
    field: 'labelText',
    type: 'input'
  },
  {
    name: 'instance',
    align: 'center',
    label: 'instance',
    field: 'instance',
    type: 'input'
  },
  {
    name: 'operation',
    align: 'center',
    label: 'operation',
    field: 'operation',
    type: 'operation'
  }
]

// Merge all objects from all frames within selected segment
const mergedObjectList = computed(() => {
  if (!mainStore.selectedSegmentId || !annotationStore.video.frames) {
    return []
  }
  const segment = mainStore.task12Segments.find((s) => s.id === mainStore.selectedSegmentId)
  if (!segment) {
    return []
  }
  const list = []
  const objectAnnotationListMap = annotationStore.objectAnnotationListMap
  const startF = utils.time2index(segment.start)
  const endF = utils.time2index(segment.end)
  for (let f = startF; f <= endF; f++) {
    const frameNum = f
    const time = utils.index2time(frameNum)
    const objects = objectAnnotationListMap[frameNum] || []
    for (const obj of objects) {
      // Store reference to original object for deletion
      const row = {
        ...obj,
        frame: frameNum,
        time: time,
        _originalObject: obj, // Store reference to original object
        id: `${frameNum}_${obj.x}_${obj.y}_${obj.width}_${obj.height}_${Date.now()}_${Math.random()}`
      }
      list.push(row)
    }
  }
  return list
})

const handleClearAll = () => {
  if (!mainStore.selectedSegmentId) {
    utils.notify('Please select a segment first!', 'warning')
    return
  }
  if (mergedObjectList.value.length > 0) {
    utils.confirm('Are you sure to delete ALL objects in this segment?').onOk(() => {
      const segment = mainStore.task12Segments.find((s) => s.id === mainStore.selectedSegmentId)
      if (segment && annotationStore.video.frames) {
        const startF = utils.time2index(segment.start)
        const endF = utils.time2index(segment.end)
        for (let f = startF; f <= endF; f++) {
          if (annotationStore.objectAnnotationListMap[f]) {
            annotationStore.objectAnnotationListMap[f] = []
          }
        }
      }
    })
  } else {
    utils.notify('There are no objects in this segment!', 'warning')
  }
}

const handleDelete = (row) => {
  utils.confirm('Are you sure to delete this object?').onOk(() => {
    const frame = row.frame
    const frameList = annotationStore.objectAnnotationListMap[frame] || []
    // Use the original object reference for deletion
    const originalObj = row._originalObject
    for (let i = 0; i < frameList.length; i++) {
      if (frameList[i] === originalObj) {
        frameList.splice(i, 1)
        break
      }
    }
  })
}
</script>

<style scoped>
.highlighted {
  background: rgba(0, 0, 0, 0.03);
}

.body--dark .highlighted {
  background: rgba(255, 255, 255, 0.07);
}
</style>

