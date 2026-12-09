<template>
  <q-table
    dense
    flat
    :rows="mainStore.vqaData"
    row-key="id"
    :columns="columnList"
    :pagination="{ rowsPerPage: 0 }"
    @row-click="handleRowClick"
    :tr-props="trProps"
  >
    <template v-slot:top="props">
      <div class="row items-center full-width">
        <div class="col q-table__title">VQA Segments</div>
        <div v-if="mainStore.retestSession?.task !== '2.1'" class="col-auto">
          <q-btn
            outline
            color="primary"
            size="sm"
            style="margin-top:-6px"
            label="+ command"
            @click="handleAddVQA"
          />
        </div>
      </div>
    </template>
    <template v-slot:body-cell-duration="props">
      <q-td :props="props">
        {{ utils.toFixed2(props.row.end_time - props.row.start_time) }}
      </q-td>
    </template>
    <template v-slot:body-cell-selection="props">
      <q-td :props="props">
        <q-radio
          v-model="mainStore.selectedVQAItemId"
          :val="props.row.id"
          @click.stop="selectCommand(props.row.id)"
          dense
        />
      </q-td>
    </template>
    <template v-slot:body-cell-text="props">
      <q-td :props="props">
        <q-input
          v-model="props.row.text"
          dense
          outlined
          class="vqa-text-input"
          placeholder="请输入问题内容 / Enter the question"
          type="textarea"
          :rows="2"
          autogrow
          @focus="mainStore.selectedVQAItemId = props.row.id"
          @click.stop
          @keydown.stop
          @keyup.stop
        />
      </q-td>
    </template>
    <template v-slot:body-cell-description="props">
      <q-td :props="props">
        <span v-if="props.row.retest_requirements?.expected_response === false" class="text-grey">原来未填 / Not required</span>
        <q-input
          v-if="props.row.retest_requirements?.expected_response !== false"
          :placeholder="props.row.retest_requirements?.expected_response ? '请重填 / Re-enter expected response' : ''"
          v-model="props.row.description"
          dense
          outlined
          class="vqa-text-input"
          type="textarea"
          :rows="2"
          autogrow
          @focus="mainStore.selectedVQAItemId = props.row.id"
          @click.stop
          @keydown.stop
          @keyup.stop
        />
      </q-td>
    </template>
    <template v-slot:body-cell-delete="props">
      <q-td :props="props" style="white-space: normal; vertical-align: top;">
        <div v-if="props.row.retest_requirements" class="text-caption">
          <div :class="props.row.retest_requirements.expected_response ? 'text-primary' : 'text-grey'">
            Expected response：{{ props.row.retest_requirements.expected_response ? '需重填 / Required' : '无需填写 / Not required' }}
          </div>
          <div :class="props.row.retest_requirements.bbox ? 'text-primary' : 'text-grey'">
            Bbox：{{ props.row.retest_requirements.bbox ? '需重画 / Redraw' : '无需框选 / Not required' }}
          </div>
        </div>

        <q-btn
          v-if="mainStore.retestSession?.task !== '2.1'"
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
          v-if="mainStore.retestSession?.task !== '2.1'"
          icon="delete"
          @click.stop.prevent="handleDelete(props.row.id)"
        />
      </q-td>
    </template>
  </q-table>
</template>

<script setup>
import { useQuasar } from 'quasar'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()
const q = useQuasar()

const selectCommand = (id) => {
  annotationStore.leftCurrentFrame = utils.time2index(mainStore.vqaData[id].start_time)
  annotationStore.rightCurrentFrame = utils.time2index(mainStore.vqaData[id].end_time)
}
const handleAddVQA = () => {
  if (mainStore.retestSession?.task === '2.1') return
  // ensure rows array exists
  if (!Array.isArray(mainStore.vqaData)) {
    mainStore.vqaData = []
  }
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
  const id = mainStore.vqaData.length
  const newItem = {
    id,
    start_time: start,
    end_time: end,
    text: '',
    description: '',
    object_list: [] // link objects to this VQA item by pointer [{ id, frame }]
  }
  mainStore.vqaData.push(newItem)
  mainStore.selectedVQAItemId = id
}

const handleDelete = (id) => {
  if (mainStore.retestSession?.task === '2.1') return
  if (!Array.isArray(mainStore.vqaData)) return
  if (id < 0 || id >= mainStore.vqaData.length) return
  // remove selected item
  mainStore.vqaData.splice(id, 1)
  // re-index to keep id === index
  mainStore.vqaData.forEach((item, idx) => {
    item.id = idx
  })
  // update selection
  if (mainStore.selectedVQAItemId === id) {
    mainStore.selectedVQAItemId = null
  } else if (typeof mainStore.selectedVQAItemId === 'number' && mainStore.selectedVQAItemId > id) {
    mainStore.selectedVQAItemId -= 1
  }
}

// replace start/end time for an existing VQA row with current keyframe selection
const handleFix = (id) => {
  if (mainStore.retestSession?.task === '2.1') return
  if (!Array.isArray(mainStore.vqaData)) return
  if (id < 0 || id >= mainStore.vqaData.length) return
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
  mainStore.vqaData[id].start_time = start
  mainStore.vqaData[id].end_time = end
  mainStore.selectedVQAItemId = id
}

const columnList = [
  {
    name: 'selection',
    align: 'center',
    label: '',
    style: 'width: 48px',
    headerStyle: 'width: 48px'
  },
  {
    name: 'start_time',
    align: 'center',
    label: 'start (s)',
    field: 'start_time',
    sortable: true,
    style: 'width: 100px',
    headerStyle: 'width: 100px'
  },
  {
    name: 'end_time',
    align: 'center',
    label: 'end (s)',
    field: 'end_time',
    sortable: true,
    style: 'width: 100px',
    headerStyle: 'width: 100px'
  },
  {
    name: 'duration',
    align: 'center',
    label: 'duration (s)',
    style: 'width: 110px',
    headerStyle: 'width: 110px'
  },
  {
    name: 'text',
    align: 'left',
    label: 'text',
    field: 'text',
    style: 'white-space: normal; min-width: 260px; vertical-align: top;',
    headerStyle: 'min-width: 260px;'
  },
  {
    name: 'description',
    align: 'left',
    label: 'expected response',
    field: 'description',
    style: 'white-space: normal; min-width: 260px; vertical-align: top;',
    headerStyle: 'min-width: 260px;'
  },
  {
    name: 'delete',
    align: 'center',
    label: '',
    field: 'delete',
    style: 'width: 200px; min-width: 180px;',
    headerStyle: 'width: 200px; min-width: 180px;'
  }
]

const trProps = (props) => {
  const selected = props.row.id === mainStore.selectedVQAItemId
  if (selected) {
    return {
      class: q.dark.isActive ? 'bg-grey-8' : 'bg-grey-3'
    }
  }
  return {}
}

const handleRowClick = (evt, row) => {
  // set the selected item id
  mainStore.selectedVQAItemId = row.id

  // set the time frame
  if (typeof row.start_time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.start_time)
  }
  if (typeof row.end_time === 'number') {
    annotationStore.rightCurrentFrame = utils.time2index(row.end_time)
  }
}
</script>

<style scoped>
.vqa-text-input {
  min-width: 240px;
}
</style>
