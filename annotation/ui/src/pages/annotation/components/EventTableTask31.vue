<template>
  <q-card
    flat
    class="q-pa-md q-mb-md"
  >
    <div class="row items-center q-mb-md">
      <div class="col text-subtitle1">Events</div>
      <div class="col-auto">
        <q-btn
          outline
          color="primary"
          icon="add"
          label="confirm event"
          @click="handleConfirm"
        />
      </div>
    </div>
    <q-table
      dense
      flat
      :rows="eventList"
      row-key="event_id"
      :columns="columns"
      :pagination="{ rowsPerPage: 0 }"
    >
      <template v-slot:body="props">
        <q-tr
          :props="props"
          :class="{ 'bg-blue-1': props.row.event_id === mainStore.selectedEventId }"
          @click="handleSelectEvent(props.row.event_id)"
        >
          <q-td auto-width>
            <q-radio
              :model-value="mainStore.selectedEventId"
              :val="props.row.event_id"
              @update:model-value="handleSelectEvent"
            />
          </q-td>
          <q-td class="text-center">{{ props.row.event_id }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.start_time) }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.end_time) }}</q-td>
          <q-td class="text-center">{{ utils.toFixed2(props.row.end_time - props.row.start_time) }}</q-td>
          <q-td auto-width>
            <q-btn
              flat
              dense
              icon="delete"
              color="negative"
              @click.stop="handleDelete(props.row.event_id)"
            />
          </q-td>
        </q-tr>
      </template>
    </q-table>
  </q-card>
</template>

<script setup>
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const columns = [
  { name: 'select', align: 'center', label: '', field: 'select' },
  { name: 'event_id', align: 'center', label: 'Event ID', field: 'event_id', sortable: true },
  { name: 'start_time', align: 'center', label: 'start (s)', field: 'start_time', sortable: true },
  { name: 'end_time', align: 'center', label: 'end (s)', field: 'end_time', sortable: true },
  { name: 'duration', align: 'center', label: 'duration (s)', field: 'duration', sortable: true },
  { name: 'operation', align: 'center', label: 'operation', field: 'operation' }
]

const eventList = computed(() => {
  return mainStore.task31Events || []
})

const handleConfirm = () => {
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
  const eventId = mainStore.task31Events.length > 0 
    ? Math.max(...mainStore.task31Events.map(e => e.event_id)) + 1 
    : 1
  const newEvent = {
    event_id: eventId,
    start_time: parseFloat(start.toFixed(2)),
    end_time: parseFloat(end.toFixed(2)),
    overview: {
      confidence_level: 0
    },
    context: {
      location: '',
      participants: [],
      main_activity: '',
      objects: []
    },
    memory_content: {
      vivid_detail: '',
      fuzzy_part: '',
      fuzzy_reason: '',
      emotion: ''
    },
    memory_quality: {
      completeness: 0,
      clarity: 0,
      temporal_order_accuracy: 0
    },
    timestamp_created: new Date().toISOString()
  }
  mainStore.task31Events.push(newEvent)
  // Auto-select the new event
  handleSelectEvent(newEvent.event_id)
  utils.notify('Event confirmed!', 'positive')
}

const handleSelectEvent = (eventId) => {
  if (eventId) {
    mainStore.selectedEventId = eventId
    const event = mainStore.task31Events.find((e) => e.event_id === eventId)
    if (event) {
      // Jump to the event's start time
      annotationStore.leftCurrentFrame = utils.time2index(event.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(event.end_time)
    }
  }
}

const handleDelete = (eventId) => {
  utils.confirm('Are you sure to delete this event?').onOk(() => {
    mainStore.task31Events = mainStore.task31Events.filter((e) => e.event_id !== eventId)
    if (mainStore.selectedEventId === eventId) {
      mainStore.selectedEventId = null
    }
  })
}
</script>

