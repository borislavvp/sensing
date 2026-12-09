<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 3.1 Memory Annotation View</h5>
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
    <div v-if="mainStore.retestSession?.task !== '3.1'" class="row q-col-gutter-md q-mt-md">
      <div class="col-12 col-md-6">
        <SceneTableTask31 />
      </div>
      <div class="col-12 col-md-6">
        <SceneDetailTask31 />
      </div>
    </div>
  </q-card>
</template>

<script setup>
import RemainingRetestUpload from '~/components/RemainingRetestUpload.vue'
import SceneTableTask31 from '~/pages/annotation/components/SceneTableTask31.vue'
import SceneDetailTask31 from '~/pages/annotation/components/SceneDetailTask31.vue'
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
</script>

