<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 1.2 emotion View</h5>
    <Task12RetestUpload />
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
    <SegmentListTask12 />
    <div class="row q-col-gutter-md q-mt-md">
      <div class="col-12 col-md-6">
        <ObjectTableTask12Merged />
      </div>
      <div class="col-12 col-md-6">
        <EmotionTable />
      </div>
    </div>
  </q-card>
</template>

<script setup>
import Task12RetestUpload from '~/components/Task12RetestUpload.vue'
import EmotionTable from '~/pages/annotation/EmotionTable.vue'
import ObjectTableTask12Merged from '~/pages/annotation/ObjectTableTask12Merged.vue'
import SegmentListTask12 from '~/pages/annotation/SegmentListTask12.vue'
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
