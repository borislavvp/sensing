<template>
  <q-card flat class="q-mt-md">
    
    <q-table
      flat
      bordered
      :rows="objectAnnotations"
      :columns="columns"
      row-key="id"
      :pagination="pagination"
    >
      <template v-slot:top>
        <div class="text-caption text-grey">
          Time Interval: 
          <span v-if="currentRecommendation?.time_interval">
            {{ utils.toFixed2(currentRecommendation.time_interval[0]) }}s - {{ utils.toFixed2(currentRecommendation.time_interval[1]) }}s
          </span>
          <span v-else class="text-negative">No time interval set</span>
        </div>
        <q-space />
      </template>

      <template v-slot:body="props">
        <q-tr :props="props">
          <q-td key="frame" :props="props">
            {{ props.row.frame }}
            <div class="text-caption text-grey">
              {{ utils.toFixed2(utils.index2time(props.row.frame)) }}s
            </div>
          </q-td>
          <q-td key="x" :props="props">
            {{ utils.toFixed2(props.row.x) }}
          </q-td>
          <q-td key="y" :props="props">
            {{ utils.toFixed2(props.row.y) }}
          </q-td>
          <q-td key="width" :props="props">
            {{ utils.toFixed2(props.row.width) }}
          </q-td>
          <q-td key="height" :props="props">
            {{ utils.toFixed2(props.row.height) }}
          </q-td>
          <q-td key="label" :props="props">
            {{ props.row.labelText || props.row.labelId || 'No label' }}
          </q-td>
          <q-td key="color" :props="props">
            <q-icon :color="props.row.color || 'primary'" name="square" size="24px" />
          </q-td>
          <q-td key="instance" :props="props">
            {{ props.row.instance || '-' }}
          </q-td>
          <q-td key="score" :props="props">
            {{ props.row.score ? utils.toFixed2(props.row.score) : '-' }}
          </q-td>
          <q-td key="operation" :props="props">
            <q-btn-group flat>
              <q-btn
                flat
                dense
                icon="edit"
                @click="editObject(props.row)"
              />
              <q-btn
                flat
                dense
                icon="delete"
                color="negative"
                @click="deleteObject(props.row)"
              />
            </q-btn-group>
          </q-td>
        </q-tr>
      </template>
    </q-table>
  </q-card>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { usePreferenceStore } from '~/store/preference.js'
import utils from '~/libs/utils.js'

const props = defineProps({
  recommendationId: {
    type: [String, Number],
    required: true
  },
  recommendationAction: {
    type: String,
    required: true
  }
})

const mainStore = useMainStore()
const annotationStore = useAnnotationStore()
const preferenceStore = usePreferenceStore()

const columns = [
  { name: 'frame', align: 'center', label: 'Frame', field: 'frame' },
  { name: 'x', align: 'center', label: 'X', field: 'x' },
  { name: 'y', align: 'center', label: 'Y', field: 'y' },
  { name: 'width', align: 'center', label: 'Width', field: 'width' },
  { name: 'height', align: 'center', label: 'Height', field: 'height' },
  { name: 'label', align: 'center', label: 'Label', field: 'label' },
  { name: 'color', align: 'center', label: 'Color', field: 'color' },
  { name: 'instance', align: 'center', label: 'Instance', field: 'instance' },
  { name: 'score', align: 'center', label: 'Score', field: 'score' },
  { name: 'operation', align: 'center', label: 'Operation' }
]

const pagination = {
  page: 1,
  rowsPerPage: 5
}

// Get current recommendation
const currentRecommendation = computed(() => {
  return mainStore.task222AcceptedRecommendations.find(rec => rec.id === props.recommendationId)
})

// Get object annotations for this specific recommendation
const objectAnnotations = computed(() => {
  if (!currentRecommendation.value || !currentRecommendation.value.object_list) return []
  
  const allObjects = []
  Object.entries(currentRecommendation.value.object_list).forEach(([frame, objects]) => {
    objects.forEach((obj, index) => {
      allObjects.push({
        id: `${frame}-${index}-${Date.now()}`,
        frame: parseInt(frame),
        ...obj
      })
    })
  })
  
  return allObjects.sort((a, b) => a.frame - b.frame)
})

// Refresh objects list
const refreshObjects = () => {
  mainStore.task222AcceptedRecommendations = [...mainStore.task222AcceptedRecommendations]
}

// Watch for frame changes to auto-refresh
watch(() => annotationStore.leftCurrentFrame, () => {
  refreshObjects()
})

// Watch for recommendation changes
watch(() => currentRecommendation.value?.object_list, () => {
  refreshObjects()
}, { deep: true })

// Edit object
const editObject = (object) => {
  // Set this recommendation as the one being edited
  mainStore.task222EditingObjectsRecommendationId = props.recommendationId
  
  // Navigate to the frame
  annotationStore.leftCurrentFrame = object.frame
  annotationStore.rightCurrentFrame = object.frame
  
  utils.notify(`Navigate to frame ${object.frame} to edit object`, 'info')
}

// Delete object 
const deleteObject = (object) => {
  utils.confirm('Are you sure you want to delete this object?').onOk(() => {
    const recommendation = mainStore.task222AcceptedRecommendations.find(rec => rec.id === props.recommendationId)
    if (recommendation && recommendation.object_list && recommendation.object_list[object.frame]) {
      const index = recommendation.object_list[object.frame].findIndex(
        obj => obj.x === object.x && obj.y === object.y && obj.width === object.width && obj.height === object.height
      )
      if (index !== -1) {
        deleteCanvasObject(object.frame, index)
        
        recommendation.object_list[object.frame].splice(index, 1)
        
        // Remove frame entry if no objects left
        if (recommendation.object_list[object.frame].length === 0) {
          delete recommendation.object_list[object.frame]
        }
        
        refreshObjects()
        utils.notify('Object deleted successfully', 'positive')
      }
    }
  })
}

const deleteCanvasObject = (frame, index) => {
  if (annotationStore.objectAnnotationListMap[frame]) {
    if (index >= 0 && index < annotationStore.objectAnnotationListMap[frame].length) {
      annotationStore.objectAnnotationListMap[frame].splice(index, 1)
    }
  }
}
</script>