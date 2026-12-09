<template>
  <q-table
    dense
    flat
    :rows="rows"
    row-key="id"
    :columns="columns"
    :pagination="{ rowsPerPage: 0 }"
    @row-click="handleRowClick"
    :tr-props="trProps"
  >
    <template v-slot:top>
      <div class="row items-center full-width">
        <div class="col q-table__title">Command Segments</div>
        <div v-if="!mainStore.task11Retest" class="col-auto">
          <q-btn
            outline
            color="primary"
            size="sm"
            style="margin-top:-6px"
            label="+ command"
            @click="handleAddCommand"
          />
        </div>
      </div>
    </template>
    <template v-slot:body-cell-selection="props">
      <q-td :props="props">
        <q-radio
          v-model="mainStore.selectedCommandItemId"
          :val="props.row.id"
          dense
          @click.stop="selectCommand(props.row.id)"
        />
      </q-td>
    </template>
    <template v-slot:body-cell-start_time="props">
      <q-td :props="props">
        <q-input
            dense
            borderless
            type="number"
            style="max-width: 90px"
            :readonly="!!mainStore.task11Retest"
            v-model.number="mainStore.task11CommandData[props.row.id].start_time"
            :debounce="300"
            @mousewheel.prevent
        />
      </q-td>
    </template>
    <template v-slot:body-cell-end_time="props">
      <q-td :props="props">
        <q-input
            dense
            borderless
            type="number"
            style="max-width: 90px"
            :readonly="!!mainStore.task11Retest"
            v-model.number="mainStore.task11CommandData[props.row.id].end_time"
            :debounce="300"
            @mousewheel.prevent
        />
      </q-td>
    </template>
    <template v-slot:body-cell-command="props">
      <q-td :props="props">
        <q-select
          dense
          outlined
          emit-value
          map-options
          style="min-width: 140px; width: 140px"
          :readonly="!!mainStore.task11Retest"
            v-model="mainStore.task11CommandData[props.row.id].command"
          :options="commandOptions"
        />
      </q-td>
    </template>
    <template v-slot:body-cell-duration="props">
      <q-td :props="props">
        {{ utils.toFixed2(props.row.end_time - props.row.start_time) }}
      </q-td>
    </template>
    <template v-slot:body-cell-explanation="props">
      <q-td :props="props">
        <q-input
            dense
            borderless
            type="textarea"
            autogrow
            v-model="mainStore.task11CommandData[props.row.id].explanation"
            :debounce="300"
        />
      </q-td>
    </template>
    <template v-slot:body-cell-delete="props">
      <q-td :props="props">
        <div v-if="mainStore.task11Retest" @click.stop style="min-width: 180px">
          <div class="text-caption">{{ props.row.source_item_id }}</div>
          <q-select dense outlined v-model="mainStore.task11CommandData[props.row.id].retest_status"
            :options="retestOptions" emit-value map-options />
          <q-input dense v-model="mainStore.task11CommandData[props.row.id].retest_note" label="备注 / Notes (optional)" />
        </div>
        <q-btn
          v-if="!mainStore.task11Retest"
          dense
          flat
          round
          color="primary"
          icon="build"
          @click.stop.prevent="handleFix(props.row.id)"
        >
          <q-tooltip>fix</q-tooltip>
        </q-btn>
        <q-btn
          dense
          flat
          round
          color="negative"
          v-if="!mainStore.task11Retest"
          icon="delete"
          @click.stop.prevent="handleDelete(props.row.id)"
        />
      </q-td>
    </template>
  </q-table>
</template>

<script setup>
import { computed } from 'vue'
import { useQuasar } from 'quasar'
import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const q = useQuasar()
const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const retestOptions = [
  { label: '待填写 / Pending', value: '' },
  { label: '已完成 / Completed', value: 'annotated' },
  { label: '记不清 / Cannot remember', value: 'cannot_remember' },
  { label: '无法判断 / Cannot judge', value: 'unable_to_judge' }
]
const commandOptions = [
  { label: 'make a photo', value: 'make a photo' },
  { label: 'record a video', value: 'record a video' }
]

const columns = [
  { name: 'selection', align: 'center', label: '', style: 'width: 48px', headerStyle: 'width: 48px' },
  { name: 'start_time', align: 'center', label: 'start (s)', field: 'start_time', sortable: true, style: 'width: 100px', headerStyle: 'width: 100px' },
  { name: 'end_time', align: 'center', label: 'end (s)', field: 'end_time', sortable: true, style: 'width: 100px', headerStyle: 'width: 100px' },
  { name: 'duration', align: 'center', label: 'duration (s)', style: 'width: 100px', headerStyle: 'width: 100px' },
  { name: 'command', align: 'left', label: 'command', field: 'command', style: 'width: 160px', headerStyle: 'width: 160px' },
  { name: 'explanation', align: 'left', label: 'explanation', field: 'explanation' },
  { name: 'delete', align: 'center', label: '', style: 'width: 92px', headerStyle: 'width: 92px' }
]

const rows = computed(() => {
  const data = mainStore.task11CommandData || []
  // add id for stable key
  return data.map((d, idx) => ({ id: d.id ?? idx, ...d }))
})

const trProps = (props) => {
  const selected = props.row.id === mainStore.selectedCommandItemId
  if (selected) {
    return { class: q.dark.isActive ? 'bg-grey-8' : 'bg-grey-3' }
  }
  return {}
}

const selectCommand = (id) => {
  annotationStore.leftCurrentFrame = utils.time2index(mainStore.task11CommandData[id].start_time)
  annotationStore.rightCurrentFrame = utils.time2index(mainStore.task11CommandData[id].end_time)
}

const handleRowClick = (evt, row) => {
  mainStore.selectedCommandItemId = row.id
  if (typeof row.start_time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.start_time)
  }
  if (typeof row.end_time === 'number') {
    annotationStore.rightCurrentFrame = utils.time2index(row.end_time)
  }
}

// add a new command row from current keyframe selection
const handleAddCommand = () => {
  if (mainStore.task11Retest) return
  // ensure container exists
  if (!Array.isArray(mainStore.task11CommandData)) {
    mainStore.task11CommandData = []
  }
  // must have a loaded video/frames
  if (!annotationStore.video.frames) {
    utils.notify('Please load a video and select a time range first', 'warning')
    return
  }
  const start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  if (!(typeof start === 'number' && typeof end === 'number') || start >= end) {
    utils.notify('Invalid time range: start must be less than end', 'negative')
    return
  }
  // Use array index as id to keep compatibility with table cell bindings
  const id = mainStore.task11CommandData.length
  const newItem = {
    id,
    start_time: start,
    end_time: end,
    command: 'make a photo',
    explanation: '',
    object_list: [] // objects linked to this command: [{ id, frame }]
  }
  mainStore.task11CommandData.push(newItem)
  // select the newly added command
  mainStore.selectedCommandItemId = id
}

// replace start/end time for an existing command with current keyframe selection
const handleFix = (id) => {
  if (mainStore.task11Retest) return
  if (!Array.isArray(mainStore.task11CommandData)) return
  if (id < 0 || id >= mainStore.task11CommandData.length) return
  // must have a loaded video/frames
  if (!annotationStore.video.frames) {
    utils.notify('Please load a video and select a time range first', 'warning')
    return
  }
  const start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  if (!(typeof start === 'number' && typeof end === 'number') || start >= end) {
    utils.notify('Invalid time range: start must be less than end', 'negative')
    return
  }
  mainStore.task11CommandData[id].start_time = start
  mainStore.task11CommandData[id].end_time = end
  // keep row selected (helps users confirm which row was updated)
  mainStore.selectedCommandItemId = id
}

// delete a command and re-index related data
const handleDelete = (id) => {
  if (mainStore.task11Retest) return
  if (!Array.isArray(mainStore.task11CommandData)) return
  if (id < 0 || id >= mainStore.task11CommandData.length) return
  // remove command
  mainStore.task11CommandData.splice(id, 1)
  // re-index ids to keep id === array index
  mainStore.task11CommandData.forEach((item, idx) => {
    item.id = idx
  })
  // rebuild video segments mapping with shifted keys
  const newSegments = {}
  const oldSegments = mainStore.task11VideoSegments || {}
  for (const key in oldSegments) {
    const k = Number(key)
    if (k < id) newSegments[k] = oldSegments[k]
    else if (k > id) newSegments[k - 1] = oldSegments[k]
    // k === id -> drop
  }
  mainStore.task11VideoSegments = newSegments
  // update selected row
  if (mainStore.selectedCommandItemId === id) {
    mainStore.selectedCommandItemId = null
  } else if (typeof mainStore.selectedCommandItemId === 'number' && mainStore.selectedCommandItemId > id) {
    mainStore.selectedCommandItemId -= 1
  }
}
</script>


