<template>
  <q-card
    flat
    class="q-pa-md"
  >
    <div class="text-subtitle1 q-mb-md">Event Details</div>
    <div
      v-if="!selectedEvent"
      class="text-grey-6"
    >
      Please select an event to edit
    </div>
    <div
      v-else
      class="q-gutter-md"
    >
      <!-- Overview -->
      <q-expansion-item
        label="Overview"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-12">
                <q-input
                  v-model.number="selectedEvent.overview.confidence_level"
                  type="number"
                  min="0"
                  max="5"
                  label="Confidence Level (0-5)"
                  filled
                  dense
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Context -->
      <q-expansion-item
        label="Context"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-12">
                <q-input
                  v-model="selectedEvent.context.location"
                  label="Location"
                  filled
                  dense
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedEvent.context.main_activity"
                  label="Main Activity"
                  filled
                  dense
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="participantsText"
                  label="Participants (comma separated)"
                  filled
                  dense
                  @update:model-value="updateParticipants"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="objectsText"
                  label="Objects (comma separated)"
                  filled
                  dense
                  @update:model-value="updateObjects"
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Memory Content -->
      <q-expansion-item
        label="Memory Content"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-12">
                <q-input
                  v-model="selectedEvent.memory_content.vivid_detail"
                  label="Vivid Detail"
                  type="textarea"
                  filled
                  rows="3"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedEvent.memory_content.fuzzy_part"
                  label="Fuzzy Part"
                  type="textarea"
                  filled
                  rows="2"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedEvent.memory_content.fuzzy_reason"
                  label="Fuzzy Reason"
                  type="textarea"
                  filled
                  rows="2"
                />
              </div>
              <div class="col-12">
                <q-input
                  v-model="selectedEvent.memory_content.emotion"
                  label="Emotion"
                  filled
                  dense
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>

      <!-- Memory Quality -->
      <q-expansion-item
        label="Memory Quality"
        default-opened
      >
        <q-card>
          <q-card-section>
            <div class="row q-gutter-md">
              <div class="col-12 col-md-4">
                <q-input
                  v-model.number="selectedEvent.memory_quality.completeness"
                  type="number"
                  min="0"
                  max="5"
                  label="Completeness (0-5)"
                  filled
                  dense
                />
              </div>
              <div class="col-12 col-md-4">
                <q-input
                  v-model.number="selectedEvent.memory_quality.clarity"
                  type="number"
                  min="0"
                  max="5"
                  label="Clarity (0-5)"
                  filled
                  dense
                />
              </div>
              <div class="col-12 col-md-4">
                <q-input
                  v-model.number="selectedEvent.memory_quality.temporal_order_accuracy"
                  type="number"
                  min="0"
                  max="5"
                  label="Temporal Order Accuracy (0-5)"
                  filled
                  dense
                />
              </div>
            </div>
          </q-card-section>
        </q-card>
      </q-expansion-item>
    </div>
  </q-card>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

import { useMainStore } from '~/store/index.js'

const mainStore = useMainStore()

const selectedEvent = computed(() => {
  if (!mainStore.selectedEventId) return null
  return mainStore.task31Events.find((e) => e.event_id === mainStore.selectedEventId)
})

const participantsText = ref('')
const objectsText = ref('')

watch(
  () => selectedEvent.value,
  (event) => {
    if (event) {
      participantsText.value = event.context.participants.join(', ')
      objectsText.value = event.context.objects.join(', ')
    } else {
      participantsText.value = ''
      objectsText.value = ''
    }
  },
  { immediate: true }
)

const updateParticipants = (value) => {
  if (selectedEvent.value) {
    selectedEvent.value.context.participants = value
      .split(',')
      .map((p) => p.trim())
      .filter((p) => p.length > 0)
  }
}

const updateObjects = (value) => {
  if (selectedEvent.value) {
    selectedEvent.value.context.objects = value
      .split(',')
      .map((o) => o.trim())
      .filter((o) => o.length > 0)
  }
}
</script>

