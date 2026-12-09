<template>
  <div class="q-pt-sm">
    <div class="q-px-md q-pb-sm text-h6">Annotations</div>
    
    <!-- Task 2.2.1 special handling -->
    <template v-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1'">
      <div class="q-px-md q-pb-md">
        <q-btn-group
          spread
          flat
        >
          <q-btn
            outline
            icon="file_download"
            @click="handleDownloadForbiddenSegments"
            label="Download Forbidden Segments"
          ></q-btn>
        </q-btn-group>
      </div>
    </template>
    
    <!-- Original functionality for all other tasks (including Task 2.2.2) -->
    <template v-else>
      <div class="q-px-md q-pb-md">
        <q-btn-group
          spread
          flat
        >
          <q-btn
            outline
            icon="file_upload"
            @click="handleLoad"
            label="load"
          ></q-btn>
          <q-btn
            v-if="annotationStore.hasVideo"
            outline
            icon="file_download"
            @click="handleSave"
            label="save"
          ></q-btn>
        </q-btn-group>
      </div>
      <div
        v-if="annotationStore.hasVideo && submitURL"
        class="q-px-md q-pb-md"
      >
        <q-btn-group
          spread
          flat
        >
          <q-btn
            outline
            icon="cloud_upload"
            label="submit"
            :loading="submitLoading"
            @click="handleSubmit"
          ></q-btn>
        </q-btn-group>
      </div>
    </template>
  </div>
</template>

<script setup>
import { storeToRefs } from 'pinia'
import { exportFile } from 'quasar'

import { useAnnotation } from '~/hooks/annotation.js'
import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const { submitURL } = storeToRefs(useMainStore())
const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const { handleLoad, handleSave, handleSubmit, submitLoading } = useAnnotation()

// New: download forbidden segments functionality
const handleDownloadForbiddenSegments = () => {
  if (mainStore.retestSession?.task === '2.2.1') { handleSave(); return }
  if (!mainStore.forbiddenSegments || mainStore.forbiddenSegments.length === 0) {
    utils.notify('No forbidden segments to download', 'warning')
    return
  }

  utils.prompt('Download Forbidden Segments', 'Enter filename for forbidden segments', 'forbidden_segments').onOk((filename) => {
    // Export according to task2.2.1_output_template.json format
    const exportData = mainStore.forbiddenSegments.map(segment => ({
      start_time: segment.start_time,
      end_time: segment.end_time,
      text: segment.text
    }))

    exportFile(filename + '.json', new Blob([JSON.stringify(exportData, null, 2)]), { mimeType: 'application/json' })
    mainStore.drawer = false
    utils.notify('Forbidden segments downloaded successfully', 'positive')
  })
}
</script>