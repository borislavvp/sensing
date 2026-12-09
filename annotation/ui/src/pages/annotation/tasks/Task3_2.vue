<template>
  <q-card flat>
    <h5 class="q-my-md q-ml-md">Task 3.2 memory agent View</h5>
    <div v-if="mainStore.retestSession?.task !== '3.2'" class="row items-center q-mb-md q-ml-md">
      <span class="q-mr-sm text-weight-medium">Bounding box 绘制目标：</span>
      <q-btn-toggle
        v-model="mainStore.task32DrawingTarget"
        spread
        no-caps
        toggle-color="primary"
        :options="[
          { label: 'Short-term（选中项）', value: 'short-term' },
          { label: 'Long-term（Objects）', value: 'long-term' }
        ]"
      />
      <span
        v-if="mainStore.task32DrawingTarget === 'short-term' && !mainStore.selectedShortTermMemoryId"
        class="q-ml-md text-orange"
      >
        请先点击下方 Short Term Memory 中的某一项
      </span>
    </div>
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
    <RetestMemoryEditor v-if="mainStore.retestSession?.task === '3.2'" />
    <div v-else class="row q-col-gutter-md q-mt-md">
      <div class="col-12">
        <ShortTermMemoryTable />
      </div>
      <div class="col-12">
        <LongTermMemoryTable />
      </div>
    </div>
  </q-card>
</template>

<script setup>
import RetestMemoryEditor from '~/pages/annotation/components/RetestMemoryEditor.vue'
import RemainingRetestUpload from '~/components/RemainingRetestUpload.vue'
import { watch } from 'vue'
import ShortTermMemoryTable from '~/pages/annotation/components/ShortTermMemoryTable.vue'
import LongTermMemoryTable from '~/pages/annotation/components/LongTermMemoryTable.vue'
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

// When switching to long-term: clear short-term objects from canvas
watch(
  () => mainStore.task32DrawingTarget,
  (target) => {
    if (target !== 'long-term') return
    const shortTermObjects = (mainStore.task32ShortTermMemory || [])
      .map((m) => m.object)
      .filter((o) => o?.bbox && o.frame != null)
    shortTermObjects.forEach((obj) => {
      const frame = obj.frame
      const list = annotationStore.objectAnnotationListMap[frame]
      if (!list) return
      const [x1, y1, x2, y2] = obj.bbox
      const w = x2 - x1
      const h = y2 - y1
      for (let i = list.length - 1; i >= 0; i--) {
        const o = list[i]
        const matchById = o._stmObjectId === obj.object_id
        const matchByBbox = Math.abs(o.x - x1) < 20 && Math.abs(o.y - y1) < 20 &&
            Math.abs(o.width - w) < 20 && Math.abs(o.height - h) < 20
        if (matchById || matchByBbox) {
          list.splice(i, 1)
          break
        }
      }
    })
  }
)
</script>
