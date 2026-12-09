<template>
  <q-card
    flat
    class="q-pa-md q-mb-md"
  >
    <div class="row items-center q-mb-md">
      <div class="col text-subtitle1">Short Term Memory</div>
      <div class="col-auto q-gutter-xs">
        <q-btn
          outline
          color="primary"
          icon="add"
          label="add new"
          @click="handleAddNew"
        />
        <q-btn
          outline
          color="primary"
          icon="add"
          label="add from transcript"
          @click="handleAddFromTranscript"
          :disabled="!transcriptData || transcriptData.length === 0"
        />
      </div>
    </div>
    <q-table
      dense
      flat
      :rows="shortTermMemoryList"
      row-key="id"
      :columns="columns"
      :pagination="{ rowsPerPage: 0 }"
      @row-click="handleRowClick"
      :tr-props="trProps"
    >
      <template v-slot:body-cell-memory_unit_id="props">
        <q-td :props="props" class="text-center">
          {{ props.row.memory_unit_id || 'N/A' }}
        </q-td>
      </template>
      <template v-slot:body-cell-label="props">
        <q-td :props="props">
          <q-input
            v-model="props.row.label"
            dense
            borderless
            placeholder="Label"
            @keydown.stop
          />
        </q-td>
      </template>
      <template v-slot:body-cell-start_time="props">
        <q-td :props="props" class="text-center">
          <q-input
            v-model.number="props.row.start_time"
            type="number"
            dense
            borderless
            placeholder="Start (s)"
            style="width: 80px"
            @keydown.stop
            @update:model-value="ensureStartEndTime(props.row)"
          />
        </q-td>
      </template>
      <template v-slot:body-cell-end_time="props">
        <q-td :props="props" class="text-center">
          <q-input
            v-model.number="props.row.end_time"
            type="number"
            dense
            borderless
            placeholder="End (s)"
            style="width: 80px"
            @keydown.stop
            @update:model-value="ensureStartEndTime(props.row)"
          />
        </q-td>
      </template>
      <template v-slot:body-cell-usage_time_start="props">
        <q-td :props="props" class="text-center">
          <q-input
            v-model.number="props.row.usage_time.start_time"
            type="number"
            dense
            borderless
            placeholder="Usage start"
            style="width: 80px"
            @keydown.stop
            @update:model-value="ensureUsageTime(props.row)"
          />
        </q-td>
      </template>
      <template v-slot:body-cell-usage_time_end="props">
        <q-td :props="props" class="text-center">
          <q-input
            v-model.number="props.row.usage_time.end_time"
            type="number"
            dense
            borderless
            placeholder="Usage end"
            style="width: 80px"
            @keydown.stop
            @update:model-value="ensureUsageTime(props.row)"
          />
        </q-td>
      </template>
      <template v-slot:body-cell-event_context="props">
        <q-td :props="props">
          <q-input
            v-model="props.row.event_context"
            type="textarea"
            autogrow
            :min-rows="3"
            dense
            borderless
            placeholder="Event context"
            @keydown.stop
          />
        </q-td>
      </template>
      <template v-slot:body-cell-audio_flag="props">
        <q-td :props="props" class="text-center">
          <q-toggle
            v-model="props.row.audio_flag"
            :true-value="1"
            :false-value="0"
            @update:model-value="handleAudioFlagChange(props.row)"
          />
        </q-td>
      </template>
      <template v-slot:body-cell-object="props">
        <q-td :props="props">
          <div v-if="props.row.object" class="text-caption">
            <div>Frame: {{ props.row.object.frame }} ({{ utils.toFixed2(props.row.object.time || 0) }}s)</div>
            <q-btn
              flat
              dense
              size="xs"
              label="Remove"
              color="negative"
              @click.stop="handleRemoveObject(props.row)"
            />
          </div>
          <span v-else class="text-grey-6 text-caption">在画布上框选（Short-term 模式）</span>
        </q-td>
      </template>
      <template v-slot:body-cell-memory_reason="props">
        <q-td :props="props">
          <q-input
            v-model="props.row.memory_reason"
            dense
            borderless
            placeholder="Memory reason"
            @keydown.stop
          />
        </q-td>
      </template>
      <template v-slot:body-cell-memory_type="props">
        <q-td :props="props">
          <div class="column q-gutter-xs">
            <q-select
              v-model="props.row.memory_type"
              :options="memoryTypeOptions"
              dense
              borderless
              multiple
              emit-value
              map-options
              use-chips
              style="min-width: 200px"
              @update:model-value="handleMemoryTypeChange(props.row)"
            />
            <q-input
              v-if="hasCustomType(props.row.memory_type)"
              v-model="props.row.custom_memory_type"
              dense
              borderless
              placeholder="Enter custom memory type"
              style="min-width: 200px"
              @keydown.stop
            />
          </div>
        </q-td>
      </template>
      <template v-slot:body-cell-importance_score="props">
        <q-td :props="props">
          <q-input
            v-model.number="props.row.importance_score"
            type="number"
            min="1"
            max="5"
            dense
            borderless
            style="width: 60px"
            @keydown.stop
          />
        </q-td>
      </template>
      <template v-slot:body-cell-operation="props">
        <q-td :props="props" auto-width>
          <q-btn
            flat
            dense
            icon="delete"
            color="negative"
            @click.stop="handleDelete(props.row.id)"
          />
        </q-td>
      </template>
    </q-table>
  </q-card>
</template>

<script setup>
import { computed, watch } from 'vue'
import { useQuasar } from 'quasar'

import { ObjectAnnotation } from '~/libs/annotationlib.js'
import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const q = useQuasar()
const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const transcriptData = computed(() => mainStore.task32TranscriptData || [])

const columns = [
  { name: 'memory_unit_id', align: 'center', label: 'Memory Unit ID', field: 'memory_unit_id', sortable: true },
  { name: 'start_time', align: 'center', label: 'Start (s)', field: 'start_time', sortable: true },
  { name: 'end_time', align: 'center', label: 'End (s)', field: 'end_time', sortable: true },
  { name: 'usage_time_start', align: 'center', label: 'Usage Start (s)', field: 'usage_time_start', sortable: true },
  { name: 'usage_time_end', align: 'center', label: 'Usage End (s)', field: 'usage_time_end', sortable: true },
  { name: 'event_context', align: 'left', label: 'Event Context', field: 'event_context' },
  { name: 'memory_reason', align: 'left', label: 'Memory Reason', field: 'memory_reason' },
  { name: 'memory_type', align: 'left', label: 'Memory Type', field: 'memory_type' },
  { name: 'importance_score', align: 'center', label: 'Importance (1-5)', field: 'importance_score' },
  { name: 'audio_flag', align: 'center', label: 'Audio Flag', field: 'audio_flag' },
  { name: 'object', align: 'left', label: 'Object', field: 'object' },
  { name: 'label', align: 'left', label: 'Label', field: 'label' },
  { name: 'operation', align: 'center', label: 'operation', field: 'operation' }
]

const memoryTypeOptions = [
  { label: 'Task Reminder (appointment/schedule)', value: 'task_reminder' },
  { label: 'Harvest (experience/lesson)', value: 'harvest' },
  { label: 'Knowledge (fun facts, interesting sayings)', value: 'knowledge' },
  { label: 'Possibly Useful Info', value: 'possibly_useful_info' },
  { label: 'Permanent Precious Memory', value: 'permanent_precious_memory' },
  { label: 'Custom', value: 'custom' }
]

const shortTermMemoryList = computed(() => {
  const list = mainStore.task32ShortTermMemory || []
  // Ensure all items have usage_time initialized
  return list.map(item => {
    if (!item.usage_time) {
      item.usage_time = {
        start_time: 0,
        end_time: 0
      }
    }
    return item
  })
})

const trProps = (props) => {
  const selected = props.row.id === mainStore.selectedShortTermMemoryId
  if (selected) {
    return { class: q.dark.isActive ? 'bg-grey-8' : 'bg-grey-3' }
  }
  return {}
}

const hasCustomType = (memoryTypes) => {
  return Array.isArray(memoryTypes) && memoryTypes.includes('custom')
}

const handleMemoryTypeChange = (row) => {
  // Initialize custom_memory_type if custom is selected
  if (hasCustomType(row.memory_type) && !row.custom_memory_type) {
    row.custom_memory_type = ''
  }
  // Remove custom_memory_type if custom is deselected
  if (!hasCustomType(row.memory_type)) {
    row.custom_memory_type = ''
  }
}

const handleRowClick = (evt, row) => {
  mainStore.selectedShortTermMemoryId = row.id
  // Use start_time and end_time from transcript for navigation
  if (typeof row.start_time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.start_time)
  }
  if (typeof row.end_time === 'number') {
    annotationStore.rightCurrentFrame = utils.time2index(row.end_time)
  }
}

const ensureUsageTime = (row) => {
  // Ensure usage_time object exists
  if (!row.usage_time) {
    row.usage_time = {
      start_time: 0,
      end_time: 0
    }
  }
  // Ensure values are numbers
  if (typeof row.usage_time.start_time !== 'number') {
    row.usage_time.start_time = 0
  }
  if (typeof row.usage_time.end_time !== 'number') {
    row.usage_time.end_time = 0
  }
}

const ensureStartEndTime = (row) => {
  // Ensure start_time and end_time are numbers
  if (typeof row.start_time !== 'number') {
    row.start_time = 0
  }
  if (typeof row.end_time !== 'number') {
    row.end_time = 0
  }
  // Ensure end_time >= start_time
  if (row.end_time < row.start_time) {
    row.end_time = row.start_time
  }
}

const handleAddNew = () => {
  if (!annotationStore.video.frames) {
    utils.notify('Please load a video first!', 'warning')
    return
  }
  
  // Use current frame positions for default start and end times
  const start = utils.index2time(annotationStore.leftCurrentFrame)
  const end = utils.index2time(annotationStore.rightCurrentFrame)
  
  // If start >= end, use a default duration of 1 second
  const defaultStart = start >= end ? start : start
  const defaultEnd = start >= end ? start + 1 : end
  
  const memoryUnitId = `stm_${Date.now()}${Math.floor(Math.random() * 1000)}`
  const newMemory = {
    id: Date.now() + Math.random(),
    memory_unit_id: memoryUnitId,
    label: '',
    start_time: parseFloat(defaultStart.toFixed(2)),
    end_time: parseFloat(defaultEnd.toFixed(2)),
    usage_time: {
      start_time: 0,
      end_time: 0
    },
    event_context: '',
    memory_reason: '',
    memory_type: [],
    custom_memory_type: '',
    importance_score: 3,
    audio_flag: 0,
    object: null,
    timestamp_created: new Date().toISOString()
  }
  mainStore.task32ShortTermMemory.push(newMemory)
  utils.notify('New short-term memory item added!', 'positive')
}

const handleAddFromTranscript = () => {
  if (!transcriptData.value || transcriptData.value.length === 0) {
    utils.notify('Please upload transcript file first!', 'warning')
    return
  }
  
  // For simplicity, add all transcript items as short term memory
  // User can delete unwanted items later
  let addedCount = 0
  transcriptData.value.forEach((item) => {
    // Check if this item already exists
    const itemStartTime = item.start_time || (item.usage_time && item.usage_time.start_time)
    const itemEndTime = item.end_time || (item.usage_time && item.usage_time.end_time)
    const exists = mainStore.task32ShortTermMemory.some((m) => {
      const mStartTime = m.start_time
      const mEndTime = m.end_time
      return Math.abs(mStartTime - itemStartTime) < 0.1 && 
             Math.abs(mEndTime - itemEndTime) < 0.1
    })
    
    if (!exists) {
      const memoryUnitId = `stm_${Date.now()}${Math.floor(Math.random() * 1000)}`
      const newMemory = {
        id: Date.now() + Math.random(),
        memory_unit_id: memoryUnitId,
        label: '',
        // start_time and end_time from transcript (now editable)
        start_time: itemStartTime || 0,
        end_time: itemEndTime || 0,
        // usage_time needs to be filled by user (editable)
        usage_time: {
          start_time: 0,
          end_time: 0
        },
        event_context: item.original_text || item.text || item.explanation || item.command || '',
        memory_reason: '',
        memory_type: [],
        custom_memory_type: '',
        importance_score: 3,
        audio_flag: 0,
        object: null,
        timestamp_created: new Date().toISOString()
      }
      mainStore.task32ShortTermMemory.push(newMemory)
      addedCount++
    }
  })
  
  if (addedCount > 0) {
    utils.notify(`Added ${addedCount} items from transcript!`, 'positive')
  } else {
    utils.notify('All transcript items already exist in short-term memory.', 'info')
  }
}

const handleAudioFlagChange = (row) => {
  // Ensure audio_flag is 0 or 1
  row.audio_flag = row.audio_flag ? 1 : 0
}

const handleRemoveObject = (row) => {
  // Get the object info before removing
  const objectToRemove = row.object
  
  // Remove from short term memory
  row.object = null
  
  // Delete from canvas (objectAnnotationListMap)
  if (objectToRemove && objectToRemove.frame !== undefined && objectToRemove.frame !== null) {
    const frame = objectToRemove.frame
    const frameObjects = annotationStore.objectAnnotationListMap[frame] || []
    const bbox = objectToRemove.bbox || []
    if (bbox.length >= 4) {
      const [x1, y1, x2, y2] = bbox
      const width = x2 - x1
      const height = y2 - y1
      for (let i = frameObjects.length - 1; i >= 0; i--) {
        const canvasObj = frameObjects[i]
        const dx = Math.abs(canvasObj.x - x1)
        const dy = Math.abs(canvasObj.y - y1)
        const dw = Math.abs(canvasObj.width - width)
        const dh = Math.abs(canvasObj.height - height)
        if (dx < 50 && dy < 50 && dw < 50 && dh < 50) {
          frameObjects.splice(i, 1)
          break
        }
      }
    }
  }
  
  utils.notify('Object removed!', 'positive')
}

const handleDelete = (id) => {
  utils.confirm('Are you sure to delete this memory?').onOk(() => {
    mainStore.task32ShortTermMemory = mainStore.task32ShortTermMemory.filter((m) => m.id !== id)
    if (mainStore.selectedShortTermMemoryId === id) {
      mainStore.selectedShortTermMemoryId = null
    }
  })
}

// Load short-term item's object onto canvas for display when selecting item
watch(
  () => [mainStore.selectedShortTermMemoryId, mainStore.task32DrawingTarget],
  () => {
    if (mainStore.task32DrawingTarget !== 'short-term' || !mainStore.selectedShortTermMemoryId) return
    const stmItem = mainStore.task32ShortTermMemory.find((m) => m.id === mainStore.selectedShortTermMemoryId)
    if (!stmItem?.object?.bbox) return
    const frame = stmItem.object.frame
    if (!annotationStore.objectAnnotationListMap[frame]) annotationStore.objectAnnotationListMap[frame] = []
    const [x1, y1, x2, y2] = stmItem.object.bbox
    const exists = annotationStore.objectAnnotationListMap[frame].some(
      (o) => Math.abs(o.x - x1) < 5 && Math.abs(o.y - y1) < 5
    )
    if (!exists) {
      const ann = new ObjectAnnotation(x1, y1, x2 - x1, y2 - y1)
      ann.color = '#2196F3'
      annotationStore.objectAnnotationListMap[frame].push(ann)
    }
  }
)
</script>

