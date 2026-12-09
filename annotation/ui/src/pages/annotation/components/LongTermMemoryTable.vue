<template>
  <q-card
    flat
    class="q-pa-md"
  >
    <div class="row items-center q-mb-md">
      <div class="col text-subtitle1">Long Term Memory</div>
    </div>
    <q-tabs
      v-model="activeTab"
      dense
      class="text-grey"
      active-color="primary"
      indicator-color="primary"
      align="justify"
      narrow-indicator
    >
      <q-tab
        name="events"
        label="Events"
      />
      <q-tab
        name="audio_info"
        label="Audio Info"
      />
      <q-tab
        name="objects"
        label="Objects"
      />
    </q-tabs>

    <q-separator />

    <q-tab-panels
      v-model="activeTab"
      animated
    >
      <!-- Events Tab -->
      <q-tab-panel name="events">
        <div class="row items-center q-mb-md">
          <div class="col text-subtitle2">Events</div>
          <div class="col-auto">
            <q-btn
              outline
              color="primary"
              icon="add"
              label="add event"
              @click="handleAddEvent"
            />
          </div>
        </div>
        <q-table
          dense
          flat
          :rows="eventsList"
          row-key="id"
          :columns="eventColumns"
          :pagination="{ rowsPerPage: 0 }"
          @row-click="handleEventRowClick"
          :tr-props="eventTrProps"
        >
          <template v-slot:body-cell-event_id="props">
            <q-td :props="props" class="text-center">
              {{ props.row.event_id }}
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
              {{ utils.toFixed2(props.row.start_time) }}
            </q-td>
          </template>
          <template v-slot:body-cell-end_time="props">
            <q-td :props="props" class="text-center">
              {{ utils.toFixed2(props.row.end_time) }}
            </q-td>
          </template>
          <template v-slot:body-cell-event_context="props">
            <q-td :props="props">
              <q-input
                v-model="props.row.event_context"
                dense
                borderless
                placeholder="Event context"
                @keydown.stop
              />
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
                @click.stop="handleDeleteEvent(props.row.id)"
              />
            </q-td>
          </template>
        </q-table>
      </q-tab-panel>

      <!-- Audio Info Tab -->
      <q-tab-panel name="audio_info">
        <div class="row items-center q-mb-md">
          <div class="col text-subtitle2">Audio Info</div>
          <div class="col-auto">
            <q-btn
              outline
              color="primary"
              icon="add"
              label="add audio info"
              @click="handleAddAudioInfo"
            />
          </div>
        </div>
        <q-table
          dense
          flat
          :rows="audioInfoList"
          row-key="id"
          :columns="audioInfoColumns"
          :pagination="{ rowsPerPage: 0 }"
          @row-click="handleAudioInfoRowClick"
          :tr-props="audioInfoTrProps"
        >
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
              {{ utils.toFixed2(props.row.start_time) }}
            </q-td>
          </template>
          <template v-slot:body-cell-end_time="props">
            <q-td :props="props" class="text-center">
              {{ utils.toFixed2(props.row.end_time) }}
            </q-td>
          </template>
          <template v-slot:body-cell-info_context="props">
            <q-td :props="props">
              <q-input
                v-model="props.row.info_context"
                dense
                borderless
                placeholder="Info context"
                @keydown.stop
              />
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
                @click.stop="handleDeleteAudioInfo(props.row.id)"
              />
            </q-td>
          </template>
        </q-table>
      </q-tab-panel>

      <!-- Objects Tab -->
      <q-tab-panel name="objects">
        <div class="text-subtitle2 q-mb-md">
          Objects (annotate objects on canvas, they will appear here)
        </div>
        <q-table
          dense
          flat
          :rows="objectsList"
          row-key="object_id"
          :columns="objectColumns"
          :pagination="{ rowsPerPage: 0 }"
          @row-click="handleObjectRowClick"
          :tr-props="objectTrProps"
        >
          <template v-slot:body-cell-object_id="props">
            <q-td :props="props" class="text-center">
              {{ props.row.object_id }}
            </q-td>
          </template>
          <template v-slot:body-cell-frame="props">
            <q-td :props="props" class="text-center">
              {{ props.row.frame }}
            </q-td>
          </template>
          <template v-slot:body-cell-time="props">
            <q-td :props="props" class="text-center">
              {{ utils.toFixed2(props.row.time) }}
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
                @click.stop="handleDeleteObject(props.row.object_id)"
              />
            </q-td>
          </template>
        </q-table>
      </q-tab-panel>
    </q-tab-panels>
  </q-card>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useQuasar } from 'quasar'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const q = useQuasar()
const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const activeTab = ref('events')

const memoryTypeOptions = [
  { label: 'Task Reminder (appointment/schedule)', value: 'task_reminder' },
  { label: 'Harvest (experience/lesson)', value: 'harvest' },
  { label: 'Knowledge (fun facts, interesting sayings)', value: 'knowledge' },
  { label: 'Possibly Useful Info', value: 'possibly_useful_info' },
  { label: 'Permanent Precious Memory', value: 'permanent_precious_memory' },
  { label: 'Custom', value: 'custom' }
]

const eventColumns = [
  { name: 'event_id', align: 'center', label: 'Event ID', field: 'event_id', sortable: true },
  { name: 'label', align: 'left', label: 'Label', field: 'label' },
  { name: 'start_time', align: 'center', label: 'start (s)', field: 'start_time', sortable: true },
  { name: 'end_time', align: 'center', label: 'end (s)', field: 'end_time', sortable: true },
  { name: 'event_context', align: 'left', label: 'Event Context', field: 'event_context' },
  { name: 'memory_reason', align: 'left', label: 'Memory Reason', field: 'memory_reason' },
  { name: 'memory_type', align: 'left', label: 'Memory Type', field: 'memory_type' },
  { name: 'importance_score', align: 'center', label: 'Importance (1-5)', field: 'importance_score' },
  { name: 'operation', align: 'center', label: 'operation', field: 'operation' }
]

const audioInfoColumns = [
  { name: 'label', align: 'left', label: 'Label', field: 'label' },
  { name: 'start_time', align: 'center', label: 'start (s)', field: 'start_time', sortable: true },
  { name: 'end_time', align: 'center', label: 'end (s)', field: 'end_time', sortable: true },
  { name: 'info_context', align: 'left', label: 'Info Context', field: 'info_context' },
  { name: 'memory_reason', align: 'left', label: 'Memory Reason', field: 'memory_reason' },
  { name: 'memory_type', align: 'left', label: 'Memory Type', field: 'memory_type' },
  { name: 'importance_score', align: 'center', label: 'Importance (1-5)', field: 'importance_score' },
  { name: 'operation', align: 'center', label: 'operation', field: 'operation' }
]

const objectColumns = [
  { name: 'object_id', align: 'center', label: 'Object ID', field: 'object_id', sortable: true },
  { name: 'frame', align: 'center', label: 'Frame', field: 'frame', sortable: true },
  { name: 'time', align: 'center', label: 'Time (s)', field: 'time', sortable: true },
  { name: 'label', align: 'left', label: 'Label', field: 'label' },
  { name: 'memory_reason', align: 'left', label: 'Memory Reason', field: 'memory_reason' },
  { name: 'memory_type', align: 'left', label: 'Memory Type', field: 'memory_type' },
  { name: 'importance_score', align: 'center', label: 'Importance (1-5)', field: 'importance_score' },
  { name: 'operation', align: 'center', label: 'operation', field: 'operation' }
]

const eventsList = computed(() => {
  const longTermMemory = mainStore.task32LongTermMemory[0] || {}
  return longTermMemory.events || []
})

const audioInfoList = computed(() => {
  const longTermMemory = mainStore.task32LongTermMemory[0] || {}
  return longTermMemory.audio_info || []
})

const objectsList = computed(() => {
  const longTermMemory = mainStore.task32LongTermMemory[0] || {}
  return longTermMemory.objects || []
})

const handleAddEvent = () => {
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
  
  if (mainStore.task32LongTermMemory.length === 0) {
    mainStore.task32LongTermMemory.push({
      events: [],
      audio_info: [],
      objects: []
    })
  }
  
  const eventId = Date.now()
  const newEvent = {
    id: Date.now() + Math.random(),
    event_id: eventId,
    label: '',
    start_time: parseFloat(start.toFixed(2)),
    end_time: parseFloat(end.toFixed(2)),
    event_context: '',
    memory_reason: '',
    memory_type: [],
    custom_memory_type: '',
    importance_score: 3,
    timestamp_created: new Date().toISOString()
  }
  mainStore.task32LongTermMemory[0].events.push(newEvent)
  utils.notify('Event added!', 'positive')
}

const handleDeleteEvent = (id) => {
  utils.confirm('Are you sure to delete this event?').onOk(() => {
    if (mainStore.task32LongTermMemory[0] && mainStore.task32LongTermMemory[0].events) {
      mainStore.task32LongTermMemory[0].events = mainStore.task32LongTermMemory[0].events.filter((e) => e.id !== id)
      if (mainStore.selectedLongTermEventId === id) {
        mainStore.selectedLongTermEventId = null
      }
    }
  })
}

const handleAddAudioInfo = () => {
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
  
  if (mainStore.task32LongTermMemory.length === 0) {
    mainStore.task32LongTermMemory.push({
      events: [],
      audio_info: [],
      objects: []
    })
  }
  
  const newAudioInfo = {
    id: Date.now() + Math.random(),
    label: '',
    start_time: parseFloat(start.toFixed(2)),
    end_time: parseFloat(end.toFixed(2)),
    info_context: '',
    memory_reason: '',
    memory_type: [],
    custom_memory_type: '',
    importance_score: 3,
    timestamp_created: new Date().toISOString()
  }
  mainStore.task32LongTermMemory[0].audio_info.push(newAudioInfo)
  utils.notify('Audio info added!', 'positive')
}

const handleDeleteAudioInfo = (id) => {
  utils.confirm('Are you sure to delete this audio info?').onOk(() => {
    if (mainStore.task32LongTermMemory[0] && mainStore.task32LongTermMemory[0].audio_info) {
      mainStore.task32LongTermMemory[0].audio_info = mainStore.task32LongTermMemory[0].audio_info.filter((a) => a.id !== id)
      if (mainStore.selectedLongTermAudioInfoId === id) {
        mainStore.selectedLongTermAudioInfoId = null
      }
    }
  })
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

// Row click handlers and trProps for highlighting
const eventTrProps = (props) => {
  const selected = props.row.id === mainStore.selectedLongTermEventId
  if (selected) {
    return { class: q.dark.isActive ? 'bg-grey-8' : 'bg-grey-3' }
  }
  return {}
}

const audioInfoTrProps = (props) => {
  const selected = props.row.id === mainStore.selectedLongTermAudioInfoId
  if (selected) {
    return { class: q.dark.isActive ? 'bg-grey-8' : 'bg-grey-3' }
  }
  return {}
}

const objectTrProps = (props) => {
  const selected = props.row.object_id === mainStore.selectedLongTermObjectId
  if (selected) {
    return { class: q.dark.isActive ? 'bg-grey-8' : 'bg-grey-3' }
  }
  return {}
}

const handleEventRowClick = (evt, row) => {
  mainStore.selectedLongTermEventId = row.id
  if (typeof row.start_time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.start_time)
  }
  if (typeof row.end_time === 'number') {
    annotationStore.rightCurrentFrame = utils.time2index(row.end_time)
  }
}

const handleAudioInfoRowClick = (evt, row) => {
  mainStore.selectedLongTermAudioInfoId = row.id
  if (typeof row.start_time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.start_time)
  }
  if (typeof row.end_time === 'number') {
    annotationStore.rightCurrentFrame = utils.time2index(row.end_time)
  }
}

const handleObjectRowClick = (evt, row) => {
  mainStore.selectedLongTermObjectId = row.object_id
  if (typeof row.frame === 'number') {
    annotationStore.leftCurrentFrame = row.frame
    annotationStore.rightCurrentFrame = row.frame
  } else if (typeof row.time === 'number') {
    annotationStore.leftCurrentFrame = utils.time2index(row.time)
    annotationStore.rightCurrentFrame = utils.time2index(row.time)
  }
}

const handleDeleteObject = (objectId) => {
  utils.confirm('Are you sure to delete this object?').onOk(() => {
    if (mainStore.task32LongTermMemory[0] && mainStore.task32LongTermMemory[0].objects) {
      // Find the object to be deleted to get its frame and bbox
      const objectToDelete = mainStore.task32LongTermMemory[0].objects.find((o) => o.object_id === objectId)
      
      if (objectToDelete) {
        // Delete corresponding bounding box from canvas
        const frame = objectToDelete.frame
        if (frame !== undefined && frame !== null && annotationStore.objectAnnotationListMap[frame]) {
          const frameObjects = annotationStore.objectAnnotationListMap[frame]
          const bbox = objectToDelete.bbox || []
          
          if (bbox.length >= 4) {
            // Match by bbox position (within 50 pixels tolerance)
            const [x1, y1, x2, y2] = bbox
            const width = x2 - x1
            const height = y2 - y1
            
            // Find and remove matching object from canvas
            for (let i = frameObjects.length - 1; i >= 0; i--) {
              const canvasObj = frameObjects[i]
              const dx = Math.abs(canvasObj.x - x1)
              const dy = Math.abs(canvasObj.y - y1)
              const dw = Math.abs(canvasObj.width - width)
              const dh = Math.abs(canvasObj.height - height)
              
              // If position matches (within tolerance), remove it
              if (dx < 50 && dy < 50 && dw < 50 && dh < 50) {
                frameObjects.splice(i, 1)
                break
              }
            }
          }
        }
      }
      
      // Remove from long term memory
      mainStore.task32LongTermMemory[0].objects = mainStore.task32LongTermMemory[0].objects.filter((o) => o.object_id !== objectId)
      if (mainStore.selectedLongTermObjectId === objectId) {
        mainStore.selectedLongTermObjectId = null
      }
      
      // Also remove references to this object from short term memory
      if (mainStore.task32ShortTermMemory && Array.isArray(mainStore.task32ShortTermMemory)) {
        mainStore.task32ShortTermMemory.forEach((stm) => {
          if (stm.object && stm.object.object_id === objectId) {
            stm.object = null
          }
        })
      }
    }
  })
}

// Track the count of objects per frame to detect new additions
const previousObjectCounts = new Map() // frame -> count

// Reset counts when switching to long-term so sync has correct baseline
watch(
  () => mainStore.task32DrawingTarget,
  (target) => {
    if (target === 'long-term') {
      previousObjectCounts.clear()
      // Re-initialize from current state
      Object.entries(annotationStore.objectAnnotationListMap || {}).forEach(([frameStr, objects]) => {
        previousObjectCounts.set(parseInt(frameStr), objects.length)
      })
    }
  }
)

// Watch for new object annotations and add them to long term memory
// Only when drawing target is long-term
watch(
  () => annotationStore.objectAnnotationListMap,
  (newObjectMap) => {
    if (mainStore.selectedTask === 'Task 3.2 memory agent' &&
        annotationStore.mode === 'object' &&
        mainStore.task32DrawingTarget === 'long-term') {
      // Initialize long term memory if needed
      if (mainStore.task32LongTermMemory.length === 0) {
        mainStore.task32LongTermMemory.push({
          events: [],
          audio_info: [],
          objects: []
        })
      }
      
      const ltm = mainStore.task32LongTermMemory[0]
      if (!ltm.objects) {
        ltm.objects = []
      }
      
      // Sync objects from canvas to long term memory
      Object.entries(newObjectMap).forEach(([frameStr, objects]) => {
        const frame = parseInt(frameStr)
        const time = utils.index2time(frame)
        const currentCount = objects.length
        const previousCount = previousObjectCounts.get(frame) || 0
        
        // Only process if object count increased (new object added)
        if (currentCount > previousCount) {
          // Find the new object(s) - they are the ones not yet in long term memory
          objects.forEach((obj) => {
            // Check if this object already exists in long term memory
            // Match by frame and approximate position (within 20 pixels tolerance)
            const existingObj = ltm.objects.find(
              (o) => o.frame === frame && 
                     Math.abs(o.bbox[0] - obj.x) < 20 && 
                     Math.abs(o.bbox[1] - obj.y) < 20 &&
                     Math.abs((o.bbox[2] - o.bbox[0]) - obj.width) < 20 &&
                     Math.abs((o.bbox[3] - o.bbox[1]) - obj.height) < 20
            )
            
            if (!existingObj) {
              // This is a new object, add it to long term memory
              const objectId = `obj_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
              const newObject = {
                object_id: objectId,
                label: '',
                memory_reason: '',
                memory_type: [],
                custom_memory_type: '',
                importance_score: 3,
                bbox: [obj.x, obj.y, obj.x + obj.width, obj.y + obj.height],
                frame: frame,
                time: parseFloat(time.toFixed(2)),
                timestamp_created: new Date().toISOString()
              }
              ltm.objects.push(newObject)
            } else {
              // Object exists, update its bbox in case it was moved
              existingObj.bbox = [obj.x, obj.y, obj.x + obj.width, obj.y + obj.height]
            }
          })
        } else if (currentCount === previousCount) {
          // Object count unchanged, just update bboxes for existing objects
          objects.forEach((obj) => {
            const existingObj = ltm.objects.find(
              (o) => o.frame === frame && 
                     Math.abs(o.bbox[0] - obj.x) < 50 && 
                     Math.abs(o.bbox[1] - obj.y) < 50 &&
                     Math.abs((o.bbox[2] - o.bbox[0]) - obj.width) < 50 &&
                     Math.abs((o.bbox[3] - o.bbox[1]) - obj.height) < 50
            )
            if (existingObj) {
              // Update bbox to reflect current position
              existingObj.bbox = [obj.x, obj.y, obj.x + obj.width, obj.y + obj.height]
            }
          })
        } else {
          // Object count decreased, some objects were deleted
          // Remove objects from long term memory that no longer exist
          const remainingObjects = objects.map(obj => ({
            x: obj.x,
            y: obj.y,
            width: obj.width,
            height: obj.height
          }))
          
          ltm.objects = ltm.objects.filter(obj => {
            if (obj.frame !== frame) return true // Keep objects from other frames
            
            // Check if this object still exists in canvas
            const stillExists = remainingObjects.some(canvasObj => {
              const dx = Math.abs(obj.bbox[0] - canvasObj.x)
              const dy = Math.abs(obj.bbox[1] - canvasObj.y)
              const dw = Math.abs((obj.bbox[2] - obj.bbox[0]) - canvasObj.width)
              const dh = Math.abs((obj.bbox[3] - obj.bbox[1]) - canvasObj.height)
              return dx < 50 && dy < 50 && dw < 50 && dh < 50
            })
            
            return stillExists
          })
        }
        
        // Update the count for this frame
        previousObjectCounts.set(frame, currentCount)
      })
      
      // Clean up: remove counts for frames that no longer exist
      const currentFrames = new Set(Object.keys(newObjectMap).map(f => parseInt(f)))
      for (const frame of previousObjectCounts.keys()) {
        if (!currentFrames.has(frame)) {
          previousObjectCounts.delete(frame)
        }
      }
    }
  },
  { deep: true }
)
</script>

