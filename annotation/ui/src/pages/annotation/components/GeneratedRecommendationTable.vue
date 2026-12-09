<template>
  <q-card flat class="q-pa-md">
    <q-card-section class="q-pa-none q-pb-md">
      <div class="text-h6">Generated Recommendation List</div>
      <div v-if="mainStore.retestSession?.task === '2.2.2' && currentScene" class="text-body2 q-mt-sm">
        当前窗口 / Window {{ currentScene.start_time }}–{{ currentScene.end_time }} s:
        <strong>上次接受 / Previously accepted: {{ currentScene.source_accepted_count ?? '未导入 / Not loaded' }}</strong>
        ／本次已选 / Selected now: {{ currentAcceptedCount }}
        <div class="text-caption text-grey">数量仅供参考，可以选择不同数量。 / Reference only; you may choose a different number.</div>
      </div>
      <div v-if="mainStore.task222SelectedLanguage" class="text-caption text-grey q-mt-sm">
        Language: {{ mainStore.task222SelectedLanguage === 'en' ? 'English' : 'Chinese' }}
      </div>
    </q-card-section>
    
    <q-table
      flat
      bordered
      :rows="currentSceneActions"
      :columns="columns"
      row-key="id"
      v-model:pagination="pagination"
      :rows-per-page-options="[5, 10, 20, 50, 0]"
      :loading="loading"
    >
      <template v-slot:body="props">
        <q-tr 
          :props="props"
          :class="{
            'bg-green-1': isActionAccepted(props.row),
            'cursor-pointer': !isActionAccepted(props.row)
          }"
          @click="handleRowClick(props.row)"
        >
          <q-td key="id" :props="props">
            {{ props.row.id }}
          </q-td>
          <q-td key="action" :props="props">
            <div class="action-cell">
              {{ props.row.action }}
            </div>
          </q-td>
          <q-td key="type" :props="props">
            <div class="type-cell">
              <span v-if="props.row.type.length <= 25">{{ props.row.type }}</span>
              <template v-else>
                <span v-if="!expandedTypes[props.row.id]">
                  {{ props.row.type.substring(0, 25) }}...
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
  </q-card>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useMainStore } from '~/store/index.js'
import utils from '~/libs/utils.js'

const mainStore = useMainStore()
const currentScene = computed(() => mainStore.recommendationData?.[mainStore.task222SelectedSceneIndex])
const currentAcceptedCount = computed(() => mainStore.task222AcceptedRecommendations.filter(r => r.scene_index === mainStore.task222SelectedSceneIndex).length)
const loading = ref(false)
const expandedTypes = ref({}) 

const columns = [
  {
    name: 'id',
    label: 'ID',
    field: 'id',
    align: 'left',
    style: 'width: 80px;'
  },
  {
    name: 'action',
    label: 'Action',
    field: 'action',
    align: 'left',
    style: 'min-width: 400px; max-width: 400px;'
  },
  {
    name: 'type',
    label: 'Type',
    field: 'type',
    align: 'left',
    style: 'width: 150px; min-width: 150px; max-width: 150px;'
  }
]

const pagination = ref({
  page: 1,
  rowsPerPage: 0,
  rowsPerPageOptions: [5, 10, 20, 50, 0]
})

const toggleTypeExpand = (id) => {
  expandedTypes.value[id] = !expandedTypes.value[id]
}

// Get current scene actions
const currentSceneActions = computed(() => {
  if (!mainStore.recommendationData || mainStore.recommendationData.length === 0) return []
  if (mainStore.task222SelectedSceneIndex === null || mainStore.task222SelectedSceneIndex === undefined) return []
  if (mainStore.task222SelectedSceneIndex < 0 || mainStore.task222SelectedSceneIndex >= mainStore.recommendationData.length) return []
  
  const currentScene = mainStore.recommendationData[mainStore.task222SelectedSceneIndex]
  if (!currentScene || !currentScene.actions) return []
  
  // 根据当前语言获取正确的动作内容
  const currentLanguage = mainStore.task222SelectedLanguage || 'en'
  
  return currentScene.actions.map(action => ({
    id: action.id,
    scene_index: mainStore.task222SelectedSceneIndex,
    original_id: action.id,
    action: currentLanguage === 'zh' ? 
      (action.chinese_action || action.english_action || action.action || '') : 
      (action.english_action || action.action || ''),
    type: action.type
  }))
})

const isActionAccepted = (action) => {
  return mainStore.task222AcceptedRecommendations.some(
    accepted => accepted.original_id === action.id && 
                accepted.scene_index === mainStore.task222SelectedSceneIndex
  )
}

// Handle row click
const handleRowClick = (row) => {
  if (isActionAccepted(row)) {
    utils.notify('This action is already accepted', 'info')
    return // Do nothing if already accepted
  }
  
  // 根据当前语言获取正确的动作内容
  const currentLanguage = mainStore.task222SelectedLanguage || 'en'
  const actionContent = currentLanguage === 'zh' ? 
    (row.chinese_action || row.english_action || row.action || '') : 
    (row.english_action || row.action || '')
  
  // Add to accepted recommendations
  const newAccepted = {
    id: `accepted-${Date.now()}-${Math.random()}`,
    scene_index: row.scene_index,
    original_id: row.id,
    action: actionContent,
    original_action: actionContent,
    modified_content: '',
    type: row.type,
    time_interval: null,
    selected_for_objects: false,
    completed: false,
    object_list: {}
  }
  
  mainStore.task222AcceptedRecommendations.push(newAccepted)
  utils.notify('Action added to accepted recommendations', 'positive')
}
</script>

<style scoped>
.action-cell {
  width: 400px;
  max-width: 400px;
  white-space: normal; /* 改为自动换行 */
  word-break: break-word; /* 单词内换行 */
  overflow-wrap: break-word; /* 长单词换行 */
  line-height: 1.4;
  padding: 8px 4px;
}

/* 移除 action-cell 的滚动条 */
.action-cell::-webkit-scrollbar {
  display: none;
}

.type-cell {
  width: 150px;
  max-width: 150px;
  min-width: 150px;
  overflow-wrap: break-word;
  word-break: break-word;
  line-height: 1.4;
  padding: 4px 2px;
}

.type-cell span {
  display: inline-block;
  vertical-align: middle;
}

.type-cell .q-btn {
  vertical-align: middle;
  margin-left: 2px;
}

:deep(.bg-green-1) {
  background-color: #f1f8e9 !important;
}

:deep(.bg-green-1 td) {
  background-color: #f1f8e9 !important;
}
</style>