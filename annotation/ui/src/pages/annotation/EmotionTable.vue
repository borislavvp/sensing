<template>
  <q-table
    dense
    flat
    :rows="filteredEmotionList"
    row-key="id"
    :columns="columnList"
    :pagination="{ rowsPerPage: 0 }"
  >
    <template v-slot:top="props">
      <div class="col-6 q-table__title">Emotions</div>
      <div v-if="mainStore.task12Retest" class="text-caption">
        原情绪条数 / Original emotion count: {{ filteredEmotionList.length }} · 请填下方空白行，条数固定 / Fill in the blank rows below; the count is fixed.
      </div>
      <q-space></q-space>
      <q-btn-group v-if="!mainStore.task12Retest" flat>
        <q-btn
          size="sm"
          outline
          icon="add"
          label="add"
          @click="handleAdd"
        >
          <q-tooltip>add new emotion</q-tooltip>
        </q-btn>
        <q-btn
          size="sm"
          outline
          icon="clear_all"
          label="clear"
          @click="handleClearAll"
        >
          <q-tooltip>Bulk clear all emotions</q-tooltip>
        </q-btn>
      </q-btn-group>
    </template>
    <template v-slot:body="props">
      <q-tr>
        <q-td>
          <div class="row q-gutter-xs">
            <q-select
              v-model="props.row.label"
              :options="emotionLabelOptions"
              dense
              options-dense
              borderless
              emit-value
              map-options
              style="flex: 1"
              @update:model-value="handleLabelChange(props.row)"
            >
              <template v-slot:option="scope">
                <q-item v-bind="scope.itemProps">
                  <q-item-section>
                    <q-item-label>{{ scope.opt.label }}</q-item-label>
                  </q-item-section>
                </q-item>
              </template>
              <template v-slot:selected>
                {{ emotionLabelMap[props.row.label] || props.row.label }}
              </template>
            </q-select>
            <q-input
              v-if="props.row.label === 'other'"
              v-model="props.row.customLabel"
              dense
              borderless
              placeholder="Enter custom emotion"
              style="flex: 1"
            ></q-input>
          </div>
        </q-td>
        <q-td>
          <q-select
            v-model="props.row.level"
            :options="levelOptions"
            dense
            options-dense
            borderless
            emit-value
            map-options
          ></q-select>
        </q-td>
        <q-td>
          <q-input
            v-model="props.row.description"
            dense
            borderless
            type="text"
            placeholder="Enter description"
          ></q-input>
        </q-td>
        <q-td auto-width>
          <q-btn-group
            spread
            flat
          >
            <q-btn
              flat
              dense
              v-if="!mainStore.task12Retest"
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
import { computed, ref } from 'vue'

import { EmotionAnnotation } from '~/libs/annotationlib.js'
import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

// Filter emotions for current selected segment
const filteredEmotionList = computed(() => {
  if (!mainStore.selectedSegmentId) {
    return []
  }
  return annotationStore.emotionAnnotationList.filter(
    (emotion) => emotion.segmentId === mainStore.selectedSegmentId
  )
})

const columnList = [
  {
    name: 'label',
    align: 'center',
    label: 'label',
    field: 'label'
  },
  {
    name: 'level',
    align: 'center',
    label: 'level',
    field: 'level'
  },
  {
    name: 'description',
    align: 'center',
    label: 'description',
    field: 'description'
  },
  {
    name: 'operation',
    align: 'center',
    label: 'operation',
    field: 'operation'
  }
]

// Emotion label mapping with Chinese translation
const emotionLabelMap = {
  'Joy': 'Joy（快乐）',
  'Surprise': 'Surprise（惊讶）',
  'Achievement': 'Achievement（成就感）',
  'Social Connection': 'Social Connection（社交连接）',
  'Relaxation': 'Relaxation（放松）',
  'Stress': 'Stress（压力）',
  'Disappointment': 'Disappointment（失望）',
  'Boring': 'Boring（无聊）',
  'Awkward': 'Awkward（尴尬）',
  'other': 'other（其他）'
}

const emotionLabelOptions = [
  { label: emotionLabelMap['Joy'], value: 'Joy' },
  { label: emotionLabelMap['Surprise'], value: 'Surprise' },
  { label: emotionLabelMap['Achievement'], value: 'Achievement' },
  { label: emotionLabelMap['Social Connection'], value: 'Social Connection' },
  { label: emotionLabelMap['Relaxation'], value: 'Relaxation' },
  { label: emotionLabelMap['Stress'], value: 'Stress' },
  { label: emotionLabelMap['Disappointment'], value: 'Disappointment' },
  { label: emotionLabelMap['Boring'], value: 'Boring' },
  { label: emotionLabelMap['Awkward'], value: 'Awkward' },
  { label: emotionLabelMap['other'], value: 'other' }
]

const levelOptions = [
  { label: '1', value: 1 },
  { label: '2', value: 2 },
  { label: '3', value: 3 },
  { label: '4', value: 4 },
  { label: '5', value: 5 }
]

const handleAdd = () => {
  if (mainStore.task12Retest) return
  if (!mainStore.selectedSegmentId) {
    utils.notify('Please select a segment first!', 'warning')
    return
  }
  const emotion = mainStore.task12Retest
    ? new EmotionAnnotation(null, null, '')
    : new EmotionAnnotation('Joy', 1, '')
  emotion.customLabel = ''
  emotion.id = Date.now() + Math.random() // Generate unique ID
  emotion.segmentId = mainStore.selectedSegmentId // Associate with current segment
  annotationStore.emotionAnnotationList.push(emotion)
}

const handleClearAll = () => {
  if (mainStore.task12Retest) return
  if (filteredEmotionList.value.length !== 0) {
    utils.confirm('Are you sure to delete ALL emotions in this segment?').onOk(() => {
      // Remove only emotions for current segment
      annotationStore.emotionAnnotationList = annotationStore.emotionAnnotationList.filter(
        (emotion) => emotion.segmentId !== mainStore.selectedSegmentId
      )
    })
  } else {
    utils.notify('There are no emotions in this segment!', 'warning')
  }
}

const handleLabelChange = (row) => {
  // When label changes to 'other', initialize customLabel if not exists
  if (row.label === 'other' && !row.customLabel) {
    row.customLabel = ''
  }
}

const handleDelete = (row) => {
  if (mainStore.task12Retest) return
  utils.confirm('Are you sure to delete this emotion?').onOk(() => {
    for (let i in annotationStore.emotionAnnotationList) {
      if (annotationStore.emotionAnnotationList[i] === row) {
        annotationStore.emotionAnnotationList.splice(i, 1)
      }
    }
  })
}
</script>

