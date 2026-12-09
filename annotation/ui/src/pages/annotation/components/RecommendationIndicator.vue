<template>
    <div
      class="recommendation-indicator"
      :style="{ 'background-color': q.dark.isActive ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.2)' }"
    >
      <div
        v-for="(item, index) in recommendationIndicatorList"
        :key="index"
        :title="`Scene: ${item.scene_type}\nStart: ${item.start_time}s\nEnd: ${item.end_time}s`"
        class="recommendation-scene"
        :class="{ 'current-scene': isCurrentScene(item) }"
        :style="{
          left: item.leftPercent,
          right: item.rightPercent,
          'background-color': getSceneColor(index)
        }"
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
  
  const annotationStore = useAnnotationStore()
  const mainStore = useMainStore()
  const q = useQuasar()
  
  // 场景颜色数组，确保不同场景有不同颜色
  const sceneColors = [
    '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', 
    '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E9'
  ]
  
  const recommendationIndicatorList = computed(() => {
    if (!annotationStore.video.frames || !mainStore.recommendationData) {
      return []
    }
    
    return mainStore.recommendationData.map((scene, index) => {
      const markerWidthUnit = 100 / (annotationStore.video.frames - 1)
      const leftFrame = utils.time2index(scene.start_time)
      const rightFrame = utils.time2index(scene.end_time)
      const leftPercent = (leftFrame - 0.5) * markerWidthUnit + '%'
      const rightPercent = (annotationStore.video.frames - rightFrame - 1.5) * markerWidthUnit + '%'
      
      return {
        ...scene,
        scene_index: index,
        leftPercent,
        rightPercent
      }
    })
  })
  
  // 获取场景颜色
  const getSceneColor = (index) => {
    return sceneColors[index % sceneColors.length]
  }
  
  // 检查是否是当前场景
  const isCurrentScene = (item) => {
    if (!mainStore.currentRecommendationScene) return false
    return item.scene_index === mainStore.currentRecommendationScene
  }
  
  const handleClick = (item) => {
    const startFrame = utils.time2index(item.start_time)
    const endFrame = utils.time2index(item.end_time)
    annotationStore.leftCurrentFrame = startFrame
    annotationStore.rightCurrentFrame = endFrame
    
    // 设置当前场景
    mainStore.currentRecommendationScene = item.scene_index
  }
  </script>
  
  <style scoped>
  .recommendation-indicator {
    position: relative;
    border-radius: 4px;
    height: 8px; /* 修改高度，与原来的保持一致 */
    margin-top: 5px;
  }
  
  .recommendation-scene {
    position: absolute;
    top: 0;
    bottom: 0;
    opacity: 0.6;
    cursor: pointer;
    transition: all 0.2s ease-in-out;
    border-radius: 3px;
  }
  
  .recommendation-scene:hover {
    opacity: 0.8;
    transform: scaleY(1.2);
  }
  
  .recommendation-scene.current-scene {
    opacity: 0.9;
    border: 2px solid white;
    box-shadow: 0 0 5px rgba(255, 255, 255, 0.8);
  }
  </style>