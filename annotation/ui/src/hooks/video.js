import utils from '~/libs/utils.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

export const useVideo = () => {
  const annotationStore = useAnnotationStore()
  const mainStore = useMainStore()
  
  const handleOpen = () => {
    // 检查 Task 2.2.2 是否需要先上传推荐列表
    if (mainStore.selectedTask === 'Task 2.2 request recommendation' && 
        mainStore.selectedTask22SubTask === '2.2.2' && 
        !mainStore.recommendationData) {
      utils.notify('Please upload recommendation list first!', 'negative')
      return
    }

    if (annotationStore.hasVideo) {
      utils.confirm('Are you sure to open a new video? You will LOSE all data!').onOk(() => {
        annotationStore.reset()
        mainStore.clearTask12Retest()
        mainStore.clearTask11Retest()
        mainStore.clearRemainingRetest()
        // 清理所有任务相关的数据
        mainStore.vqaData = null
        mainStore.selectedVQAItemId = null
        mainStore.task11CommandData = null
        mainStore.selectedCommandItemId = null
        mainStore.task11VideoSegments = {}
        mainStore.recommendationData = null
        if (mainStore.retestSession?.task !== '2.2.1') mainStore.forbiddenSegments = []
        mainStore.task22VideoLoaded = false
        mainStore.currentRecommendationScene = null
        // Task 2.2.2 相关数据清理
        mainStore.task222AcceptedRecommendations = []
        mainStore.task222SceneObjectData = {}
        mainStore.task222SceneCompletedStatus = {}
        mainStore.task222SavedData = null
        mainStore.task222SelectedSceneIndex = 0
        mainStore.task222EditingTimeRecommendationId = null
        utils.importVideo().then(({ type, videoSrc, name, size, lastModified }) => {
          mainStore.videoFormat = type
          annotationStore.video.src = videoSrc
          annotationStore.video.name = name
          annotationStore.video.size = size
          annotationStore.video.lastModified = lastModified
          mainStore.drawer = false
          // Task 2.2 特殊处理
          if (mainStore.selectedTask === 'Task 2.2 request recommendation') {
            mainStore.task22VideoLoaded = true
          }
        })
      })
    } else {
      // 第一次上传视频时也要清理任务相关数据
      if (mainStore.retestSession?.task !== '2.2.1') mainStore.forbiddenSegments = []
      if (!mainStore.task11Retest) mainStore.task11VideoSegments = {}
      mainStore.selectedVQAItemId = null
      mainStore.selectedCommandItemId = null
      mainStore.currentRecommendationScene = null
      // Task 2.2.2 相关数据清理
      mainStore.task222AcceptedRecommendations = []
      mainStore.task222SceneObjectData = {}
      mainStore.task222SceneCompletedStatus = {}
      mainStore.task222SavedData = null
      mainStore.task222SelectedSceneIndex = 0
      mainStore.task222EditingTimeRecommendationId = null
      
      utils.importVideo().then(({ type, videoSrc, name, size, lastModified }) => {
        mainStore.videoFormat = type
        annotationStore.video.src = videoSrc
        annotationStore.video.name = name
        annotationStore.video.size = size
        annotationStore.video.lastModified = lastModified
        mainStore.drawer = false
        // Task 2.2 特殊处理
        if (mainStore.selectedTask === 'Task 2.2 request recommendation') {
          mainStore.task22VideoLoaded = true
        }
        
        if (mainStore.selectedTask === 'Task 2.1 VQA' && mainStore.vqaData) {
          console.log('Reading VQA data:', mainStore.vqaData)
        }
        if (mainStore.selectedTask === 'Task 1.1 moment prediction' && mainStore.task11CommandData) {
          console.log('Reading Task 1.1 command data:', mainStore.task11CommandData)
        }
        if (mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.recommendationData) {
          console.log('Reading recommendation data:', mainStore.recommendationData)
        }
      })
    }
  }

  // 专门用于 Task 2.2 的视频打开处理
  const handleOpenForTask22 = () => {
    if (annotationStore.hasVideo) {
      utils.confirm('Are you sure to open a new video? You will LOSE all data!').onOk(() => {
        annotationStore.reset()
        mainStore.clearTask12Retest()
        mainStore.clearTask11Retest()
        mainStore.clearRemainingRetest()
        mainStore.recommendationData = null
        if (mainStore.retestSession?.task !== '2.2.1') mainStore.forbiddenSegments = []
        mainStore.currentRecommendationScene = null
        mainStore.task22VideoLoaded = false
        // Task 2.2.2 相关数据清理
        mainStore.task222AcceptedRecommendations = []
        mainStore.task222SceneObjectData = {}
        mainStore.task222SceneCompletedStatus = {}
        mainStore.task222SavedData = null
        mainStore.task222SelectedSceneIndex = 0
        mainStore.task222EditingTimeRecommendationId = null
        utils.importVideo().then(({ type, videoSrc, name, size, lastModified }) => {
          mainStore.videoFormat = type
          annotationStore.video.src = videoSrc
          annotationStore.video.name = name
          annotationStore.video.size = size
          annotationStore.video.lastModified = lastModified
          mainStore.drawer = false
          mainStore.task22VideoLoaded = true
        })
      })
    } else {
      // 第一次上传视频时也要清理任务相关数据
      if (mainStore.retestSession?.task !== '2.2.1') mainStore.forbiddenSegments = []
      mainStore.currentRecommendationScene = null
      // Task 2.2.2 相关数据清理
      mainStore.task222AcceptedRecommendations = []
      mainStore.task222SceneObjectData = {}
      mainStore.task222SceneCompletedStatus = {}
      mainStore.task222SavedData = null
      mainStore.task222SelectedSceneIndex = 0
      mainStore.task222EditingTimeRecommendationId = null
      
      utils.importVideo().then(({ type, videoSrc, name, size, lastModified }) => {
        mainStore.videoFormat = type
        annotationStore.video.src = videoSrc
        annotationStore.video.name = name
        annotationStore.video.size = size
        annotationStore.video.lastModified = lastModified
        mainStore.drawer = false
        mainStore.task22VideoLoaded = true
      })
    }
  }

  const handleClose = () => {
    utils.confirm('Are you sure to close? You will LOSE all data!').onOk(() => {
      annotationStore.reset()
      mainStore.clearTask12Retest()
      mainStore.clearTask11Retest()
      mainStore.clearRemainingRetest()
      // 清理所有任务相关的数据
      mainStore.vqaData = null
      mainStore.selectedVQAItemId = null
      mainStore.task11CommandData = null
      mainStore.selectedCommandItemId = null
      mainStore.task11VideoSegments = {}
      mainStore.recommendationData = null
      if (mainStore.retestSession?.task !== '2.2.1') mainStore.forbiddenSegments = []
      mainStore.task22VideoLoaded = false
      mainStore.currentRecommendationScene = null
      // Task 2.2.2 相关数据清理
      mainStore.task222AcceptedRecommendations = []
      mainStore.task222SceneObjectData = {}
      mainStore.task222SceneCompletedStatus = {}
      mainStore.task222SavedData = null
      mainStore.task222SelectedSceneIndex = 0
      mainStore.task222EditingTimeRecommendationId = null
      mainStore.drawer = false
      mainStore.videoFormat = null
    })
  }

  return {
    handleOpen,
    handleOpenForTask22,
    handleClose
  }
}
