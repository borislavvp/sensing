<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 2.2.2 Ranking of Recommendations</h5>
    
    <!-- 语言指示器 -->
    <div v-if="mainStore.recommendationData" class="q-px-md">
      <q-chip :color="mainStore.task222SelectedLanguage === 'en' ? 'blue' : 'orange'" text-color="white">
        <q-icon :name="mainStore.task222SelectedLanguage === 'en' ? 'language' : 'translate'" class="q-mr-xs" />
        {{ mainStore.task222SelectedLanguage === 'en' ? 'English' : 'Chinese' }}
      </q-chip>
    </div>

    <RemainingRetestUpload />
    <KeyframePanel />

    <!-- Video display area -->
    <div class="row justify-center">
      <div class="col-12 col-md">
        <CanvasPanel position="left" />
      </div>
      <ControlPanel v-show="!mainStore.zoom" />
      <div
        class="col-12 col-md"
        v-show="!mainStore.zoom"
      >
        <CanvasPanel position="right" />
      </div>
    </div>

    <!-- Tables area  -->
    <div v-if="hasSelectedScene" class="row q-pa-md">
      <!-- Left: Generated Recommendation List -->
      <div class="col-12 col-md-6 q-pr-md">
        <GeneratedRecommendationTable v-if="mainStore.recommendationData" />
      </div>

      <!-- Right: Accepted Recommendation List and Objects -->
      <div class="col-12 col-md-6 q-pl-md">
        <AcceptedRecommendationTable v-if="mainStore.recommendationData" />
      </div>
    </div>
  </q-card>
</template>

<script setup>
import RemainingRetestUpload from '~/components/RemainingRetestUpload.vue'
import { computed, watch } from 'vue'

import GeneratedRecommendationTable from '~/pages/annotation/components/GeneratedRecommendationTable.vue'
import AcceptedRecommendationTable from '~/pages/annotation/components/AcceptedRecommendationTable.vue'
import CanvasPanel from '~/pages/annotation/CanvasPanel.vue'
import ControlPanel from '~/pages/annotation/ControlPanel.vue'
import KeyframePanel from '~/pages/annotation/KeyframePanel.vue'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'
import { usePreferenceStore } from '~/store/preference.js'

const annotationStore = useAnnotationStore()
const configurationStore = useConfigurationStore()
const preferenceStore = usePreferenceStore()
const mainStore = useMainStore()

const hasSelectedScene = computed(() => {
  return mainStore.recommendationData && mainStore.recommendationData.length > 0 &&
         mainStore.task222SelectedSceneIndex !== null
})

watch(() => mainStore.recommendationData, (newData) => {
  if (!newData || !newData.length) return
  if (mainStore.retestSession?.task === '2.2.2') {
    mainStore.task222AcceptedRecommendations = []
    mainStore.task222SelectedSceneIndex = 0
    mainStore.task222EditingObjectsRecommendationId = []
    return
  }

  const clearedRecs = (mainStore.task222SavedData?.acceptedRecommendations || [])
    .map(r => ({ ...r, selected_for_objects: false }))

  mainStore.task222AcceptedRecommendations = clearedRecs
  mainStore.task222SceneObjectData = mainStore.task222SavedData?.sceneObjectData || {}
  mainStore.task222SceneCompletedStatus = mainStore.task222SavedData?.sceneCompletedStatus || {}
  mainStore.task222SelectedSceneIndex = mainStore.task222SavedData?.selectedSceneIndex ?? null

  mainStore.task222EditingObjectsRecommendationId = []
}, { immediate: true })
</script>