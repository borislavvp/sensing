<!-- <template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 2.2 Request Recommendation View</h5>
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
    <ActionTable v-if="preferenceStore.actions" />
  </q-card>
</template>

<script setup>
import ActionTable from '~/pages/annotation/ActionTable.vue'  //最下面那部分Actions / Video Segments
import CanvasPanel from '~/pages/annotation/CanvasPanel.vue' //左右视频展示拦
import ControlPanel from '~/pages/annotation/ControlPanel.vue' //中间控制栏
import KeyframePanel from '~/pages/annotation/KeyframePanel.vue'  //上方滑动栏
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'
import { usePreferenceStore } from '~/store/preference.js'

const annotationStore = useAnnotationStore()
const configurationStore = useConfigurationStore()
const preferenceStore = usePreferenceStore()
const mainStore = useMainStore()
</script> -->


<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 2.2 Request Recommendation View</h5>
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
    <RecommendationTable v-if="preferenceStore.actions" />
  </q-card>
</template>

<script setup>
import RecommendationTable from '~/pages/annotation/RecommendationTable.vue'  // 修改为新的推荐表格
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