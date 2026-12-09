<template>
    <div>
      <q-table
        dense
        flat
        :rows="processedRecommendationList"
        row-key="id"
        :columns="columnList"
        :pagination="{ rowsPerPage: 0 }"
        binary-state-sort
        @row-click="handleRowClick"
      >
        <template v-slot:top="props">
          <div class="col-6 q-table__title">Ranking of Recommendation</div>
          <q-space></q-space>
          <q-btn-group flat>
            <q-btn
              size="sm"
              outline
              icon="add"
              label="Add Ideal Action"
              @click="showIdealActionDialog = true"
            >
              <q-tooltip>Add ideal action for current scene</q-tooltip>
            </q-btn>
          </q-btn-group>
        </template>
        
        <template v-slot:body="props">
          <q-tr
            :class="{
              'bg-green-2': isCurrentSceneRow(props.row) && !q.dark.isActive,
              'bg-green-8': isCurrentSceneRow(props.row) && q.dark.isActive
            }"
          >
            <!-- Start Time -->
            <q-td auto-width>
              {{ props.row.start }}
            </q-td>
            
            <!-- End Time -->
            <q-td auto-width>
              {{ props.row.end }}
            </q-td>
            
            <!-- Duration -->
            <q-td auto-width>
              {{ props.row.duration }}
            </q-td>
            
            <!-- Scene Type -->
            <q-td>
              {{ props.row.scene_type }}
            </q-td>
            
            <!-- Action -->
            <q-td>
              <q-input
                v-if="props.row.is_ideal"
                v-model="props.row.action"
                dense
                borderless
                placeholder="Enter your ideal action"
                @update:model-value="handleIdealActionChange(props.row)"
              ></q-input>
              <span v-else>{{ props.row.action }}</span>
            </q-td>
            
            <!-- Type -->
            <q-td>
              {{ props.row.type }}
            </q-td>
            
            <!-- Ranking -->
            <q-td auto-width>
              <q-input
                style="min-width: 80px"
                v-model.number="props.row.ranking"
                dense
                borderless
                type="number"
                min="1"
                :max="getMaxRanking(props.row.scene_id)"
                @update:model-value="handleRankingChange(props.row)"
                @focus="handleRankingFocus(props.row)"
              >
                <q-tooltip>Ranking: 1 (best) to {{ getMaxRanking(props.row.scene_id) }} (worst)</q-tooltip>
              </q-input>
            </q-td>
            
            <!-- Operation -->
            <q-td auto-width v-if="props.row.is_ideal">
              <q-btn
                flat
                dense
                icon="delete"
                color="negative"
                @click="handleDeleteIdealAction(props.row)"
              >
                <q-tooltip>Delete ideal action</q-tooltip>
              </q-btn>
            </q-td>
            <q-td v-else>
              <!-- Empty column for non-ideal actions -->
            </q-td>
          </q-tr>
        </template>
      </q-table>
  
      <!-- Ideal Action Dialog -->
      <q-dialog v-model="showIdealActionDialog">
        <q-card style="min-width: 400px">
          <q-card-section>
            <div class="text-h6">Add Ideal Action</div>
          </q-card-section>
  
          <q-card-section>
            <q-input
              v-model="idealActionText"
              label="Ideal Action"
              placeholder="Enter your ideal action"
              autogrow
            />
          </q-card-section>
  
          <q-card-actions align="right">
            <q-btn flat label="Cancel" color="primary" v-close-popup />
            <q-btn flat label="Add" color="primary" @click="handleAddIdealAction" />
          </q-card-actions>
        </q-card>
      </q-dialog>
    </div>
  </template>
  
  <script setup>
  import { useQuasar } from 'quasar'
  import { computed, onMounted, ref, watch } from 'vue'
  
  import utils from '~/libs/utils.js'
  import { useAnnotationStore } from '~/store/annotation.js'
  import { useConfigurationStore } from '~/store/configuration.js'
  import { useMainStore } from '~/store/index.js'
  
  const annotationStore = useAnnotationStore()
  const configurationStore = useConfigurationStore()
  const mainStore = useMainStore()
  const q = useQuasar()
  
  const showIdealActionDialog = ref(false)
  const idealActionText = ref('')
  const currentSceneId = ref(0) // 当前选中的场景ID
  
  // 列定义
  const columnList = computed(() => {
    const baseColumns = [
      {
        name: 'start',
        align: 'center',
        label: 'Start',
        field: 'start',
        sortable: false
      },
      {
        name: 'end',
        align: 'center',
        label: 'End',
        field: 'end',
        sortable: false
      },
      {
        name: 'duration',
        align: 'center',
        label: 'Duration',
        field: 'duration',
        sortable: false
      },
      {
        name: 'scene_type',
        align: 'center',
        label: 'Scene Type',
        field: 'scene_type',
        sortable: false
      },
      {
        name: 'action',
        align: 'center',
        label: 'Action',
        field: 'action',
        sortable: false
      },
      {
        name: 'type',
        align: 'center',
        label: 'Type',
        field: 'type',
        sortable: false
      },
      {
        name: 'ranking',
        align: 'center',
        label: 'Ranking',
        field: 'ranking',
        sortable: false
      },
      {
        name: 'operation',
        align: 'center',
        label: 'Operation',
        field: 'operation'
      }
    ]
  
    return baseColumns
  })
  
  // 处理推荐数据
  const processedRecommendationList = computed(() => {
    if (!mainStore.recommendationData) return []
  
    const result = []
    let globalId = 0
  
    mainStore.recommendationData.forEach((scene, sceneIndex) => {
      const sceneId = sceneIndex
      
      // 处理原始推荐action
      if (scene.actions && Array.isArray(scene.actions)) {
        scene.actions.forEach((action, actionIndex) => {
          result.push({
            id: globalId++,
            scene_id: sceneId,
            start: scene.start_time,
            end: scene.end_time,
            duration: scene.end_time - scene.start_time,
            scene_type: scene.scene_type,
            action: action.action,
            type: action.type,
            ranking: action.ranking || null,
            is_ideal: false,
            original_action_data: action
          })
        })
      }
  
      // 处理ideal actions
      if (scene.ideal_actions && Array.isArray(scene.ideal_actions)) {
        scene.ideal_actions.forEach((idealAction, idealIndex) => {
          result.push({
            id: globalId++,
            scene_id: sceneId,
            start: scene.start_time,
            end: scene.end_time,
            duration: scene.end_time - scene.start_time,
            scene_type: scene.scene_type,
            action: typeof idealAction === 'object' ? idealAction.text : idealAction,
            type: 'Ideal',
            ranking: idealAction.ranking || null,
            is_ideal: true
          })
        })
      }
    })
  
    return result
  })
  
  // 检查是否是当前场景的行
  const isCurrentSceneRow = (row) => {
    return row.scene_id === currentSceneId.value
  }
  
  // 获取最大排名数
  const getMaxRanking = (sceneId) => {
    const sceneActions = processedRecommendationList.value.filter(row => row.scene_id === sceneId)
    return sceneActions.length
  }
  
  // 处理行点击事件
  const handleRowClick = (evt, row) => {
    if (row.scene_id !== currentSceneId.value) {
      currentSceneId.value = row.scene_id
      // 设置当前场景到 store，确保滑动栏也能同步
      mainStore.currentRecommendationScene = row.scene_id
      // 跳转到对应场景的时间范围
      const scene = mainStore.recommendationData[row.scene_id]
      annotationStore.leftCurrentFrame = utils.time2index(scene.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(scene.end_time)
    }
  }
  
  // 处理排名焦点事件
  const handleRankingFocus = (row) => {
    // 当用户开始编辑排名时，自动切换到该场景
    if (row.scene_id !== currentSceneId.value) {
      currentSceneId.value = row.scene_id
      // 设置当前场景到 store，确保滑动栏也能同步
      mainStore.currentRecommendationScene = row.scene_id
      const scene = mainStore.recommendationData[row.scene_id]
      annotationStore.leftCurrentFrame = utils.time2index(scene.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(scene.end_time)
    }
  }
  
  // 处理排名变化
  const handleRankingChange = (row) => {
    // 确保排名在有效范围内
    const maxRanking = getMaxRanking(row.scene_id)
    if (row.ranking < 1) {
      row.ranking = 1
      return
    }
    if (row.ranking > maxRanking) {
      row.ranking = maxRanking
      return
    }
  
    // 更新原始数据中的排名
    if (!row.is_ideal) {
      // 更新原始action的排名
      const scene = mainStore.recommendationData[row.scene_id]
      if (scene.actions) {
        const actionIndex = scene.actions.findIndex(action => 
          action.action === row.action && action.type === row.type
        )
        if (actionIndex !== -1) {
          scene.actions[actionIndex].ranking = row.ranking
        }
      }
    } else {
      // 更新ideal action的排名
      const scene = mainStore.recommendationData[row.scene_id]
      if (scene.ideal_actions) {
        const idealActionIndex = scene.ideal_actions.findIndex(idealAction => 
          (idealAction.text || idealAction) === row.action
        )
        if (idealActionIndex !== -1) {
          if (typeof scene.ideal_actions[idealActionIndex] === 'object') {
            scene.ideal_actions[idealActionIndex].ranking = row.ranking
          } else {
            scene.ideal_actions[idealActionIndex] = {
              text: scene.ideal_actions[idealActionIndex],
              ranking: row.ranking
            }
          }
        }
      }
    }
  
    // 验证排名
    validateRankings(row.scene_id)
  }
  
  // 验证排名
  const validateRankings = (sceneId) => {
    const sceneActions = processedRecommendationList.value.filter(row => row.scene_id === sceneId)
    const rankings = sceneActions.map(row => row.ranking).filter(rank => rank !== null)
    
    // 检查是否有重复排名
    const hasDuplicates = new Set(rankings).size !== rankings.length
    if (hasDuplicates) {
      utils.notify('Please ensure all rankings are unique within the same scene', 'warning')
    }
  }
  
  // 添加ideal action
  const handleAddIdealAction = () => {
    if (!idealActionText.value.trim()) {
      utils.notify('Please enter an ideal action', 'warning')
      return
    }
  
    if (!mainStore.recommendationData || mainStore.recommendationData.length === 0) {
      utils.notify('No recommendation data available', 'warning')
      return
    }
  
    // 添加到当前场景
    const currentSceneIndex = currentSceneId.value
    if (!mainStore.recommendationData[currentSceneIndex].ideal_actions) {
      mainStore.recommendationData[currentSceneIndex].ideal_actions = []
    }
  
    // 新ideal action排名为1，其他action排名依次后移
    const newIdealAction = {
      text: idealActionText.value.trim(),
      ranking: 1
    }
  
    // 获取当前场景的所有action
    const sceneActions = processedRecommendationList.value.filter(row => row.scene_id === currentSceneIndex)
    
    // 更新其他action的排名（+1）
    sceneActions.forEach(action => {
      if (action.ranking !== null) {
        action.ranking += 1
        // 更新原始数据中的排名
        if (!action.is_ideal) {
          const scene = mainStore.recommendationData[currentSceneIndex]
          if (scene.actions) {
            const actionIndex = scene.actions.findIndex(a => 
              a.action === action.action && a.type === action.type
            )
            if (actionIndex !== -1) {
              scene.actions[actionIndex].ranking = action.ranking
            }
          }
        } else {
          const scene = mainStore.recommendationData[currentSceneIndex]
          if (scene.ideal_actions) {
            const idealActionIndex = scene.ideal_actions.findIndex(ia => 
              (ia.text || ia) === action.action
            )
            if (idealActionIndex !== -1) {
              if (typeof scene.ideal_actions[idealActionIndex] === 'object') {
                scene.ideal_actions[idealActionIndex].ranking = action.ranking
              } else {
                scene.ideal_actions[idealActionIndex] = {
                  text: scene.ideal_actions[idealActionIndex],
                  ranking: action.ranking
                }
              }
            }
          }
        }
      }
    })
  
    mainStore.recommendationData[currentSceneIndex].ideal_actions.push(newIdealAction)
    
    idealActionText.value = ''
    showIdealActionDialog.value = false
    utils.notify('Ideal action added successfully with top ranking', 'positive')
  }
  
  // 处理ideal action变化
  const handleIdealActionChange = (row) => {
    if (mainStore.recommendationData && mainStore.recommendationData[row.scene_id]) {
      const scene = mainStore.recommendationData[row.scene_id]
      if (scene.ideal_actions) {
        const idealActionIndex = scene.ideal_actions.findIndex(idealAction => 
          (idealAction.text || idealAction) === row.action
        )
        
        if (idealActionIndex !== -1) {
          if (typeof scene.ideal_actions[idealActionIndex] === 'object') {
            scene.ideal_actions[idealActionIndex].text = row.action
          } else {
            scene.ideal_actions[idealActionIndex] = {
              text: row.action,
              ranking: row.ranking
            }
          }
        }
      }
    }
  }
  
  // 删除ideal action
  const handleDeleteIdealAction = (row) => {
    utils.confirm('Are you sure to delete this ideal action?').onOk(() => {
      if (mainStore.recommendationData && mainStore.recommendationData[row.scene_id]) {
        const scene = mainStore.recommendationData[row.scene_id]
        if (scene.ideal_actions) {
          const idealActionIndex = scene.ideal_actions.findIndex(idealAction => 
            (idealAction.text || idealAction) === row.action
          )
          
          if (idealActionIndex !== -1) {
            const deletedRanking = row.ranking
            
            // 删除ideal action
            scene.ideal_actions.splice(idealActionIndex, 1)
            
            // 更新其他action的排名（-1）
            const sceneActions = processedRecommendationList.value.filter(action => 
              action.scene_id === row.scene_id && action.ranking !== null && action.ranking > deletedRanking
            )
            
            sceneActions.forEach(action => {
              action.ranking -= 1
              // 更新原始数据中的排名
              if (!action.is_ideal) {
                const scene = mainStore.recommendationData[row.scene_id]
                if (scene.actions) {
                  const actionIndex = scene.actions.findIndex(a => 
                    a.action === action.action && a.type === action.type
                  )
                  if (actionIndex !== -1) {
                    scene.actions[actionIndex].ranking = action.ranking
                  }
                }
              } else {
                const scene = mainStore.recommendationData[row.scene_id]
                if (scene.ideal_actions) {
                  const idealActionIndex = scene.ideal_actions.findIndex(ia => 
                    (ia.text || ia) === action.action
                  )
                  if (idealActionIndex !== -1 && typeof scene.ideal_actions[idealActionIndex] === 'object') {
                    scene.ideal_actions[idealActionIndex].ranking = action.ranking
                  }
                }
              }
            })
            
            utils.notify('Ideal action deleted', 'positive')
          }
        }
      }
    })
  }
  
  // 监听推荐数据变化，自动跳转到第一个场景
  watch(() => mainStore.recommendationData, (newData) => {
    if (newData && newData.length > 0) {
      currentSceneId.value = 0
      mainStore.currentRecommendationScene = 0 // 设置当前场景
      const firstScene = newData[0]
      annotationStore.leftCurrentFrame = utils.time2index(firstScene.start_time)
      annotationStore.rightCurrentFrame = utils.time2index(firstScene.end_time)
    }
  }, { immediate: true, deep: true })
  
  onMounted(() => {
    // 初始化代码
  })
  </script>