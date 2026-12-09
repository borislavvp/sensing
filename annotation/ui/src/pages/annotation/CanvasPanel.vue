<template>
  <FilmStrip />
  <div class="relative-position">
    <canvas
      ref="background"
      class="full-width block"
      :style="{ filter: preferenceStore.grayscale ? 'grayscale(100%)' : 'none' }"
      :width="CANVAS_WIDTH"
      :height="canvasHeight"
    />
    <VideoPlayer
      v-if="position === 'left'"
      class="absolute-top"
    />
    <canvas
      ref="canvas"
      style="inset: 0"
      :style="{ cursor: cursor }"
      class="full-width block absolute"
      :width="CANVAS_WIDTH"
      :height="canvasHeight"
      @mousemove.prevent="handleMousemove"
      @mouseout.prevent="handleMouseupAndMouseout"
      @mousedown.prevent="handleMousedown"
      @mouseup.prevent="handleMouseupAndMouseout"
      @mouseenter.prevent="handleMouseenter"
      @touchstart.prevent="handleTouchstart"
      @touchmove.prevent="handleTouchmove"
      @touchend.prevent="handleTouchend"
    />
    <q-btn
      v-if="position === 'left'"
      class="bg-blue-grey-1 text-black absolute"
      style="top: 5px; right: 5px"
      round
      flat
      :icon="mainStore.zoom ? 'zoom_out' : 'zoom_in'"
      @click="handleZoomClick"
    ></q-btn>
    <div
      class="absolute bg-black text-white"
      v-if="actionList && actionList.length"
      :style="actionIndicatorStyle"
      style="padding: 4px; font-size: 20px; opacity: 0.8"
    >
      Action:
      <span
        v-for="(action, index) in actionList"
        :style="{ color: action.color }"
        >{{ action.name
        }}<span
          v-if="actionList.length !== 1 && index !== actionList.length - 1"
          class="text-white"
          >,
        </span></span
      >
    </div>
    <q-badge
      class="bg-black text-white"
      v-if="preferenceStore.actions && status"
      :style="statusStyle"
    >
      <span v-if="status.keydown">{{ status.keydown }},</span>
      <span v-if="status.message">{{ status.message }},</span>
      <span>{{ utils.toFixed2(status.x) }},{{ utils.toFixed2(status.y) }}</span>
    </q-badge>
    <div
      v-if="preferenceStore.showPopup && showPopup && annotationList.length && popup.x && popup.y"
      class="absolute"
      :style="{ top: popup.y + 'px', left: popup.x + 'px' }"
    >
      <q-popup-proxy
        no-parent-event
        v-model="showPopup"
      >
        <q-card
          flat
          class="q-py-sm q-px-md"
          style="min-width: 200px"
        >
          <div class="q-py-sm">New {{ annotationStore.mode }}</div>
          <!-- Open-vocabulary label input for Task 2.1, Task 1.1 (object mode) -->
          <q-input
            v-if="
              annotationList.length &&
              annotationStore.mode === 'object' &&
              (mainStore.selectedTask === 'Task 2.1 VQA' || mainStore.selectedTask === 'Task 1.1 moment prediction')
            "
            dense
            flat
            label="label"
            v-model="annotationList.at(-1).labelText"
            @keydown.enter="showPopup = false"
          />
          <!-- Label input for Task 1.2 (object mode) -->
          <q-input
            v-else-if="
              annotationList.length &&
              annotationStore.mode === 'object' &&
              mainStore.selectedTask === 'Task 1.2 emotion'
            "
            dense
            flat
            label="label"
            v-model="annotationList.at(-1).labelText"
            @keydown.enter="showPopup = false"
          />
          <!-- Default label select for other tasks/modes -->
          <q-select
            v-else-if="annotationList.length && (annotationStore.mode === 'object' || annotationStore.mode === 'region')"
            ref="select"
            dense
            options-dense
            borderless
            emit-value
            map-options
            :options="labelOption"
            v-model="annotationList.at(-1).labelId"
            @update:model-value="handleSelectInput"
          ></q-select>
          <!-- Expected response (Task 2.1 & Task 1.1, object mode) -->
          <q-input
            v-if="
              annotationStore.mode === 'object' &&
              (mainStore.selectedTask === 'Task 2.1 VQA' || mainStore.selectedTask === 'Task 1.1 moment prediction')
            "
            dense
            flat
            :label="mainStore.selectedTask === 'Task 1.1 moment prediction' ? 'expectation' : 'expected response'"
            v-model="annotationList.at(-1).expectedResponse"
            type="textarea"
            autogrow
            @keydown.enter="showPopup = false"
          ></q-input>
          <!-- Instance input for Task 1.2 (object mode) -->
          <q-input
            v-else-if="
              annotationStore.mode === 'object' &&
              mainStore.selectedTask === 'Task 1.2 emotion'
            "
            dense
            flat
            label="instance"
            v-model="annotationList.at(-1).instance"
            @keydown.enter="showPopup = false"
          ></q-input>
          <!-- Default fields for other tasks (exclude Task 1.2 emotion) -->
          <template v-else-if="(annotationStore.mode !== 'object' || mainStore.selectedTask !== 'Task 1.2 emotion')">
            <q-input
              ref="input"
              dense
              flat
              label="instance"
              v-model="annotationList.at(-1).instance"
              @keydown.enter="showPopup = false"
            ></q-input>
            <q-input
              dense
              flat
              label="score"
              v-model="annotationList.at(-1).score"
              @keydown.enter="showPopup = false"
            ></q-input>
          </template>
          <q-btn
            dense
            outline
            class="full-width q-mt-sm"
            @click="showPopup = false"
            color="primary"
            label="confirm"
          ></q-btn>
        </q-card>
      </q-popup-proxy>
    </div>
  </div>
  <FilmStrip />
  <!-- Hide ObjectTable for Task 2.2.2 and Task 3.2 -->
  <ObjectTable
    v-if="
      annotationStore.mode === 'object' &&
      preferenceStore.objects &&
      mainStore.selectedTask !== 'Task 2.1 VQA' &&
      mainStore.selectedTask !== 'Task 1.1 moment prediction' &&
      mainStore.selectedTask !== 'Task 1.2 emotion' &&
      mainStore.selectedTask !== 'Task 3.2 memory agent' &&
      mainStore.selectedTask !== 'Task 3.1 memory annotation' &&
      !(mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1') &&
      !(mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2')
    "
    ref="table"
    :position="position"
  />
  <RegionTable
    v-else-if="annotationStore.mode === 'region' && preferenceStore.regions"
    ref="table"
    :position="position"
  />
  <SkeletonTable
    v-else-if="annotationStore.mode === 'skeleton' && preferenceStore.skeletons"
    ref="table"
    :position="position"
  />
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

import { ObjectAnnotation, RegionAnnotation, SkeletonAnnotation } from '~/libs/annotationlib.js'
import utils from '~/libs/utils.js'
import ObjectTable from '~/pages/annotation/ObjectTable.vue'
import RegionTable from '~/pages/annotation/RegionTable.vue'
import SkeletonTable from '~/pages/annotation/SkeletonTable.vue'
import FilmStrip from '~/pages/annotation/components/FilmStrip.vue'
import VideoPlayer from '~/pages/annotation/components/VideoPlayer.vue'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'
import { usePreferenceStore } from '~/store/preference.js'

// common
const CANVAS_WIDTH = 1920
const canvasHeight = computed(() => (CANVAS_WIDTH * annotationStore.video.height) / annotationStore.video.width)
const props = defineProps({
  position: {
    type: String,
    required: true
  }
})
const mainStore = useMainStore()
const annotationStore = useAnnotationStore()
const preferenceStore = usePreferenceStore()
const configurationStore = useConfigurationStore()
const currentFrame = computed(() => annotationStore[props.position + 'CurrentFrame'])

// whether object annotation interactions are allowed
const canAnnotateObject = computed(() => {
  if (!(annotationStore.mode === 'object' && preferenceStore.objects)) return false
  
  // For Task 2.2.2, only allow annotation when a recommendation is selected for objects
  if (mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2') {
    return Array.isArray(mainStore.task222EditingObjectsRecommendationId) && 
           mainStore.task222EditingObjectsRecommendationId.length > 0
  }
  
  if (mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1') {
    return false
  }
  if (mainStore.selectedTask === 'Task 2.1 VQA' && (mainStore.selectedVQAItemId === null || mainStore.selectedVQAItemId === undefined)) {
    return false
  }
  if (mainStore.selectedTask === 'Task 1.1 moment prediction' && (mainStore.selectedCommandItemId === null || mainStore.selectedCommandItemId === undefined)) {
    return false
  }
  if (mainStore.retestSession?.task === '2.1' && mainStore.vqaData?.find(r => r.id === mainStore.selectedVQAItemId)?.retest_requirements?.bbox === false) return false
  if (mainStore.retestSession?.task === '3.2') return false
  // Task 3.1: no object annotation (key_objects removed)
  if (mainStore.selectedTask === 'Task 3.1 memory annotation') {
    return false
  }
  return true
})

// background
const background = ref()
onMounted(() => {
  const ctxBMR = background.value.getContext('bitmaprenderer')
  const getNearestCachedFrame = (targetIndex) => {
    const cached = annotationStore.cachedFrameList
    if (cached[targetIndex]) return { frame: cached[targetIndex], index: targetIndex }
    // search nearest on both sides; average步长为 uiFps/cacheFps，线性扫描开销很小
    const maxIndex = annotationStore.video.frames || cached.length
    let offset = 1
    while (targetIndex - offset >= 0 || targetIndex + offset < maxIndex) {
      if (targetIndex - offset >= 0 && cached[targetIndex - offset]) {
        return { frame: cached[targetIndex - offset], index: targetIndex - offset }
      }
      if (targetIndex + offset < maxIndex && cached[targetIndex + offset]) {
        return { frame: cached[targetIndex + offset], index: targetIndex + offset }
      }
      offset += 1
      // 防止极端长视频退化——给一个软上限（例如 2 秒内查找）
      const fps = annotationStore.video.fps || 10
      if (offset > Math.max(1, Math.round(2 * fps))) break
    }
    return { frame: null, index: -1 }
  }
  const renderForCurrentIndex = () => {
    const current = annotationStore[props.position + 'CurrentFrame']
    const { frame } = getNearestCachedFrame(current)
    if (frame) {
      createImageBitmap(frame).then((image) => {
        ctxBMR.transferFromImageBitmap(image)
      })
    }
  }
  // 1) 当前帧索引变化时，渲染“就近缓存帧”
  watch(
    () => annotationStore[props.position + 'CurrentFrame'],
    () => {
      renderForCurrentIndex()
    },
    { immediate: true }
  )
  // 2) 当精确帧被缓存后，再次渲染（保证就近→精确的无缝切换）
  watch(
    () => annotationStore.cachedFrameList[annotationStore[props.position + 'CurrentFrame']],
    (frame) => {
      if (frame)
        createImageBitmap(frame).then((image) => {
          ctxBMR.transferFromImageBitmap(image)
        })
    },
    {
      immediate: true
    }
  )
})

// canvas
const canvas = ref()
const cursor = ref('')

/// annotationLists
const annotationList = computed(() => {
  if (annotationStore.mode === 'action') return []
  if (!annotationStore[annotationStore.mode + 'AnnotationListMap'][currentFrame.value]) {
    annotationStore[annotationStore.mode + 'AnnotationListMap'][currentFrame.value] = []
  }
  return annotationStore[annotationStore.mode + 'AnnotationListMap'][currentFrame.value]
})
const objectAnnotationList = computed(() => {
  if (!annotationStore.objectAnnotationListMap[currentFrame.value]) {
    annotationStore.objectAnnotationListMap[currentFrame.value] = []
  }
  return annotationStore.objectAnnotationListMap[currentFrame.value]
})

// Task 2.2.2: Load object annotations from recommendation.object_list when frame or recommendation changes
let isSyncing = false
watch(
  () => [currentFrame.value, mainStore.task222EditingObjectsRecommendationId],
  ([newFrame, recommendationIds]) => {
    const recommendationId = Array.isArray(recommendationIds) && recommendationIds.length > 0 ? recommendationIds[0] : null
    if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
        mainStore.selectedTask22SubTask === '2.2.2' &&
        annotationStore.mode === 'object' &&
        preferenceStore.objects &&
        recommendationId &&
        !isSyncing) {
      // Load objects from recommendation.object_list
      const recommendation = mainStore.task222AcceptedRecommendations.find(rec => rec.id === recommendationId)
      if (recommendation) {
        // Check if current frame is within the recommendation's time interval
        if (recommendation.time_interval && recommendation.time_interval.length === 2) {
          const startTime = recommendation.time_interval[0]
          const endTime = recommendation.time_interval[1]
          const currentTime = utils.index2time(newFrame)
          
          // Only show objects if frame is within time interval
          if (currentTime < startTime || currentTime > endTime) {
            // Clear annotations if outside time range
            if (annotationStore.objectAnnotationListMap[newFrame]) {
              annotationStore.objectAnnotationListMap[newFrame] = []
            }
            return
          }
        }
        
        // Initialize object_list if not exists
        if (!recommendation.object_list) {
          recommendation.object_list = {}
        }
        
        if (recommendation.object_list[newFrame]) {
          const savedObjects = recommendation.object_list[newFrame]
          const currentList = annotationStore.objectAnnotationListMap[newFrame] || []
          
          // Only load if current list is empty or different
          if (currentList.length === 0 || currentList.length !== savedObjects.length) {
            isSyncing = true
            // Clear current annotations
            annotationStore.objectAnnotationListMap[newFrame] = []
            
            // Load saved objects as annotations
            savedObjects.forEach(obj => {
              const annotation = new ObjectAnnotation(obj.x, obj.y, obj.width, obj.height)
              annotation.labelId = obj.labelId
              annotation.color = obj.color
              annotation.instance = obj.instance || ''
              annotation.score = obj.score || ''
              annotation.labelText = obj.labelText || ''
              annotation.expectedResponse = obj.expectedResponse || ''
              annotationStore.objectAnnotationListMap[newFrame].push(annotation)
            })
            
            nextTick(() => {
              isSyncing = false
            })
          }
        } else {
          // Clear annotations if no saved data for this frame
          if (annotationStore.objectAnnotationListMap[newFrame]) {
            annotationStore.objectAnnotationListMap[newFrame] = []
          }
        }
      }
    } else if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
               mainStore.selectedTask22SubTask === '2.2.2' &&
               !recommendationId) {
      // Clear annotations if no recommendation is selected
      if (annotationStore.objectAnnotationListMap[newFrame]) {
        annotationStore.objectAnnotationListMap[newFrame] = []
      }
    }
  }
)

// Task 2.2.2: Save object annotation to recommendations
const saveObjectToTask222Recommendations = (objectAnnotation) => {
  if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
      mainStore.selectedTask22SubTask === '2.2.2' &&
      Array.isArray(mainStore.task222EditingObjectsRecommendationId) &&
      mainStore.task222EditingObjectsRecommendationId.length > 0) {
    
    const recommendationId = mainStore.task222EditingObjectsRecommendationId[0]
    const recommendation = mainStore.task222AcceptedRecommendations.find(rec => rec.id === recommendationId)
    
    if (recommendation) {
      const frame = currentFrame.value
      const currentTime = utils.index2time(frame)
      
      // Check if current frame is within the recommendation's time interval
      if (recommendation.time_interval && recommendation.time_interval.length === 2) {
        const startTime = recommendation.time_interval[0]
        const endTime = recommendation.time_interval[1]
        
        // Only save objects if frame is within time interval
        if (currentTime < startTime || currentTime > endTime) {
          utils.notify('Current frame is outside the recommendation time interval', 'warning')
          return
        }
      }
      
      // Initialize object_list if not exists
      if (!recommendation.object_list) {
        recommendation.object_list = {}
      }
      if (!recommendation.object_list[frame]) {
        recommendation.object_list[frame] = []
      }
      
      // Convert annotation to plain object and save to recommendation.object_list
      const labelId = objectAnnotation.labelId || objectAnnotation.label
      const labelName = configurationStore.objectLabelData.find(l => l.id === labelId)?.name || ''
      
      const objectData = {
        x: objectAnnotation.x,
        y: objectAnnotation.y,
        width: objectAnnotation.width,
        height: objectAnnotation.height,
        labelId: labelId,
        label: labelName,
        color: objectAnnotation.color,
        instance: objectAnnotation.instance || '',
        score: objectAnnotation.score || '',
        labelText: objectAnnotation.labelText || '',
        expectedResponse: objectAnnotation.expectedResponse || '',
        id: `obj-${Date.now()}-${Math.random()}`,
        frame: frame,
        timestamp: Date.now()
      }
      
      // Add to recommendation's object list
      recommendation.object_list[frame].push(objectData)
      
      // Force update to trigger reactivity
      mainStore.task222AcceptedRecommendations = [...mainStore.task222AcceptedRecommendations]
      
      utils.notify('Object saved to recommendation', 'positive')
    }
  }
}

// Task 2.2.2: Sync object annotations to recommendation.object_list
watch(
  () => objectAnnotationList.value,
  (newList) => {
    // Task 2.2.2: Sync to recommendation.object_list
    if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
        mainStore.selectedTask22SubTask === '2.2.2' &&
        canAnnotateObject.value &&
        !isSyncing &&
        Array.isArray(mainStore.task222EditingObjectsRecommendationId) &&
        mainStore.task222EditingObjectsRecommendationId.length > 0) {
      const recommendationId = mainStore.task222EditingObjectsRecommendationId[0]
      const recommendation = mainStore.task222AcceptedRecommendations.find(rec => rec.id === recommendationId)
      
      if (recommendation) {
        const frame = currentFrame.value
        const currentTime = utils.index2time(frame)
        
        // Check if current frame is within the recommendation's time interval
        if (recommendation.time_interval && recommendation.time_interval.length === 2) {
          const startTime = recommendation.time_interval[0]
          const endTime = recommendation.time_interval[1]
          
          // Only save objects if frame is within time interval
          if (currentTime < startTime || currentTime > endTime) {
            return
          }
        }
        
        // Initialize object_list if not exists
        if (!recommendation.object_list) {
          recommendation.object_list = {}
        }
        
        // Convert annotations to plain objects and save to recommendation.object_list
        const objects = newList.map(annotation => {
          const labelId = annotation.labelId || annotation.label
          const labelName = configurationStore.objectLabelData.find(l => l.id === labelId)?.name || ''
          
          return {
            x: annotation.x,
            y: annotation.y,
            width: annotation.width,
            height: annotation.height,
            labelId: labelId,
            label: labelName,
            color: annotation.color,
            instance: annotation.instance || '',
            score: annotation.score || '',
            labelText: annotation.labelText || '',
            expectedResponse: annotation.expectedResponse || ''
          }
        })
        
        // Update the frame's objects
        if (objects.length > 0) {
          recommendation.object_list[frame] = objects
        } else {
          // Remove frame entry if no objects
          delete recommendation.object_list[frame]
        }
        
        // Force update to trigger reactivity
        mainStore.task222AcceptedRecommendations = [...mainStore.task222AcceptedRecommendations]
      }
    }
  },
  { deep: true }
)

const regionAnnotationList = computed(() => {
  if (!annotationStore.regionAnnotationListMap[currentFrame.value]) {
    annotationStore.regionAnnotationListMap[currentFrame.value] = []
  }
  return annotationStore.regionAnnotationListMap[currentFrame.value]
})
const skeletonAnnotationList = computed(() => {
  if (!annotationStore.skeletonAnnotationListMap[currentFrame.value]) {
    annotationStore.skeletonAnnotationListMap[currentFrame.value] = []
  }
  return annotationStore.skeletonAnnotationListMap[currentFrame.value]
})

/// contexts
let createContext
let dragContext
let activeContext

/// action indicator
const actionIndicatorStyle = ref({
  bottom: '0'
})
const actionList = computed(() =>
  annotationStore.actionAnnotationList
    .filter(
      (action) =>
        currentFrame.value >= utils.time2index(action.start) && currentFrame.value <= utils.time2index(action.end)
    )
    .map((action) => {
      return {
        name: configurationStore.actionLabelData.find((label) => label.id === action.action).name,
        color: action.color
      }
    })
)

/// status
const status = ref()
const statusStyle = ref()
const statusBaseStyle = {
  position: 'absolute',
  opacity: 0.6
}

/// popup
const popup = ref()
const showPopup = ref(false)
const labelOption = computed(() =>
  configurationStore.objectLabelData.map((label) => {
    return {
      label: label.name,
      value: label.id,
      color: label.color
    }
  })
)
const handleSelectInput = (labelId) => {
  annotationList.value[annotationList.value.length - 1].color = configurationStore.objectLabelData.find(
    (label) => label.id === labelId
  ).color
}

/// autofocus
const select = ref()
const input = ref()
const table = ref()
const autoFocus = () => {
  if (preferenceStore.showPopup) {
    // For Task 1.2, text inputs will auto-focus, no need to show select popup
    if (mainStore.selectedTask === 'Task 1.2 emotion' && annotationStore.mode === 'object') {
      // Text inputs will auto-focus, no action needed
      return
    }
    if (annotationStore.mode === 'object' || annotationStore.mode === 'region') {
      nextTick(() => {
        if (select.value) {
        select.value.showPopup()
        }
      })
    } else if (annotationStore.mode === 'skeleton') {
      nextTick(() => {
        if (input.value) {
        input.value.select()
        }
      })
    }
  } else {
    if (table.value && typeof table.value.focusLast === 'function') {
      table.value.focusLast()
    }
  }
}

/// drawing
const draw = (ctx) => {
  if (preferenceStore.objects) objectAnnotationList.value.map((annotation) => annotation.draw(ctx))
  if (preferenceStore.regions) regionAnnotationList.value.map((annotation) => annotation.draw(ctx))
  if (preferenceStore.skeletons) skeletonAnnotationList.value.map((annotation) => annotation.draw(ctx))
}
const clear = (ctx) => {
  ctx.clearRect(0, 0, CANVAS_WIDTH, canvasHeight.value)
}
onMounted(() => {
  const ctx = canvas.value.getContext('2d')
  watch(
    annotationList,
    () => {
      clear(ctx)
      draw(ctx)
    },
    {
      immediate: true,
      deep: true
    }
  )
})

/// key bindings
const shiftDown = ref(false)
const backspaceDown = ref(false)
const altDown = ref(false)
const handleKeyup = (event) => {
  event.stopPropagation()
  if (event.target.nodeName.toLowerCase() === 'input') {
    // see: https://github.com/anucvml/vidat/issues/91
    return false
  } else if (event.code === 'Delete') {
    event.preventDefault()
    if (activeContext) {
      annotationList.value.splice(activeContext.index, 1)
    }
  } else if (event.code === 'Escape') {
    event.preventDefault()
    if (createContext) {
      activeContext = undefined
      createContext = undefined
      annotationList.value.pop()
    }
  } else if (event.code === 'ShiftLeft' || event.code === 'ShiftRight') {
    event.preventDefault()
    shiftDown.value = false
    if (status.value) status.value.keydown = undefined
  } else if (annotationStore.mode === 'region' && event.code === 'Backspace') {
    event.preventDefault()
    if (status.value) status.value.keydown = undefined
    backspaceDown.value = false
  } else if (annotationStore.mode === 'region' && (event.code === 'AltLeft' || event.code === 'AltRight')) {
    event.preventDefault()
    if (status.value) status.value.keydown = undefined
    altDown.value = false
  }
}
const handleKeydown = (event) => {
  event.stopPropagation()
  if (event.target.nodeName.toLowerCase() === 'input') {
    return false
  } else if (event.code === 'ShiftLeft' || event.code === 'ShiftRight') {
    event.preventDefault()
    shiftDown.value = true
    if (status.value) status.value.keydown = 'copy'
  } else if (annotationStore.mode === 'region' && event.code === 'Backspace') {
    event.preventDefault()
    backspaceDown.value = true
    if (status.value) status.value.keydown = 'delete'
  } else if (annotationStore.mode === 'region' && (event.code === 'AltLeft' || event.code === 'AltRight')) {
    event.preventDefault()
    altDown.value = true
    if (status.value) status.value.keydown = 'add'
  }
}
onMounted(() => {
  window.addEventListener('keyup', handleKeyup, true)
  window.addEventListener('keydown', handleKeydown, true)
})
onUnmounted(() => {
  window.removeEventListener('keyup', handleKeyup, true)
  window.removeEventListener('keydown', handleKeydown, true)
})

/// get helpers
const getCurrentObjectAnnotation = (mouseX, mouseY) => {
  let currentObjectAnnotation
  let index
  let type
  for (let i = 0; i < annotationList.value.length; i++) {
    let objectAnnotation = annotationList.value[i]
    if (!currentObjectAnnotation) {
      if (
        objectAnnotation.nearTopLeftAnchor(mouseX, mouseY) ||
        objectAnnotation.nearTopRightAnchor(mouseX, mouseY) ||
        objectAnnotation.nearBottomLeftAnchor(mouseX, mouseY) ||
        objectAnnotation.nearBottomRightAnchor(mouseX, mouseY)
      ) {
        type = 'cornerSizing'
        currentObjectAnnotation = objectAnnotation
        index = i
        objectAnnotation.highlight = true
      } else if (objectAnnotation.nearTopAnchor(mouseX, mouseY)) {
        type = 'topSizing'
        currentObjectAnnotation = objectAnnotation
        index = i
        objectAnnotation.highlight = true
      } else if (objectAnnotation.nearBottomAnchor(mouseX, mouseY)) {
        type = 'bottomSizing'
        currentObjectAnnotation = objectAnnotation
        index = i
        objectAnnotation.highlight = true
      } else if (objectAnnotation.nearLeftAnchor(mouseX, mouseY)) {
        type = 'leftSizing'
        currentObjectAnnotation = objectAnnotation
        index = i
        objectAnnotation.highlight = true
      } else if (objectAnnotation.nearRightAnchor(mouseX, mouseY)) {
        type = 'rightSizing'
        currentObjectAnnotation = objectAnnotation
        index = i
        objectAnnotation.highlight = true
      } else if (objectAnnotation.nearBoundary(mouseX, mouseY)) {
        type = 'moving'
        currentObjectAnnotation = objectAnnotation
        index = i
        objectAnnotation.highlight = true
      } else {
        objectAnnotation.highlight = false
      }
    } else {
      objectAnnotation.highlight = false
    }
  }
  return [currentObjectAnnotation, index, type]
}
const getCurrentRegionAnnotation = (mouseX, mouseY) => {
  let currentRegionAnnotation
  let index
  let type
  let nearPoint
  let nearPointIndex
  for (let i = 0; i < annotationList.value.length; i++) {
    const regionAnnotation = annotationList.value[i]
    if (!currentRegionAnnotation) {
      for (let j = 0; j < regionAnnotation.pointList.length; j++) {
        const point = regionAnnotation.pointList[j]
        if (regionAnnotation.nearPoint(mouseX, mouseY, point)) {
          nearPoint = point
          type = 'sizing'
          currentRegionAnnotation = regionAnnotation
          index = i
          nearPointIndex = j
          regionAnnotation.highlight = true
          break
        }
      }
      if (!currentRegionAnnotation && regionAnnotation.nearBoundary(mouseX, mouseY)) {
        type = 'moving'
        currentRegionAnnotation = regionAnnotation
        index = i
        regionAnnotation.highlight = true
      } else {
        regionAnnotation.highlight = false
      }
    } else {
      regionAnnotation.highlight = false
    }
  }
  return [currentRegionAnnotation, index, nearPoint, nearPointIndex, type]
}
const getCurrentSkeletonAnnotation = (mouseX, mouseY) => {
  let currentSkeletonAnnotation
  let index
  let nearPoint
  let type
  for (let i = 0; i < annotationList.value.length; i++) {
    let skeletonAnnotation = annotationList.value[i]
    if (!currentSkeletonAnnotation) {
      for (const point of skeletonAnnotation.pointList) {
        if (skeletonAnnotation.nearPoint(mouseX, mouseY, point)) {
          currentSkeletonAnnotation = skeletonAnnotation
          index = i
          nearPoint = point
          type = nearPoint && nearPoint.name !== 'center' ? 'sizing' : 'moving'
          skeletonAnnotation.highlight = true
        }
      }
    } else {
      skeletonAnnotation.highlight = false
    }
  }
  return [currentSkeletonAnnotation, index, nearPoint, type]
}

/// handlers for desktop
const getMouseLocation = (event) => {
  const mouseX = (event.offsetX / canvas.value.clientWidth) * annotationStore.video.width
  const mouseY = (event.offsetY / canvas.value.clientHeight) * annotationStore.video.height
  return [mouseX, mouseY]
}
const handleMousemove = (event) => {
  canvas.value.focus()
  const [mouseX, mouseY] = getMouseLocation(event)
  if (status.value) {
    status.value.x = mouseX
    status.value.y = mouseY
  } else {
    status.value = {
      x: mouseX,
      y: mouseY
    }
  }
  if (mouseX > annotationStore.video.width / 2 && mouseY > annotationStore.video.height / 2) {
    statusStyle.value = {
      ...statusBaseStyle,
      top: '1px',
      left: '1px'
    }
  } else {
    statusStyle.value = {
      ...statusBaseStyle,
      bottom: '1px',
      right: '1px'
    }
  }
  if (mouseX < annotationStore.video.width / 2 && mouseY > annotationStore.video.height / 2) {
    actionIndicatorStyle.value = {
      top: '0'
    }
  } else {
    actionIndicatorStyle.value = {
      bottom: '0'
    }
  }
  if (canAnnotateObject.value) {
    // creating an object
    if (createContext) {
      const activeAnnotation = annotationList.value[createContext.index]
      const deltaX = mouseX - createContext.mousedownX
      const deltaY = mouseY - createContext.mousedownY
      activeAnnotation.resize(createContext.x, createContext.y, deltaX, deltaY)
    }
    // drag the object
    if (dragContext) {
      const activeAnnotation = annotationList.value[dragContext.index]
      const deltaX = mouseX - dragContext.mousedownX
      const deltaY = mouseY - dragContext.mousedownY
      if (dragContext.type === 'moving') {
        activeAnnotation.resize(dragContext.x + deltaX, dragContext.y + deltaY)
      } else if (dragContext.type === 'cornerSizing') {
        const oppositeAnchor = dragContext.oppositeAnchor
        activeAnnotation.resize(
          oppositeAnchor.x,
          oppositeAnchor.y,
          (oppositeAnchor.x > dragContext.x ? -dragContext.width : dragContext.width) + deltaX,
          (oppositeAnchor.y > dragContext.y ? -dragContext.height : dragContext.height) + deltaY
        )
      } else if (dragContext.type === 'topSizing') {
        activeAnnotation.resize(undefined, mouseY, undefined, dragContext.height - deltaY)
      } else if (dragContext.type === 'bottomSizing') {
        activeAnnotation.resize(
          undefined,
          mouseY > dragContext.y ? dragContext.y : mouseY,
          undefined,
          mouseY > dragContext.y ? dragContext.height + deltaY : dragContext.y - mouseY
        )
      } else if (dragContext.type === 'leftSizing') {
        activeAnnotation.resize(mouseX, undefined, dragContext.width - deltaX)
      } else if (dragContext.type === 'rightSizing') {
        activeAnnotation.resize(
          mouseX > dragContext.x ? dragContext.x : mouseX,
          undefined,
          mouseX > dragContext.x ? dragContext.width + deltaX : dragContext.x - mouseX
        )
      }
    }
    // highlight the object
    let found
    for (let i = 0; i < annotationList.value.length; i++) {
      const objectAnnotation = annotationList.value[i]
      if (!found && objectAnnotation.nearTopLeftAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'nw-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearTopAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'n-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearTopRightAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'ne-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearLeftAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'w-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearRightAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'e-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearBottomLeftAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'sw-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearBottomAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 's-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearBottomRightAnchor(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'se-resize'
        objectAnnotation.highlight = true
        found = i
      } else if (!found && objectAnnotation.nearBoundary(mouseX, mouseY)) {
        if (!dragContext) cursor.value = 'grab'
        objectAnnotation.highlight = true
        found = i
      } else {
        objectAnnotation.highlight = false
      }
    }
    if (typeof found === 'number') {
      activeContext = {
        index: found
      }
    } else {
      activeContext = undefined
      cursor.value = 'crosshair'
    }
  } else if (annotationStore.mode === 'region' && preferenceStore.regions) {
    // creating a region
    if (createContext) {
      const activeAnnotation = createContext.regionAnnotation
      const lastPoint = activeAnnotation.pointList[activeAnnotation.pointList.length - 1]
      lastPoint.x = mouseX
      lastPoint.y = mouseY
    }
    // drag the region
    if (dragContext) {
      const activeAnnotation = dragContext.regionAnnotation
      const deltaX = mouseX - dragContext.mousedownX
      const deltaY = mouseY - dragContext.mousedownY
      dragContext.mousedownX = mouseX
      dragContext.mousedownY = mouseY
      if (dragContext.type === 'moving') {
        activeAnnotation.move(deltaX, deltaY)
      } else if (dragContext.type === 'sizing') {
        const point = dragContext.nearPoint
        point.x = mouseX
        point.y = mouseY
      }
    }
    // highlight the region
    let found
    for (let i = 0; i < annotationList.value.length; i++) {
      const regionAnnotation = annotationList.value[i]
      if (!found && regionAnnotation.nearPoints(mouseX, mouseY)) {
        cursor.value = 'move'
        regionAnnotation.highlight = true
        found = i
      } else if (!found && regionAnnotation.nearBoundary(mouseX, mouseY)) {
        cursor.value = 'grab'
        regionAnnotation.highlight = true
        found = i
      } else {
        regionAnnotation.highlight = false
      }
    }
    if (typeof found === 'number') {
      activeContext = {
        index: found
      }
    } else {
      activeContext = undefined
      cursor.value = 'crosshair'
    }
  } else if (annotationStore.mode === 'skeleton' && preferenceStore.skeletons) {
    // create a skeleton
    if (createContext) {
      createContext.skeletonAnnotation.ratio =
        Math.sqrt((mouseX - createContext.mouseDownX) ** 2 + (mouseY - createContext.mouseDownY) ** 2) / 10
    }
    // drag the skeleton
    if (dragContext) {
      const skeletonAnnotation = dragContext.skeletonAnnotation
      const deltaX = mouseX - dragContext.mousedownX
      const deltaY = mouseY - dragContext.mousedownY
      dragContext.mousedownX = mouseX
      dragContext.mousedownY = mouseY
      if (dragContext.type === 'moving') {
        skeletonAnnotation.move(deltaX, deltaY)
      } else if (dragContext.type === 'sizing') {
        const point = dragContext.nearPoint
        point.x = mouseX
        point.y = mouseY
      }
    }
    // highlight the skeleton
    let found
    for (let i = 0; i < annotationList.value.length; i++) {
      const skeletonAnnotation = annotationList.value[i]
      let nearPoint
      for (const point of skeletonAnnotation.pointList) {
        if (skeletonAnnotation.nearPoint(mouseX, mouseY, point)) {
          nearPoint = point
          status.value.message = point.name
          break
        }
      }
      if (!found && nearPoint) {
        if (nearPoint.name === 'center') {
          cursor.value = 'grab'
        } else {
          cursor.value = 'move'
        }
        skeletonAnnotation.highlight = true
        found = i
      } else {
        skeletonAnnotation.highlight = false
      }
    }
    if (typeof found === 'number') {
      activeContext = {
        index: found
      }
    } else {
      status.value.message = ''
      activeContext = undefined
      cursor.value = 'crosshair'
    }
  }
}
const handleMousedown = (event) => {
  const [mouseX, mouseY] = getMouseLocation(event)
  if (annotationStore.mode === 'object' && preferenceStore.objects) {
    if (!canAnnotateObject.value) {
      const msg =
        mainStore.selectedTask === 'Task 2.1 VQA'
          ? 'Please select a VQA segment before annotating objects.'
          : 'Please select a command before annotating objects.'
      utils.notify(msg, 'warning')
      return
    }
    // drag
    let found = false
    for (let i = 0; i < annotationList.value.length; i++) {
      let objectAnnotation = annotationList.value[i]
      if (objectAnnotation.highlight) {
        found = true
        if (shiftDown.value) {
          objectAnnotation = objectAnnotation.clone()
          annotationList.value.push(objectAnnotation)
        }
        let type = 'moving'
        if (
          objectAnnotation.nearTopLeftAnchor(mouseX, mouseY) ||
          objectAnnotation.nearTopRightAnchor(mouseX, mouseY) ||
          objectAnnotation.nearBottomLeftAnchor(mouseX, mouseY) ||
          objectAnnotation.nearBottomRightAnchor(mouseX, mouseY)
        ) {
          type = 'cornerSizing'
        } else if (objectAnnotation.nearTopAnchor(mouseX, mouseY)) {
          type = 'topSizing'
        } else if (objectAnnotation.nearBottomAnchor(mouseX, mouseY)) {
          type = 'bottomSizing'
        } else if (objectAnnotation.nearLeftAnchor(mouseX, mouseY)) {
          type = 'leftSizing'
        } else if (objectAnnotation.nearRightAnchor(mouseX, mouseY)) {
          type = 'rightSizing'
        }
        dragContext = {
          index: i,
          type: type,
          x: objectAnnotation.x,
          y: objectAnnotation.y,
          width: objectAnnotation.width,
          height: objectAnnotation.height,
          mousedownX: mouseX,
          mousedownY: mouseY,
          oppositeAnchor: type === 'cornerSizing' ? objectAnnotation.oppositeAnchor(mouseX, mouseY) : undefined
        }
        break
      }
    }
    // creating an object
    if (!found && !createContext) {
      if (!annotationStore.objectAnnotationListMap[currentFrame.value]) {
        annotationStore.objectAnnotationListMap[currentFrame.value] = []
      }
      const objectAnnotation = new ObjectAnnotation(mouseX, mouseY, 0, 0)
      // Initialize labelText for Task 1.2
      if (mainStore.selectedTask === 'Task 1.2 emotion') {
        objectAnnotation.labelText = ''
      }
      createContext = {
        index: annotationList.value.length,
        x: objectAnnotation.x,
        y: objectAnnotation.y,
        mousedownX: mouseX,
        mousedownY: mouseY
      }
      annotationList.value.push(objectAnnotation)
    }
  } else if (annotationStore.mode === 'region' && preferenceStore.regions) {
    // drag
    let found = false
    for (let regionAnnotation of annotationList.value) {
      if (regionAnnotation.highlight) {
        found = true
        let nearPoint
        for (const point of regionAnnotation.pointList) {
          if (regionAnnotation.nearPoint(mouseX, mouseY, point)) {
            nearPoint = point
            break
          }
        }
        if (backspaceDown.value && nearPoint) {
          if (regionAnnotation.pointList.length <= 3) {
            utils.notify('At least 3 points.', 'warning')
          } else {
            regionAnnotation.pointList.splice(regionAnnotation.pointList.indexOf(nearPoint), 1)
          }
        } else if (altDown.value && !nearPoint) {
          let pointIndexList = regionAnnotation.getPointIndexListOfBoundary(mouseX, mouseY)
          const minIndex = Math.min(...pointIndexList)
          const maxIndex = Math.max(...pointIndexList)
          let newPoint = {
            x: mouseX,
            y: mouseY
          }
          if (minIndex === 0 && maxIndex === regionAnnotation.pointList.length - 1) {
            regionAnnotation.pointList.push(newPoint)
            newPoint = regionAnnotation.pointList[regionAnnotation.pointList.length - 1]
          } else {
            regionAnnotation.pointList.splice(minIndex + 1, 0, newPoint)
            newPoint = regionAnnotation.pointList[minIndex + 1]
          }
          dragContext = {
            type: 'sizing',
            regionAnnotation: regionAnnotation,
            nearPoint: newPoint,
            mousedownX: mouseX,
            mousedownY: mouseY
          }
        } else {
          if (shiftDown.value && !nearPoint) {
            regionAnnotation = regionAnnotation.clone()
            annotationList.value.push(regionAnnotation)
            regionAnnotation = annotationList.value[annotationList.value.length - 1]
          }
          dragContext = {
            type: nearPoint ? 'sizing' : 'moving',
            regionAnnotation: regionAnnotation,
            nearPoint: nearPoint,
            mousedownX: mouseX,
            mousedownY: mouseY
          }
        }
        break
      }
    }
    // creating a region
    if (!found && !createContext) {
      if (!annotationStore.regionAnnotationListMap[currentFrame.value]) {
        annotationStore.regionAnnotationListMap[currentFrame.value] = []
      }
      const regionAnnotation = new RegionAnnotation([
        {
          x: mouseX,
          y: mouseY
        }
      ])
      annotationList.value.push(regionAnnotation)
      createContext = {
        regionAnnotation: annotationList.value[annotationList.value.length - 1]
      }
    }
  } else if (annotationStore.mode === 'skeleton' && preferenceStore.skeletons) {
    // drag
    let found = false
    for (let skeletonAnnotation of annotationList.value) {
      if (skeletonAnnotation.highlight) {
        found = true
        let nearPoint
        // special order, see: https://github.com/anucvml/vidat/issues/69
        for (let i = 1; i < skeletonAnnotation.pointList.length; i++) {
          const point = skeletonAnnotation.pointList[i]
          if (skeletonAnnotation.nearPoint(mouseX, mouseY, point)) {
            nearPoint = point
            break
          }
        }
        const centerPoint = skeletonAnnotation.pointList[0]
        if (!nearPoint && skeletonAnnotation.nearPoint(mouseX, mouseY, centerPoint)) nearPoint = centerPoint
        if (shiftDown.value && nearPoint && nearPoint.name === 'center') {
          skeletonAnnotation = skeletonAnnotation.clone()
          annotationList.value.push(skeletonAnnotation)
          skeletonAnnotation = annotationList.value[annotationList.value.length - 1]
        }
        dragContext = {
          type: nearPoint && nearPoint.name !== 'center' ? 'sizing' : 'moving',
          skeletonAnnotation: skeletonAnnotation,
          nearPoint: nearPoint,
          mousedownX: mouseX,
          mousedownY: mouseY
        }
        break
      }
    }
    // creating a skeleton
    if (!found && !createContext) {
      if (!annotationStore.skeletonAnnotationListMap[currentFrame.value]) {
        annotationStore.skeletonAnnotationListMap[currentFrame.value] = []
      }
      const skeletonAnnotation = new SkeletonAnnotation(mouseX, mouseY, annotationStore.skeletonTypeId)
      annotationList.value.push(skeletonAnnotation)
      createContext = {
        skeletonAnnotation: annotationList.value[annotationList.value.length - 1],
        mouseDownX: mouseX,
        mouseDownY: mouseY
      }
    }
  }
}
const handleMouseupAndMouseout = (event) => {
  const [mouseX, mouseY] = getMouseLocation(event)
  if (event.type === 'mouseout') {
    status.value = undefined
  }
  if (annotationStore.mode === 'object' && preferenceStore.objects) {
    if (!canAnnotateObject.value) return
    if (createContext) {
      const activeAnnotation = annotationList.value[createContext.index]
      if (activeAnnotation.width < 8 || activeAnnotation.height < 8) {
        utils.notify('The object is too small. At least 8x8.', 'warning')
        annotationList.value.splice(createContext.index, 1)
      } else {
        createContext = undefined
        
        // Task 2.2.2: Save object to recommendations
        if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
            mainStore.selectedTask22SubTask === '2.2.2') {
          saveObjectToTask222Recommendations(activeAnnotation)
        }
        // Task 2.1: link created object to selected VQA segment (no time constraint)
        if (mainStore.selectedTask === 'Task 2.1 VQA' &&
            mainStore.selectedVQAItemId !== null &&
            Array.isArray(mainStore.vqaData)) {
          if (!activeAnnotation._vid) {
            activeAnnotation._vid = `obj-${Date.now()}-${Math.random()}`
          }
          const seg = mainStore.vqaData[mainStore.selectedVQAItemId]
          if (seg) {
            if (!Array.isArray(seg.object_list)) seg.object_list = []
            const exists = seg.object_list.some(ref => ref.id === activeAnnotation._vid)
            if (!exists) {
              seg.object_list.push({ id: activeAnnotation._vid, frame: currentFrame.value })
            }
          }
        }
        // Task 1.1: link created object to selected command (no time constraint)
        if (mainStore.selectedTask === 'Task 1.1 moment prediction' &&
            mainStore.selectedCommandItemId !== null &&
            Array.isArray(mainStore.task11CommandData)) {
          if (!activeAnnotation._vid) {
            activeAnnotation._vid = `obj-${Date.now()}-${Math.random()}`
          }
          const cmd = mainStore.task11CommandData[mainStore.selectedCommandItemId]
          if (cmd) {
            if (!Array.isArray(cmd.object_list)) cmd.object_list = []
            const exists = cmd.object_list.some(ref => ref.id === activeAnnotation._vid)
            if (!exists) {
              cmd.object_list.push({ id: activeAnnotation._vid, frame: currentFrame.value })
            }
          }
        }
        // Task 3.2 long-term: object stays in list, LongTermMemoryTable watch adds to ltm.objects (no popup)
        if (mainStore.selectedTask === 'Task 3.2 memory agent' &&
            mainStore.task32DrawingTarget === 'long-term') {
          utils.notify('Object added to Long Term Memory', 'positive')
          createContext = undefined
          return
        }
        // Task 3.2 short-term: add to selected short-term item, keep bbox on canvas (no popup)
        if (mainStore.selectedTask === 'Task 3.2 memory agent' &&
            mainStore.task32DrawingTarget === 'short-term' &&
            mainStore.selectedShortTermMemoryId) {
          const stmItem = mainStore.task32ShortTermMemory.find((m) => m.id === mainStore.selectedShortTermMemoryId)
          if (stmItem && !stmItem.object) {
            const frame = currentFrame.value
            const time = utils.index2time(frame)
            const objectId = `stm_obj_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
            stmItem.object = {
              object_id: objectId,
              role: '',
              bbox: [activeAnnotation.x, activeAnnotation.y, activeAnnotation.x + activeAnnotation.width, activeAnnotation.y + activeAnnotation.height],
              frame: frame,
              time: parseFloat(time.toFixed(2))
            }
            // Mark canvas object so we can clear it when switching to long-term
            activeAnnotation._stmObjectId = objectId
            utils.notify('Object linked to short-term memory', 'positive')
            createContext = undefined
            return
          }
        }
        
        if (preferenceStore.showPopup) {
          popup.value = {
            x: event.offsetX,
            y: event.offsetY
          }
          showPopup.value = true
        }
        autoFocus()
      }
      createContext = undefined
    }
    if (dragContext && event.type === 'mouseup') {
      dragContext = undefined
    }
  } else if (annotationStore.mode === 'region' && preferenceStore.regions) {
    if (createContext) {
      // handle mouseout
      if (event.type === 'mouseout') {
        createContext = undefined
        return
      }
      const pointList = createContext.regionAnnotation.pointList
      // finish
      if (
        pointList.length >= 3 &&
        (createContext.regionAnnotation.nearPoint(mouseX, mouseY, pointList[0]) ||
          createContext.regionAnnotation.nearPoint(mouseX, mouseY, pointList[pointList.length - 2]))
      ) {
        pointList.pop()
        if (preferenceStore.showPopup) {
          popup.value = {
            x: event.offsetX,
            y: event.offsetY
          }
          showPopup.value = true
        }
        autoFocus()
        createContext = undefined
      } else {
        // add new point
        pointList.push({
          x: mouseX,
          y: mouseY
        })
      }
    }
    if (dragContext && event.type === 'mouseup') {
      dragContext = undefined
    }
  } else if (annotationStore.mode === 'skeleton' && preferenceStore.skeletons) {
    if (createContext) {
      if (preferenceStore.showPopup) {
        popup.value = {
          x: event.offsetX,
          y: event.offsetY
        }
        showPopup.value = true
      }
      autoFocus()
      createContext = undefined
    }
    if (dragContext && event.type === 'mouseup') {
      dragContext = undefined
    }
  }
  actionIndicatorStyle.value = {
    bottom: '0'
  }
}
const handleMouseenter = (event) => {
  const [mouseX, mouseY] = getMouseLocation(event)
  status.value = {
    x: mouseX,
    y: mouseY
  }
  // if left button of mouse is not pressed when entering the canvas, drag stops
  if (event.buttons !== 1 && dragContext) {
    dragContext = undefined
  }
}

/// handlers for mobile
const getTouchLocation = (event) => {
  let currentTargetRect = canvas.value.getBoundingClientRect()
  const mouseX =
    ((event.touches[0].clientX - currentTargetRect.left) / canvas.value.clientWidth) * annotationStore.video.width
  const mouseY =
    ((event.touches[0].clientY - currentTargetRect.top) / canvas.value.clientHeight) * annotationStore.video.height
  return [mouseX, mouseY]
}
const handleTouchstart = (event) => {
  canvas.value.focus()
  const [mouseX, mouseY] = getTouchLocation(event)
  if (annotationStore.mode === 'object' && preferenceStore.objects) {
    if (!canAnnotateObject.value) {
      const msg =
        mainStore.selectedTask === 'Task 2.1 VQA'
          ? 'Please select a VQA segment before annotating objects.'
          : 'Please select a command before annotating objects.'
      utils.notify(msg, 'warning')
      return
    }
    let [objectAnnotation, index, type] = getCurrentObjectAnnotation(mouseX, mouseY)
    if (objectAnnotation) {
      if (annotationStore.delMode) {
        annotationList.value.splice(index, 1)
      } else {
        if (annotationStore.copyMode) {
          annotationList.value.push(objectAnnotation.clone())
          type = 'moving'
        }
        dragContext = {
          index: index,
          type: type,
          x: objectAnnotation.x,
          y: objectAnnotation.y,
          width: objectAnnotation.width,
          height: objectAnnotation.height,
          mousedownX: mouseX,
          mousedownY: mouseY,
          oppositeAnchor: type === 'cornerSizing' ? objectAnnotation.oppositeAnchor(mouseX, mouseY) : undefined
        }
      }
    } else if (!createContext && !annotationStore.delMode && !annotationStore.copyMode) {
      if (!annotationStore.objectAnnotationListMap[currentFrame.value]) {
        annotationStore.objectAnnotationListMap[currentFrame.value] = []
      }
      const objectAnnotation = new ObjectAnnotation(mouseX, mouseY, 0, 0)
      // Initialize labelText for Task 1.2
      if (mainStore.selectedTask === 'Task 1.2 emotion') {
        objectAnnotation.labelText = ''
      }
      objectAnnotation.highlight = true
      createContext = {
        index: annotationList.value.length,
        x: objectAnnotation.x,
        y: objectAnnotation.y,
        mousedownX: mouseX,
        mousedownY: mouseY
      }
      annotationList.value.push(objectAnnotation)
    }
  } else if (annotationStore.mode === 'region' && preferenceStore.regions) {
    // add point when creating
    if (createContext) {
      const pointList = createContext.regionAnnotation.pointList
      // finish
      if (
        pointList.length >= 3 &&
        (createContext.regionAnnotation.nearPoint(mouseX, mouseY, pointList[0]) ||
          createContext.regionAnnotation.nearPoint(mouseX, mouseY, pointList.at(-1)))
      ) {
        table.value.focusLast()
        createContext.regionAnnotation.highlight = false
        createContext = undefined
      } else {
        // add new point
        pointList.push({
          x: mouseX,
          y: mouseY
        })
      }
      return
    }
    let [regionAnnotation, index, nearPoint, nearPointIndex, type] = getCurrentRegionAnnotation(mouseX, mouseY)
    if (regionAnnotation) {
      if (annotationStore.delMode) {
        annotationList.value.splice(index, 1)
      } else if (annotationStore.delPointMode) {
        if (regionAnnotation.pointList.length <= 3) {
          utils.notify('At least 3 points.', 'warning')
        } else {
          regionAnnotation.pointList.splice(nearPointIndex, 1)
        }
      } else {
        if (annotationStore.copyMode) {
          annotationList.value.push(regionAnnotation.clone())
          type = 'moving'
        } else if (annotationStore.addPointMode) {
          let pointIndexList = regionAnnotation.getPointIndexListOfBoundary(mouseX, mouseY)
          const minIndex = Math.min(...pointIndexList)
          const maxIndex = Math.max(...pointIndexList)
          nearPoint = {
            x: mouseX,
            y: mouseY
          }
          if (minIndex === 0 && maxIndex === regionAnnotation.pointList.length - 1) {
            regionAnnotation.pointList.push(nearPoint)
            nearPoint = regionAnnotation.pointList[regionAnnotation.pointList.length - 1]
          } else {
            regionAnnotation.pointList.splice(minIndex + 1, 0, nearPoint)
            nearPoint = regionAnnotation.pointList[minIndex + 1]
          }
          type = 'sizing'
        }
        dragContext = {
          type: type,
          regionAnnotation: regionAnnotation,
          nearPoint: nearPoint,
          mousedownX: mouseX,
          mousedownY: mouseY
        }
      }
    }
    // creating a region
    else if (
      !createContext &&
      !annotationStore.delMode &&
      !annotationStore.copyMode &&
      !annotationStore.addPointMode &&
      !annotationStore.delPointMode
    ) {
      if (!annotationStore.regionAnnotationListMap[currentFrame.value]) {
        annotationStore.regionAnnotationListMap[currentFrame.value] = []
      }
      const regionAnnotation = new RegionAnnotation([
        {
          x: mouseX,
          y: mouseY
        }
      ])
      regionAnnotation.highlight = true
      annotationList.value.push(regionAnnotation)
      createContext = {
        regionAnnotation: annotationList.value[annotationList.value.length - 1]
      }
    }
  } else if (annotationStore.mode === 'skeleton' && preferenceStore.skeletons) {
    let [skeletonAnnotation, index, nearPoint, type] = getCurrentSkeletonAnnotation(mouseX, mouseY)
    if (skeletonAnnotation) {
      if (annotationStore.delMode) {
        annotationList.value.splice(index, 1)
      } else if (annotationStore.indicatingMode) {
        status.value = {
          message: nearPoint.name,
          x: mouseX,
          y: mouseY
        }
      } else if (annotationStore.copyMode && nearPoint && nearPoint.name === 'center') {
        skeletonAnnotation.highlight = false
        skeletonAnnotation = skeletonAnnotation.clone()
        skeletonAnnotation.highlight = true
        annotationList.value.push(skeletonAnnotation)
        skeletonAnnotation = annotationList.value[annotationList.value.length - 1]
      }
      if (
        !(annotationStore.copyMode || annotationStore.delMode || annotationStore.indicatingMode) ||
        nearPoint.name === 'center'
      ) {
        dragContext = {
          type: type,
          skeletonAnnotation: skeletonAnnotation,
          nearPoint: nearPoint,
          mousedownX: mouseX,
          mousedownY: mouseY
        }
        if (nearPoint && nearPoint.name !== 'center') {
          status.value = {
            message: nearPoint.name
          }
        }
      }
    }
    // creating a skeleton
    else if (
      !createContext &&
      !annotationStore.copyMode &&
      !annotationStore.delMode &&
      !annotationStore.indicatingMode
    ) {
      if (!annotationStore.skeletonAnnotationListMap[currentFrame.value]) {
        annotationStore.skeletonAnnotationListMap[currentFrame.value] = []
      }
      const skeletonAnnotation = new SkeletonAnnotation(mouseX, mouseY, annotationStore.skeletonTypeId)
      skeletonAnnotation.highlight = true
      annotationList.value.push(skeletonAnnotation)
      createContext = {
        skeletonAnnotation: annotationList.value[annotationList.value.length - 1],
        mouseDownX: mouseX,
        mouseDownY: mouseY
      }
    }
  }
}
const handleTouchmove = (event) => {
  const [mouseX, mouseY] = getTouchLocation(event)
  // status
  if (status.value) {
    status.value.x = mouseX
    status.value.y = mouseY
  } else {
    status.value = {
      x: mouseX,
      y: mouseY
    }
  }
  if (mouseX > annotationStore.video.width / 2 && mouseY > annotationStore.video.height / 2) {
    statusStyle.value = {
      ...statusBaseStyle,
      top: '1px',
      left: '1px'
    }
  } else {
    statusStyle.value = {
      ...statusBaseStyle,
      bottom: '1px',
      right: '1px'
    }
  }
  if (mouseX < annotationStore.video.width / 2 && mouseY > annotationStore.video.height / 2) {
    actionIndicatorStyle.value = {
      top: '0'
    }
  } else {
    actionIndicatorStyle.value = {
      bottom: '0'
    }
  }
  if (annotationStore.mode === 'object' && preferenceStore.objects) {
    // creating an object
    if (createContext) {
      const activeAnnotation = annotationList.value[createContext.index]
      const deltaX = mouseX - createContext.mousedownX
      const deltaY = mouseY - createContext.mousedownY
      activeAnnotation.resize(createContext.x, createContext.y, deltaX, deltaY)
    }
    // drag the object
    if (dragContext) {
      const activeAnnotation = annotationList.value[dragContext.index]
      const deltaX = mouseX - dragContext.mousedownX
      const deltaY = mouseY - dragContext.mousedownY
      if (dragContext.type === 'moving') {
        activeAnnotation.resize(dragContext.x + deltaX, dragContext.y + deltaY)
      } else if (dragContext.type === 'cornerSizing') {
        const oppositeAnchor = dragContext.oppositeAnchor
        activeAnnotation.resize(
          oppositeAnchor.x,
          oppositeAnchor.y,
          (oppositeAnchor.x > dragContext.x ? -dragContext.width : dragContext.width) + deltaX,
          (oppositeAnchor.y > dragContext.y ? -dragContext.height : dragContext.height) + deltaY
        )
      } else if (dragContext.type === 'topSizing') {
        activeAnnotation.resize(undefined, mouseY, undefined, dragContext.height - deltaY)
      } else if (dragContext.type === 'bottomSizing') {
        activeAnnotation.resize(
          undefined,
          mouseY > dragContext.y ? undefined : mouseY,
          undefined,
          mouseY > dragContext.y ? dragContext.height + deltaY : dragContext.y - mouseY
        )
      } else if (dragContext.type === 'leftSizing') {
        activeAnnotation.resize(mouseX, undefined, dragContext.width - deltaX)
      } else if (dragContext.type === 'rightSizing') {
        activeAnnotation.resize(
          mouseX > dragContext.x ? undefined : mouseX,
          undefined,
          mouseX > dragContext.x ? dragContext.width + deltaX : dragContext.x - mouseX
        )
      }
    }
  } else if (annotationStore.mode === 'region' && preferenceStore.regions) {
    if (dragContext) {
      const activeAnnotation = dragContext.regionAnnotation
      const deltaX = mouseX - dragContext.mousedownX
      const deltaY = mouseY - dragContext.mousedownY
      dragContext.mousedownX = mouseX
      dragContext.mousedownY = mouseY
      if (dragContext.type === 'moving') {
        activeAnnotation.move(deltaX, deltaY)
      } else if (dragContext.type === 'sizing') {
        const point = dragContext.nearPoint
        point.x = mouseX
        point.y = mouseY
      }
    }
  } else if (annotationStore.mode === 'skeleton' && preferenceStore.skeletons) {
    // create a skeleton
    if (createContext) {
      createContext.skeletonAnnotation.ratio =
        Math.sqrt((mouseX - createContext.mouseDownX) ** 2 + (mouseY - createContext.mouseDownY) ** 2) / 10
    }
    if (dragContext) {
      const skeletonAnnotation = dragContext.skeletonAnnotation
      const deltaX = mouseX - dragContext.mousedownX
      const deltaY = mouseY - dragContext.mousedownY
      dragContext.mousedownX = mouseX
      dragContext.mousedownY = mouseY
      if (dragContext.type === 'moving') {
        skeletonAnnotation.move(deltaX, deltaY)
      } else if (dragContext.type === 'sizing') {
        const point = dragContext.nearPoint
        point.x = mouseX
        point.y = mouseY
      }
    }
  }
}
const handleTouchend = () => {
  // status
  status.value = undefined
  if (annotationStore.mode === 'object' && preferenceStore.objects) {
    if (!canAnnotateObject.value) return
    if (createContext) {
      const activeAnnotation = annotationList.value[createContext.index]
      activeAnnotation.highlight = false
      if (activeAnnotation.width < 8 || activeAnnotation.height < 8) {
        utils.notify('The object is too small. At least 8x8.', 'warning')
        annotationList.value.splice(createContext.index, 1)
      } else {
        // Task 2.2.2: Save object to recommendations
        if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
            mainStore.selectedTask22SubTask === '2.2.2') {
          saveObjectToTask222Recommendations(activeAnnotation)
        }
        // Task 2.1: link created object to selected VQA segment (no time constraint)
        if (mainStore.selectedTask === 'Task 2.1 VQA' &&
            mainStore.selectedVQAItemId !== null &&
            Array.isArray(mainStore.vqaData)) {
          if (!activeAnnotation._vid) {
            activeAnnotation._vid = `obj-${Date.now()}-${Math.random()}`
          }
          const seg = mainStore.vqaData[mainStore.selectedVQAItemId]
          if (seg) {
            if (!Array.isArray(seg.object_list)) seg.object_list = []
            const exists = seg.object_list.some(ref => ref.id === activeAnnotation._vid)
            if (!exists) {
              seg.object_list.push({ id: activeAnnotation._vid, frame: currentFrame.value })
            }
          }
        }
        // Task 1.1: link created object to selected command (no time constraint)
        if (mainStore.selectedTask === 'Task 1.1 moment prediction' &&
            mainStore.selectedCommandItemId !== null &&
            Array.isArray(mainStore.task11CommandData)) {
          if (!activeAnnotation._vid) {
            activeAnnotation._vid = `obj-${Date.now()}-${Math.random()}`
          }
          const cmd = mainStore.task11CommandData[mainStore.selectedCommandItemId]
          if (cmd) {
            if (!Array.isArray(cmd.object_list)) cmd.object_list = []
            const exists = cmd.object_list.some(ref => ref.id === activeAnnotation._vid)
            if (!exists) {
              cmd.object_list.push({ id: activeAnnotation._vid, frame: currentFrame.value })
            }
          }
        }
        
        createContext = undefined
        table.value.focusLast()
      }
      createContext = undefined
    }
    if (dragContext) {
      annotationList.value[dragContext.index].highlight = false
      dragContext = undefined
    }
  } else if (annotationStore.mode === 'region' && preferenceStore.objects) {
    if (dragContext) {
      dragContext.regionAnnotation.highlight = false
      dragContext = undefined
    }
  } else if (annotationStore.mode === 'skeleton' && preferenceStore.objects) {
    if (createContext) {
      table.value.focusLast()
      createContext.skeletonAnnotation.highlight = false
      createContext = undefined
    }
    if (dragContext) {
      dragContext.skeletonAnnotation.highlight = false
      dragContext = undefined
    }
  }
  actionIndicatorStyle.value = {
    bottom: '0'
  }
}

/// zoom
const handleZoomClick = () => {
  mainStore.zoom = !mainStore.zoom
}

// Sync object annotations to recommendation object_list for Task 2.2.2
watch(() => annotationStore.objectAnnotationListMap, (newObjectMap) => {
  if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
      mainStore.selectedTask22SubTask === '2.2.2' &&
      Array.isArray(mainStore.task222EditingObjectsRecommendationId) &&
      mainStore.task222EditingObjectsRecommendationId.length > 0) {
    
    const recommendationId = mainStore.task222EditingObjectsRecommendationId[0]
    const recommendation = mainStore.task222AcceptedRecommendations.find(
      rec => rec.id === recommendationId
    )
    
    if (recommendation && recommendation.time_interval) {
      // Get time interval bounds
      const startFrame = utils.time2index(recommendation.time_interval[0])
      const endFrame = utils.time2index(recommendation.time_interval[1])
      
      // Filter objects within the time interval
      const filteredObjectMap = {}
      Object.entries(newObjectMap).forEach(([frame, objects]) => {
        const frameNum = parseInt(frame)
        if (frameNum >= startFrame && frameNum <= endFrame && objects.length > 0) {
          filteredObjectMap[frame] = objects.map(obj => ({
            x: obj.x,
            y: obj.y,
            width: obj.width,
            height: obj.height,
            labelId: obj.labelId,
            color: obj.color,
            instance: obj.instance,
            score: obj.score,
            labelText: obj.labelText,
            expectedResponse: obj.expectedResponse
          }))
        }
      })
      
      // Update recommendation object_list
      recommendation.object_list = filteredObjectMap
      
      // Force update to trigger reactivity
      mainStore.task222AcceptedRecommendations = [...mainStore.task222AcceptedRecommendations]
    }
  }
}, { deep: true })

// Load objects from recommendation when switching to object mode
watch(() => mainStore.task222EditingObjectsRecommendationId, (newRecommendationIds, oldRecommendationIds) => {
  const newRecommendationId = Array.isArray(newRecommendationIds) && newRecommendationIds.length > 0 ? newRecommendationIds[0] : null
  if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
      mainStore.selectedTask22SubTask === '2.2.2' &&
      newRecommendationId) {
    
    const recommendation = mainStore.task222AcceptedRecommendations.find(rec => rec.id === newRecommendationId)
    
    if (recommendation && recommendation.object_list) {
      // Clear current object annotations
      annotationStore.objectAnnotationListMap = {}
      
      // Load objects from recommendation
      Object.entries(recommendation.object_list).forEach(([frame, objects]) => {
        const frameObjects = objects.map(objData => {
          const obj = new ObjectAnnotation(
            objData.x,
            objData.y,
            objData.width,
            objData.height,
            objData.labelId,
            objData.color,
            objData.instance,
            objData.score
          )
          if (objData.labelText) obj.labelText = objData.labelText
          if (objData.expectedResponse) obj.expectedResponse = objData.expectedResponse
          return obj
        })
        annotationStore.objectAnnotationListMap[frame] = frameObjects
      })
    }
  }
})

</script>