<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 1.1 moment prediction View</h5>
    <Task11RetestUpload />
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
      <div class="col-12 col-md-6">
        <CommandTable />
        <CommandNonRecorded v-if="!mainStore.task11Retest" />
      </div>
      <div class="col-12 col-md-6">
        <CommandRightPanel />
      </div>
    </div>
  </q-card>
</template>

<script setup>
import Task11RetestUpload from '~/components/Task11RetestUpload.vue'
import CommandTable from '~/pages/annotation/CommandTable.vue'
import CommandNonRecorded from '~/pages/annotation/CommandNonRecorded.vue'
import CommandRightPanel from '~/pages/annotation/CommandRightPanel.vue'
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
