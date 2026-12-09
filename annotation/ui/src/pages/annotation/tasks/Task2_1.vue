<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 2.1 VQA View</h5>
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
    <div class="row q-col-gutter-md q-mt-md">
      <div :class="mainStore.retestSession?.task === '2.1' ? 'col-12' : 'col-12 col-md-6'">
        <VQATable />
      </div>
      <div :class="mainStore.retestSession?.task === '2.1' ? 'col-12' : 'col-12 col-md-6'">
        <VQAObjectTable />
      </div>
    </div>
  </q-card>
</template>

<script setup>
import RemainingRetestUpload from '~/components/RemainingRetestUpload.vue'
import VQATable from '~/pages/annotation/VQATable.vue'
import CanvasPanel from '~/pages/annotation/CanvasPanel.vue'
import ControlPanel from '~/pages/annotation/ControlPanel.vue'
import VQAObjectTable from '~/pages/annotation/VQAObjectTable.vue'
import KeyframePanel from '~/pages/annotation/KeyframePanel.vue'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'
import { usePreferenceStore } from '~/store/preference.js'

const annotationStore = useAnnotationStore()
const configurationStore = useConfigurationStore()
const preferenceStore = usePreferenceStore()
const mainStore = useMainStore()
</script>
