<template>
  <q-card flat class="q-pa-md">
    <q-card-section class="q-pa-none q-pb-md">
      <div class="text-h6">Accepted Recommendation List</div>
      <div class="text-caption text-positive q-mt-sm">
        Current time interval: {{ utils.toFixed2(currentStartTime) }}s -
        {{ utils.toFixed2(currentEndTime) }}s
      </div>
      <div class="text-caption text-negative q-mt-sm">
        Note: When dragging the row to reorder, please place your cursor on 'ID' or 'No.' column.
        Do not click action text box and drag on it directly.
      </div>
    </q-card-section>

    <q-table
      flat
      bordered
      :rows="sortedAcceptedRecommendations"
      :columns="columns"
      row-key="id"
      v-model:pagination="pagination"
      :rows-per-page-options="[5, 10, 20, 50, 0]"
      :loading="loading"
    >
      <template v-slot:body="props">
        <q-tr
          :props="props"
          draggable="true"
          @dragstart="onDragStart($event, props.row)"
          @dragover.prevent
          @drop="onDrop($event, props.row)"
          @click="handleRowClick($event, props.row)"
          :class="{
            'drag-over': dragOverIndex === props.rowIndex,
            'editing-time': mainStore.task222EditingTimeRecommendationId === props.row.id,
            'highlighted': props.row.id === highlightedRowId,
            'selected-objects': props.row.selected_for_objects,
            'needs-time-interval': props.row.selected_for_objects && !props.row.time_interval
          }"
        >
          <!-- 1. 单选圆圈 -->
          <q-td key="select" :props="props">
            <q-radio
              v-if="props.row.id"
              v-model="selectedRecommendationId"
              :val="props.row.id"
              dense
              @update:model-value="handleRadioChange(props.row)"
            />
            <q-tooltip v-if="props.row.selected_for_objects && !props.row.time_interval">
              This recommendation is selected but needs time interval to enable object editing
            </q-tooltip>
          </q-td>
          <q-td key="displayIndex" :props="props">
            {{ getDisplayIndex(props.row) }}
          </q-td>
          <q-td key="original_id" :props="props">
            {{ props.row.original_id }}
          </q-td>
          <q-td key="action" :props="props">
            <div class="action-cell">
              <textarea
                v-model="props.row.action"
                class="action-textarea"
                @input="handleActionChange(props.row)"
                :style="{
                  width: '100%',
                  minHeight: '40px',
                  maxHeight: '200px',
                  whiteSpace: 'pre-wrap',
                  wordBreak: 'break-word',
                  overflowWrap: 'break-word',
                  lineHeight: '1.4',
                  resize: 'vertical',  //右侧上下滑动进度条，默认开启
                  padding: '4px',
                  border: 'none',
                  borderRadius: '4px',
                  fontFamily: 'inherit',
                  fontSize: 'inherit',
                  backgroundColor: 'transparent'
                }"
                rows="1"
              />
            </div>
          </q-td>
          
          <q-td key="time_interval" :props="props">
            <div v-if="props.row.time_interval" class="time-interval-cell">
              <div class="time-interval-content">
                Start: {{ utils.toFixed2(props.row.time_interval[0]) }}s<br />
                End: {{ utils.toFixed2(props.row.time_interval[1]) }}s
              </div>
              <div class="time-interval-actions">
                <q-btn
                  flat
                  dense
                  icon="edit"
                  size="sm"
                  @click.stop="handleSetTime(props.row)"
                >
                  <q-tooltip>Set current range as this action's time interval</q-tooltip>
                </q-btn>
              </div>
            </div>
            <q-btn
              v-else
              outline
              size="sm"
              label="Set Time"
              color="positive"
              @click.stop="handleSetTime(props.row)"
              :disabled="!isTimeRangeSet()"
            >
              <q-tooltip v-if="!isTimeRangeSet()">Please drag progress bar to set time range first</q-tooltip>
              <q-tooltip v-else>
                Set current time interval: {{ utils.toFixed2(currentStartTime) }}s -
                {{ utils.toFixed2(currentEndTime) }}s
              </q-tooltip>
            </q-btn>
          </q-td>
          <q-td key="delete" :props="props">
            <q-btn flat dense icon="delete" color="negative" @click.stop="removeAccepted(props.row)" />
          </q-td>
          <q-td key="type" :props="props">
            <div class="type-cell">
              <span v-if="props.row.type.length <= 20">{{ props.row.type }}</span>
              <template v-else>
                <span v-if="!expandedTypes[props.row.id]">
                  {{ props.row.type.substring(0, 20) }}...
                  <q-btn flat dense icon="expand_more" size="xs" @click.stop="toggleTypeExpand(props.row.id)" />
                </span>
                <span v-else>
                  {{ props.row.type }}
                  <q-btn flat dense icon="expand_less" size="xs" @click.stop="toggleTypeExpand(props.row.id)" />
                </span>
              </template>
            </div>
          </q-td>
        </q-tr>
      </template>
    </q-table>

    <!-- Object 表格区域 -->
    <div id="object-table-container" v-if="shouldShowObjectsTable" class="q-mt-md">
      <div class="text-h6 q-mb-md">Objects for Selected Recommendation</div>
      <Task222ObjectsTable
        :recommendation-id="selectedRecommendationId"
        :recommendation-action="selectedRecommendationAction"
      />
    </div>
  </q-card>
</template>

<script setup>
import { computed, ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { usePreferenceStore } from '~/store/preference.js'
import utils from '~/libs/utils.js'
import Task222ObjectsTable from '~/pages/annotation/components/Task222ObjectsTable.vue'

/* ----------  store & 本地状态  ---------- */
const mainStore = useMainStore()
const annotationStore = useAnnotationStore()
const preferenceStore = usePreferenceStore()

const loading = ref(false)
const highlightedRowId = ref(null)
const highlightTimeout = ref(null)
const expandedTypes = ref({})
const draggedItem = ref(null)
const dragOverIndex = ref(-1)

/* ----------  单选圆圈核心状态  ---------- */
const selectedRecommendationId = ref(null) // 当前勾选的行 id

/* ----------  列定义  ---------- */
const columns = [
  { name: 'select', label: 'Select', field: 'selected_for_objects', align: 'center', style: 'width: 60px;' },
  { name: 'displayIndex', label: 'No.', field: 'displayIndex', align: 'left', style: 'width: 60px;' },
  { name: 'original_id', label: 'ID', field: 'original_id', align: 'left', style: 'width: 80px;' },
  { name: 'action', label: 'Action', field: 'action', align: 'left', style: 'min-width: 400px; max-width: 400px;' },
  { name: 'time_interval', label: 'Time Interval', field: 'time_interval', align: 'left', style: 'width: 200px;' },
  { name: 'delete', label: 'Delete', align: 'center', style: 'width: 70px;' },
  { name: 'type', label: 'Type', field: 'type', align: 'left', style: 'width: 150px; min-width: 150px; max-width: 150px;' }
]

const pagination = ref({ page: 1, rowsPerPage: 0, rowsPerPageOptions: [5, 10, 20, 50, 0] }) // 0 means "All"

/* ----------  计算属性  ---------- */
const currentStartTime = computed(() => utils.index2time(annotationStore.leftCurrentFrame))
const currentEndTime = computed(() => utils.index2time(annotationStore.rightCurrentFrame))

const sortedAcceptedRecommendations = computed(() => {
  if (!Array.isArray(mainStore.task222AcceptedRecommendations)) return []
  if (mainStore.task222SelectedSceneIndex == null) return []

  return mainStore.task222AcceptedRecommendations
    .filter(rec =>
      rec &&
      rec.scene_index === mainStore.task222SelectedSceneIndex &&
      rec.id != null && rec.id !== ''  
    )
    .map((rec, idx) => ({ ...rec, displayIndex: idx + 1 }))
})

const selectedRecommendationAction = computed(() => {
  const row = sortedAcceptedRecommendations.value.find(r => r.id === selectedRecommendationId.value)
  return row ? row.action : ''
})

// 判断是否应该显示 Objects 表格
const shouldShowObjectsTable = computed(() => {
  if (!selectedRecommendationId.value) return false
  
  // 检查选中的 recommendation 是否在当前场景中，并且确实被选中了
  const selectedRec = sortedAcceptedRecommendations.value.find(
    r => r.id === selectedRecommendationId.value && 
         r.selected_for_objects && 
         r.time_interval && 
         r.time_interval.length === 2
  )
  
  if (!selectedRec) return false
  
  // 如果当前有高亮的行，且高亮的行不是选中的行，则不显示 object 表格
  // 这样当点击其他行时，object 表格会消失，但选中状态保持不变
  if (highlightedRowId.value && highlightedRowId.value !== selectedRecommendationId.value) {
    return false
  }
  
  return true
})

/* ----------  方法  ---------- */
function toggleTypeExpand(id) {
  expandedTypes.value[id] = !expandedTypes.value[id]
}

function isTimeRangeSet() {
  return currentStartTime.value < currentEndTime.value
}

function getDisplayIndex(row) {
  return sortedAcceptedRecommendations.value.findIndex(r => r.id === row.id) + 1
}

/* 拖拽排序 */
function onDragStart(e, item) {
  draggedItem.value = item
  e.dataTransfer.effectAllowed = 'move'
  e.dataTransfer.setData('text/plain', item.id)
}
function onDrop(e, targetItem) {
  e.preventDefault()
  if (!draggedItem.value || draggedItem.value.id === targetItem.id) return
  const list = sortedAcceptedRecommendations.value
  const from = list.findIndex(r => r.id === draggedItem.value.id)
  const to = list.findIndex(r => r.id === targetItem.id)
  if (from === -1 || to === -1) return
  const newOrder = [...list]
  const [mv] = newOrder.splice(from, 1)
  newOrder.splice(to, 0, mv)
  // 写回 store（只替换当前 scene）
  const other = mainStore.task222AcceptedRecommendations.filter(r => r.scene_index !== mainStore.task222SelectedSceneIndex)
  mainStore.task222AcceptedRecommendations = [...other, ...newOrder]
  draggedItem.value = null
  dragOverIndex.value = -1
}

/* 行点击高亮 & 进度条跳转 */
function handleRowClick(event, row) {
  // 如果点击的是 select 列（radio 按钮），不处理，让 radio 的 handleRadioChange 处理
  if (event.target.closest('.q-radio') || event.target.closest('td[key="select"]')) {
    return
  }
  
  // 只处理有 time_interval 的行
  if (!row.time_interval || row.time_interval.length !== 2) return
  
  // 跳转进度条（不改变选中状态，但会通过 highlightedRowId 影响 object 表格的显示）
  annotationStore.leftCurrentFrame = utils.time2index(row.time_interval[0])
  annotationStore.rightCurrentFrame = utils.time2index(row.time_interval[1])
  highlightRow(row.id)
}
function highlightRow(id) {
  highlightedRowId.value = id
  if (highlightTimeout.value) clearTimeout(highlightTimeout.value)
  highlightTimeout.value = setTimeout(() => (highlightedRowId.value = null), 3000)
}

/* 点击 radio：处理选中/取消选中 */
function handleRadioChange(row) {
  // 注意：此时 selectedRecommendationId.value 已经被 v-model 更新了
  const newSelectedId = selectedRecommendationId.value
  
  // 如果取消选中（newSelectedId 为 null）
  if (!newSelectedId) {
    // 清除所有选中状态
    mainStore.task222AcceptedRecommendations.forEach(rec => {
      if (rec.scene_index === mainStore.task222SelectedSceneIndex) {
        rec.selected_for_objects = false
      }
    })
    mainStore.task222EditingObjectsRecommendationId = []
    
    // 清空对象模式
    annotationStore.mode = 'action'
    preferenceStore.objects = false
    
    // 强制触发响应式更新
    mainStore.task222AcceptedRecommendations = [...mainStore.task222AcceptedRecommendations]
    return
  }
  
  // 如果选中了某一行（newSelectedId === row.id）
  if (newSelectedId === row.id) {
    // 检查是否设置了时间间隔
    if (!row.time_interval || row.time_interval.length !== 2) {
      // 如果没有时间间隔，取消选中并提示
      selectedRecommendationId.value = null
      utils.notify('Please set time interval first', 'warning')
      return
    }
    
    // 先取消所有其他行的选中状态（只针对当前场景）
    mainStore.task222AcceptedRecommendations.forEach(rec => {
      if (rec.scene_index === mainStore.task222SelectedSceneIndex && rec.id !== row.id) {
        rec.selected_for_objects = false
      }
    })
    
    // 选中当前行
    const idx = mainStore.task222AcceptedRecommendations.findIndex(r => r.id === row.id)
    if (idx !== -1) {
      mainStore.task222AcceptedRecommendations[idx].selected_for_objects = true
    }
    
    mainStore.task222EditingObjectsRecommendationId = [row.id]
    
    // 切换到对象模式
    annotationStore.mode = 'object'
    preferenceStore.objects = true
    
    // 跳转到对应的时间区间
    if (row.time_interval && row.time_interval.length === 2) {
      annotationStore.leftCurrentFrame = utils.time2index(row.time_interval[0])
      annotationStore.rightCurrentFrame = utils.time2index(row.time_interval[1])
    }
    
    // 滚动到对象表格
    nextTick(() => {
      const el = document.getElementById('object-table-container')
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    })
    
    // 强制触发响应式更新
    mainStore.task222AcceptedRecommendations = [...mainStore.task222AcceptedRecommendations]
  }
}

/* action 编辑 */
function handleActionChange(row) {
  const idx = mainStore.task222AcceptedRecommendations.findIndex(r => r.id === row.id)
  if (idx !== -1) {
    const accepted = mainStore.task222AcceptedRecommendations[idx]
    const source = mainStore.recommendationData?.[accepted.scene_index]?.actions
      ?.find(action => action.id === accepted.original_id)
    accepted.original_action ??= source?.action ?? accepted.action
    accepted.action = row.action
    accepted.modified_content = row.action !== accepted.original_action ? row.action : ''
  }
}

/* 设时间区间 */
function handleSetTime(row) {
  if (!isTimeRangeSet()) {
    utils.notify('Please drag progress bar to set time range first', 'warning')
    return
  }
  const [s, e] = [currentStartTime.value, currentEndTime.value]
  const videoEnd = utils.index2time(annotationStore.video.frames)
  if (!Number.isFinite(s) || !Number.isFinite(e) || !Number.isFinite(videoEnd) ||
      s < 0 || s >= e || e > videoEnd) {
    utils.notify('Invalid time range: select a range within the video', 'negative')
    return
  }
  const idx = mainStore.task222AcceptedRecommendations.findIndex(r => r.id === row.id)
  if (idx !== -1) {
    mainStore.task222AcceptedRecommendations[idx].time_interval = [s, e]
    utils.notify(`Time interval set: ${utils.toFixed2(s)}s - ${utils.toFixed2(e)}s`, 'positive')
  }
}

/* 删行 */
function removeAccepted(row) {
  const idx = mainStore.task222AcceptedRecommendations.findIndex(r => r.id === row.id)
  if (idx === -1) return
  
  // 如果删除的是当前选中的行，清除选中状态
  if (selectedRecommendationId.value === row.id) {
    selectedRecommendationId.value = null
    mainStore.task222EditingObjectsRecommendationId = []
    
    // 清空对象模式
    annotationStore.mode = 'action'
    preferenceStore.objects = false
  }
  
  mainStore.task222AcceptedRecommendations.splice(idx, 1)
  utils.notify('Recommendation removed', 'positive')
}

/* ----------  监听器  ---------- */
// 监听 store 中的编辑状态变化，同步到本地
watch(
  () => mainStore.task222EditingObjectsRecommendationId,
  (newIds) => {
    if (!newIds || !Array.isArray(newIds) || newIds.length === 0) {
      selectedRecommendationId.value = null
      return
    }
    const newId = newIds[0]
    // 只有当 recommendation 已经设置了 time_interval 时才同步
    const rec = mainStore.task222AcceptedRecommendations.find(r => r.id === newId)
    if (rec && rec.time_interval && rec.time_interval.length === 2) {
      if (selectedRecommendationId.value !== newId) {
        selectedRecommendationId.value = newId
      }
    } else {
      selectedRecommendationId.value = null
    }
  }
)

// 切换场景时恢复当前场景的选中状态
watch(
  () => mainStore.task222SelectedSceneIndex,
  (newSceneIndex) => {
    // 查找当前场景中已选中的 recommendation
    const selectedInCurrentScene = mainStore.task222AcceptedRecommendations.find(
      rec => rec.scene_index === newSceneIndex && 
             rec.selected_for_objects && 
             rec.time_interval && 
             rec.time_interval.length === 2
    )
    
    if (selectedInCurrentScene) {
      // 如果当前场景有已选中的 recommendation，恢复选中状态
      selectedRecommendationId.value = selectedInCurrentScene.id
      mainStore.task222EditingObjectsRecommendationId = [selectedInCurrentScene.id]
      
      // 恢复对象模式
      annotationStore.mode = 'object'
      preferenceStore.objects = true
      
      // 跳转到对应的时间区间
      if (selectedInCurrentScene.time_interval && selectedInCurrentScene.time_interval.length === 2) {
        annotationStore.leftCurrentFrame = utils.time2index(selectedInCurrentScene.time_interval[0])
        annotationStore.rightCurrentFrame = utils.time2index(selectedInCurrentScene.time_interval[1])
      }
    } else {
      // 如果当前场景没有已选中的 recommendation，清除选中状态
      selectedRecommendationId.value = null
      mainStore.task222EditingObjectsRecommendationId = []
      
      // 清空对象模式
      annotationStore.mode = 'action'
      preferenceStore.objects = false
    }
  }
)

// **修改这个监听器：只在确实有多个被选中时才清理**
watch(
  () => mainStore.task222AcceptedRecommendations,
  (newRecommendations) => {
    // 计算当前场景有多少个被选中
    const selectedInCurrentScene = newRecommendations.filter(
      rec => rec.scene_index === mainStore.task222SelectedSceneIndex && rec.selected_for_objects
    ).length
    
    // 如果当前场景有多个被选中，只保留第一个
    if (selectedInCurrentScene > 1) {
      let firstSelectedId = null
      
      // 找到第一个被选中的
      const selectedRec = newRecommendations.find(
        rec => rec.scene_index === mainStore.task222SelectedSceneIndex && rec.selected_for_objects
      )
      
      if (selectedRec) {
        firstSelectedId = selectedRec.id
        
        // 清除其他选中状态
        newRecommendations.forEach(rec => {
          if (rec.scene_index === mainStore.task222SelectedSceneIndex && rec.id !== firstSelectedId) {
            rec.selected_for_objects = false
          }
        })
      }
    }
  },
  { deep: true }
)

/* 事件监听 */
function handleAcceptedIndicatorClick(e) {
  const rid = e.detail?.recommendationId
  if (rid) highlightRow(rid)
}
// onMounted(() => window.addEventListener('accepted-recommendation-clicked', handleAcceptedIndicatorClick))
onMounted(() => {
  window.addEventListener('accepted-recommendation-clicked', handleAcceptedIndicatorClick)
  mainStore.task222AcceptedRecommendations.forEach(rec => {
    if (rec.selected_for_objects) {
      rec.selected_for_objects = false
    }
  })
  mainStore.task222EditingObjectsRecommendationId = []
  selectedRecommendationId.value = null
})

onUnmounted(() => {
  window.removeEventListener('accepted-recommendation-clicked', handleAcceptedIndicatorClick)
  if (highlightTimeout.value) clearTimeout(highlightTimeout.value)
})

</script>

<style scoped>
.action-cell {
  width: 400px;
  max-width: 400px;
  padding: 4px;
}

.action-textarea {
  width: 100% !important;
  min-width: 380px !important;
  box-sizing: border-box;
}

.action-textarea:focus {
  outline: 2px solid #1976d2;
  background-color: rgba(25, 118, 210, 0.05);
}

.time-interval-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.time-interval-content {
  flex: 1;
}

.time-interval-actions {
  margin-left: 8px;
}

.highlighted-blue {
  background-color: rgba(33, 150, 243, 0.3) !important;
  transition: background-color 3s ease-out;
}

.highlighted { 
  background-color: rgba(33, 150, 243, 0.3) !important; 
  transition: background-color 3s ease-out; 
}
</style>