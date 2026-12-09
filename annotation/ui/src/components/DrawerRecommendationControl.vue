<template>
  <div class="q-pt-sm">
    <div class="q-px-md q-pb-sm text-h6">Recommendation</div>
    <div class="q-px-md q-pb-md">
      <q-btn-group
        spread
        flat
      >
        <q-btn
          outline
          icon="file_download"
          @click="showDownloadDialog = true"
          label="Save Ranking"
          :disabled="!hasRecommendationData"
        >
          <q-tooltip v-if="!hasRecommendationData">No recommendation data to download</q-tooltip>
        </q-btn>
      </q-btn-group>
    </div>

    <!-- Download Dialog -->
    <q-dialog v-model="showDownloadDialog">
      <q-card style="min-width: 400px">
        <q-card-section>
          <div class="text-h6">Download Recommendation Ranking</div>
        </q-card-section>

        <q-card-section>
          <q-input
            v-model="downloadFileName"
            label="File Name"
            placeholder="Enter file name"
            hint="File will be saved as .json"
          />
        </q-card-section>

        <q-card-actions align="right">
          <q-btn flat label="Cancel" color="primary" v-close-popup />
          <q-btn flat label="Download" color="primary" @click="handleDownloadRanking" />
        </q-card-actions>
      </q-card>
    </q-dialog>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { exportFile } from 'quasar'

import utils from '~/libs/utils.js'
import { buildRemainingRetestExport } from '~/libs/remainingRetest.mjs'
import { buildRecommendationExport } from '~/libs/recommendationExport.mjs'
import { useMainStore } from '~/store/index.js'

const mainStore = useMainStore()
const showDownloadDialog = ref(false)
const downloadFileName = ref('recommendation_ranking')

const hasRecommendationData = computed(() => {
  return mainStore.recommendationData && mainStore.recommendationData.length > 0
})

const handleDownloadRanking = () => {
  if (!hasRecommendationData.value) {
    utils.notify('No recommendation data available', 'warning')
    return
  }

  // Check if we're in Task 2.2.2
  if (!(mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2')) {
    utils.notify('This functionality is only available for Task 2.2.2', 'warning')
    return
  }

  if (mainStore.retestSession?.task !== '2.2.2' && (!mainStore.task222AcceptedRecommendations || mainStore.task222AcceptedRecommendations.length === 0)) {
    utils.notify('No accepted recommendations to save', 'warning')
    return
  }

  const exportData = mainStore.retestSession?.task === '2.2.2' ? buildRemainingRetestExport(mainStore, {}) : buildRecommendationExport(
    mainStore.recommendationData, mainStore.task222AcceptedRecommendations
  )

  const fileName = mainStore.retestSession?.task === '2.2.2' && downloadFileName.value === 'recommendation_ranking'
    ? mainStore.retestSession.metadata.source_file.replace(/\.json$/i, '') + '_retest'
    : downloadFileName.value.trim() || 'recommendation_ranking'
  const fullFileName = fileName.endsWith('.json') ? fileName : `${fileName}.json`
  
  exportFile(fullFileName, new Blob([JSON.stringify(exportData, null, 2)]), { mimeType: 'application/json' })
  mainStore.drawer = false
  showDownloadDialog.value = false
  downloadFileName.value = 'recommendation_ranking' // 重置文件名
  utils.notify('Ranking saved successfully', 'positive')
}
</script>