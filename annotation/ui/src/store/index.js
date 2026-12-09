import { createPinia, defineStore } from 'pinia'

export default createPinia()

export const useMainStore = defineStore('main', {
  state: () => ({
    debug: false,
    drawer: false,
    zoom: false,
    isSaved: true,
    videoFormat: null,
    submitURL: '',
    selectedTask: 'Task 1.1 moment prediction',
    // Add Task 3.1 and 3.2 to task list
    // Task 1.2 related states
    retestSession: null, // First-round retest for remaining tasks.
    task12Retest: null, // Retest provenance; old answers are never stored here.
    task12Segments: [], // [{ id, start, end, duration }]
    selectedSegmentId: null,
    vqaData: null,
    selectedVQAItemId: null,
    currentRecommendationScene: null,
    task11Retest: null,
    task11CommandData: null,
    selectedCommandItemId: null,
    task11VideoSegments: {},
    task11NonRecordedSegments: [],
    selectedTask22SubTask: null, // '2.2.1' or '2.2.2'
    recommendationData: null,
    task22VideoLoaded: false,
    forbiddenSegments: [], // { id, start_time, end_time, text }
    // Task 2.2.2 related states
    task222SelectedSceneIndex: 0, // current selected scene index
    task222AcceptedRecommendations: [], // accepted recommendations list [{ id, scene_index, original_id, action, type, time_interval: [start, end], selected_for_objects: false, completed: false, object_list: {}, modified_content: '' }]
    task222SceneObjectData: {}, // Objects data for each scene { sceneIndex: { frame: [objects] } } - deprecated, use object_list in each recommendation
    task222SceneCompletedStatus: {}, // whether each scene is completed { sceneIndex: boolean }
    task222SavedData: null, // saved data for next load
    task222EditingTimeRecommendationId: null, // ID of the recommendation currently being edited for time interval
    task222EditingObjectsRecommendationId: [], // Array of IDs of the recommendations currently being edited for objects (now supports multiple)
    task222SelectedLanguage: 'en',
    // Task 3.1 related states (scenes -> vivid_details + vague_details)
    task31Scenes: [], // [{ scene_id, start_time, end_time, vivid_details, vague_details: [{ vague_id, start_time, end_time, fuzzy_part, why_cannot_remember }], location, participants, main_activities, emotion }]
    selectedSceneId: null,
    selectedVividId: null,
    selectedVagueId: null,
    // Task 3.2 related states
    task32TranscriptData: null, // transcript data from uploaded file
    task32ShortTermMemory: [], // short term memory annotations
    task32LongTermMemory: [], // long term memory annotations
    selectedShortTermMemoryId: null, // selected short term memory item id
    task32DrawingTarget: 'long-term', // 'short-term' | 'long-term' - where new bbox goes
    selectedLongTermEventId: null, // selected long term event id
    selectedLongTermAudioInfoId: null // selected long term audio info id
  }),
  getters: {
    // Get current scene recommendations
    currentSceneRecommendations: (state) => {
      if (!state.recommendationData || state.recommendationData.length === 0) return []
      const currentScene = state.recommendationData[state.task222SelectedSceneIndex]
      return currentScene ? currentScene.actions : []
    },
    // Get accepted recommendations for current scene
    currentSceneAcceptedRecommendations: (state) => {
      return state.task222AcceptedRecommendations.filter(
        rec => rec.scene_index === state.task222SelectedSceneIndex
      )
    },
    // Get selected recommendations for objects editing
    selectedRecommendationsForObjects: (state) => {
      return state.task222AcceptedRecommendations.filter(
        rec => rec.selected_for_objects
      )
    },
    // Check if any recommendation is being edited for objects
    isEditingObjects: (state) => {
      return state.task222EditingObjectsRecommendationId && 
             state.task222EditingObjectsRecommendationId.length > 0
    }
  },
  actions: {
    clearRemainingRetest() {
      const task = this.retestSession?.task
      if (!task) return
      if (task === '2.1') { this.vqaData = null; this.selectedVQAItemId = null }
      if (task === '2.2.1') this.forbiddenSegments = []
      if (task === '2.2.2') { this.recommendationData = null; this.clearTask222Data() }
      if (task === '3.1') this.task31Scenes = []
      this.retestSession = null
    },
    clearTask11Retest() {
      if (!this.task11Retest) return
      this.task11Retest = null
      this.task11CommandData = null
      this.task11VideoSegments = {}
      this.task11NonRecordedSegments = []
      this.selectedCommandItemId = null
    },
    clearTask12Retest() {
      if (!this.task12Retest) return
      this.task12Retest = null
      this.task12Segments = []
      this.selectedSegmentId = null
    },
    // Add a new accepted recommendation
    addAcceptedRecommendation(recommendation) {
      const newAccepted = {
        id: `accepted-${Date.now()}-${Math.random()}`,
        scene_index: recommendation.scene_index,
        original_id: recommendation.original_id || recommendation.id,
        action: recommendation.action,
        original_action: recommendation.action,
        type: recommendation.type,
        time_interval: null,
        selected_for_objects: false, // 初始化为 false，不会被默认勾选
        completed: false,
        object_list: {}
      }
      this.task222AcceptedRecommendations.push(newAccepted)
      return newAccepted
    },
    
    // Remove an accepted recommendation
    removeAcceptedRecommendation(recommendationId) {
      const index = this.task222AcceptedRecommendations.findIndex(r => r.id === recommendationId)
      if (index !== -1) {
        // Clear editing states if this recommendation is being edited
        if (this.task222EditingTimeRecommendationId === recommendationId) {
          this.task222EditingTimeRecommendationId = null
        }
        if (Array.isArray(this.task222EditingObjectsRecommendationId)) {
          this.task222EditingObjectsRecommendationId = this.task222EditingObjectsRecommendationId.filter(
            id => id !== recommendationId
          )
        }
        this.task222AcceptedRecommendations.splice(index, 1)
      }
    },
    
    // Update time interval for a recommendation
    updateRecommendationTime(recommendationId, timeInterval) {
      const recommendation = this.task222AcceptedRecommendations.find(r => r.id === recommendationId)
      if (recommendation) {
        recommendation.time_interval = timeInterval
      }
    },
    
    // Update action content for a recommendation
    updateRecommendationAction(recommendationId, action) {
      const recommendation = this.task222AcceptedRecommendations.find(r => r.id === recommendationId)
      if (recommendation) {
        recommendation.action = action
      }
    },
    
    // Toggle object selection for a recommendation
    toggleObjectSelection(recommendationId) {
      const recommendation = this.task222AcceptedRecommendations.find(r => r.id === recommendationId)
      if (recommendation) {
        // Check if time interval is set before allowing object selection
        if (!recommendation.time_interval && !recommendation.selected_for_objects) {
          return false // Cannot select without time interval
        }
        
        // 如果已经选中，则取消选中
        if (recommendation.selected_for_objects) {
          recommendation.selected_for_objects = false
          // 清除编辑状态
          if (Array.isArray(this.task222EditingObjectsRecommendationId)) {
            this.task222EditingObjectsRecommendationId = this.task222EditingObjectsRecommendationId.filter(
              id => id !== recommendationId
            )
          }
          return true
        }
        
        // 否则，先清除所有其他选中的推荐
        this.task222AcceptedRecommendations.forEach(rec => {
          rec.selected_for_objects = false
        })
        
        // 选中当前推荐
        recommendation.selected_for_objects = true
        
        // 更新编辑对象列表（单选模式，只保留一个）
        if (!Array.isArray(this.task222EditingObjectsRecommendationId)) {
          this.task222EditingObjectsRecommendationId = []
        }
        this.task222EditingObjectsRecommendationId = [recommendationId]
        
        return true
      }
      return false
    },
    
    // Add object to a recommendation
    addObjectToRecommendation(recommendationId, frame, objectData) {
      const recommendation = this.task222AcceptedRecommendations.find(r => r.id === recommendationId)
      if (recommendation) {
        if (!recommendation.object_list) {
          recommendation.object_list = {}
        }
        if (!recommendation.object_list[frame]) {
          recommendation.object_list[frame] = []
        }
        recommendation.object_list[frame].push(objectData)
      }
    },
    
    // Remove object from a recommendation
    removeObjectFromRecommendation(recommendationId, frame, objectIndex) {
      const recommendation = this.task222AcceptedRecommendations.find(r => r.id === recommendationId)
      if (recommendation && recommendation.object_list && recommendation.object_list[frame]) {
        recommendation.object_list[frame].splice(objectIndex, 1)
        // Remove frame entry if no objects left
        if (recommendation.object_list[frame].length === 0) {
          delete recommendation.object_list[frame]
        }
      }
    },
    
    // Mark scene as completed
    markSceneCompleted(sceneIndex, completed = true) {
      this.task222SceneCompletedStatus[sceneIndex] = completed
    },
    
    // Save current state for persistence
    saveTask222State() {
      this.task222SavedData = {
        acceptedRecommendations: [...this.task222AcceptedRecommendations],
        sceneObjectData: { ...this.task222SceneObjectData },
        sceneCompletedStatus: { ...this.task222SceneCompletedStatus },
        selectedSceneIndex: this.task222SelectedSceneIndex
      }
    },
    
    // Clear all task 2.2.2 data
    clearTask222Data() {
      this.task222SelectedSceneIndex = 0
      this.task222AcceptedRecommendations = []
      this.task222SceneObjectData = {}
      this.task222SceneCompletedStatus = {}
      this.task222SavedData = null
      this.task222EditingTimeRecommendationId = null
      this.task222EditingObjectsRecommendationId = []
    }
  }
})