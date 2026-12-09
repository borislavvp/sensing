<template>
    <q-card flat>
      <h5 class="q-my-md q-ml-md">Task 2.2.1 Available Video Selection</h5>
      <RemainingRetestUpload />
    <KeyframePanel />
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
      <!-- Task 2.2.1 特定的内容 -->
      <div class="q-pa-md">
        <ForbiddenSegmentTable />
      </div>
    </q-card>
  </template>
  
  <script setup>
import RemainingRetestUpload from '~/components/RemainingRetestUpload.vue'
  import CanvasPanel from '~/pages/annotation/CanvasPanel.vue'
  import ControlPanel from '~/pages/annotation/ControlPanel.vue'
  import KeyframePanel from '~/pages/annotation/KeyframePanel.vue'
  import ForbiddenSegmentTable from '~/pages/annotation/components/ForbiddenSegmentTable.vue'
  import { useAnnotationStore } from '~/store/annotation.js'
  import { useConfigurationStore } from '~/store/configuration.js'
  import { useMainStore } from '~/store/index.js'
  import { usePreferenceStore } from '~/store/preference.js'
  
  const annotationStore = useAnnotationStore()
  const configurationStore = useConfigurationStore()
  const preferenceStore = usePreferenceStore()
  const mainStore = useMainStore()
  </script>