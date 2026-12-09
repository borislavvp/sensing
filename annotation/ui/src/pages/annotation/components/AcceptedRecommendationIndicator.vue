<template>
  <div
    class="action-indicator"
    :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
  >
    <div
      v-for="item in acceptedIndicatorList"
      :key="item.id"
      class="action"
      :style="{
        left: item.leftPercent,
        right: item.rightPercent,
        'background-color': '#2196F3'  // 改为蓝色
      }"
      :title="`Action: ${item.action}\nType: ${item.type}\nStart: ${utils.toFixed2(item.start_time)}s\nEnd: ${utils.toFixed2(item.end_time)}s`"
      @click="handleClick(item)"
    ></div>
  </div>
</template>

<script setup>
import { useQuasar } from 'quasar'
import { computed } from 'vue'

import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

const q = useQuasar()
const annotationStore = useAnnotationStore()
const mainStore = useMainStore()

const acceptedIndicatorList = computed(() => {
  if (!annotationStore.video.frames || !mainStore.task222AcceptedRecommendations) {
    return []
  }
  
  return mainStore.task222AcceptedRecommendations
    .filter(item => item.time_interval && item.time_interval[0] >= 0 && item.time_interval[1] >= 0)
    .map((item) => {
      const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
      const leftFrame = utils.time2index(item.time_interval[0])
      const rightFrame = utils.time2index(item.time_interval[1])
      const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
      const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
      
      return {
        ...item,
        start_time: item.time_interval[0],
        end_time: item.time_interval[1],
        leftPercent,
        rightPercent
      }
    })
})

const handleClick = (item) => {
  // 参考 ActionIndicator.vue 的跳转逻辑：设置左右帧为时间区间的起止位置
  const startFrame = utils.time2index(item.start_time)
  const endFrame = utils.time2index(item.end_time)
  annotationStore.leftCurrentFrame = startFrame
  annotationStore.rightCurrentFrame = endFrame  // 设置右帧为结束位置
  
  // 通知表格组件进行高亮（通过自定义事件）
  const event = new CustomEvent('accepted-recommendation-clicked', {
    detail: { recommendationId: item.id }
  })
  window.dispatchEvent(event)
}
</script>

<style scoped>
.action-indicator {
  position: relative;
  height: 8px;
  border-radius: 4px;
}

.action {
  position: absolute;
  top: 0;
  bottom: 0;
  opacity: 0.6;
  cursor: pointer;
  transition: all 0.2s ease-in-out;
}

.action:hover {
  opacity: 0.8;
  transform: scaleY(1.2);
}
</style>