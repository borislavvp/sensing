<template>
  <div
    class="absolute column items-center justify-center"
    style="inset: 0"
  >
    <img
      v-if="$q.dark.isActive"
      style="width: 150px; padding-bottom: 50px"
      src="img/logo-dark.svg"
      alt="Logo"
    />
    <img
      v-else
      style="width: 150px; padding-bottom: 50px"
      src="img/logo.svg"
      alt="Logo"
    />
    <div class="text-h4">Vidat</div>
    <VersionBadge />
    <RemainingRetestUpload />
    
    <!-- Task 2.2 子任务选择界面 -->
    <template v-if="selectedTask === 'Task 2.2 request recommendation' && !mainStore.selectedTask22SubTask">
      <div class="text-h6 q-mb-md">Select Sub-task:</div>
      <q-btn-group
        style="padding-top: 10px"
        flat
      >
        <q-btn
          outline
          color="primary"
          label="Task2.2.1 Available Video Selection"
          @click="handleTask221Select"
        />
        <q-btn
          outline
          color="primary"
          label="Task2.2.2 Ranking of recommendations"
          @click="handleTask222Select"
        />
      </q-btn-group>
      <!-- 返回按钮 -->
      <q-btn
        flat
        color="grey"
        icon="arrow_back"
        label="Back to Task Selection"
        @click="handleBackToTasks"
        style="margin-top: 20px"
      />
    </template>

    <!-- Task 2.2.2 语言选择界面 -->
    <template v-else-if="selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2' && !recommendationFileUploaded && mainStore.retestSession?.task !== '2.2.2'">
      <div class="text-h6 q-mb-md">Task 2.2.2 - Ranking of Recommendations</div>
      
      <!-- 语言选择 -->
      <div class="q-pa-md q-mb-md" style="max-width: 400px">
        <div class="text-subtitle1 q-mb-sm">Select Language:</div>
        <q-btn-toggle
          v-model="selectedLanguage"
          spread
          :options="[
            { label: 'English', value: 'en' },
            { label: '中文', value: 'zh' }
          ]"
          color="primary"
          @update:model-value="handleLanguageChange"
          class="full-width q-mb-md"
        />
        
        <!-- 上传推荐列表 -->
        <q-btn
          outline
          icon="file_upload"
          color="primary"
          :label="recommendationFileName ? recommendationFileName : 'Upload recommendation list'"
          @click="handleUploadRecommendation"
          class="full-width"
        />
      </div>
      
      <!-- 返回按钮 -->
      <q-btn
        flat
        color="grey"
        icon="arrow_back"
        label="Back to Sub-task Selection"
        @click="handleBackToSubTaskSelection"
        style="margin-top: 20px"
      />
    </template>

    <!-- 其他任务的按钮组 -->
    <template v-else>
      <q-btn-group
        style="padding-top: 30px"
        flat
      >
        <q-btn
          v-if="showOpenVideoButton"
          outline
          icon="movie"
          color="primary"
          label="open video"
          @click="handleOpen"
          :disabled="
            (selectedTask === 'Task 2.1 VQA' && !vqaFileUploaded && mainStore.retestSession?.task !== '2.1') ||
            (selectedTask === 'Task 1.1 moment prediction' && !commandFileUploaded && !mainStore.task11Retest) ||
            (selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2' && !recommendationFileUploaded && mainStore.retestSession?.task !== '2.2.2') ||
            (selectedTask === 'Task 3.2 memory agent' && !transcriptFileUploaded && mainStore.retestSession?.task !== '3.2')
          "
        >
          <q-tooltip v-if="selectedTask === 'Task 2.1 VQA' && !vqaFileUploaded && mainStore.retestSession?.task !== '2.1'">
            Please upload a VQA file first.
          </q-tooltip>
          <q-tooltip v-else-if="selectedTask === 'Task 1.1 moment prediction' && !commandFileUploaded && !mainStore.task11Retest">
            Please upload a command file first.
          </q-tooltip>
          <q-tooltip v-else-if="selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2' && !recommendationFileUploaded && mainStore.retestSession?.task !== '2.2.2'">
            Please upload a recommendation list first.
          </q-tooltip>
          <q-tooltip v-else-if="selectedTask === 'Task 3.2 memory agent' && !transcriptFileUploaded && mainStore.retestSession?.task !== '3.2'">
            Please upload a transcript file first.
          </q-tooltip>
        </q-btn>
        <q-btn
          v-if="showLoadAnnotationButton"
          outline
          icon="file_upload"
          color="primary"
          label="load annotation"
          @click="handleLoad"
        />
        <!-- 隐藏 Task 2.2 子任务界面的下拉按钮 -->
        <q-btn-dropdown
          v-if="showTaskDropdown"
          outline
          color="primary"
          :label="selectedTask"
        >
          <q-list>
            <q-item
              v-for="task in taskList"
              :key="task"
              clickable
              v-close-popup
              @click="handleTaskSelect(task)"
            >
              <q-item-section>
                <q-item-label>{{ task }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>
        </q-btn-dropdown>
      </q-btn-group>

      <Task11RetestUpload v-if="selectedTask === 'Task 1.1 moment prediction'" />
      <Task12RetestUpload v-if="selectedTask === 'Task 1.2 emotion'" />

      <!-- Task 1.1 moment prediction 按钮组 -->
      <q-btn-group
        v-if="selectedTask === 'Task 1.1 moment prediction'"
        style="padding-top: 10px"
        flat
      >
        <q-btn
          outline
          icon="file_upload"
          color="primary"
          :label="commandFileName ? commandFileName : 'Upload command file'"
          @click="handleUploadCommand"
        />
      </q-btn-group>

      <!-- Task 2.1 VQA 按钮组 -->
      <q-btn-group
        v-if="selectedTask === 'Task 2.1 VQA'"
        style="padding-top: 10px"
        flat
      >
        <q-btn
          outline
          icon="file_upload"
          color="primary"
          :label="vqaFileName ? vqaFileName : 'Upload VQA file'"
          @click="handleUploadVQA"
        />
      </q-btn-group>

      <!-- Task 3.2 memory agent 按钮组 -->
      <q-btn-group
        v-if="selectedTask === 'Task 3.2 memory agent'"
        style="padding-top: 10px"
        flat
      >
        <q-btn
          outline
          icon="file_upload"
          color="primary"
          :label="transcriptFileName ? transcriptFileName : 'Upload transcript file'"
          @click="handleUploadTranscript"
        />
      </q-btn-group>

      <!-- Task 2.2 子任务界面中的返回按钮 -->
      <q-btn
        v-if="selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask"
        flat
        color="grey"
        icon="arrow_back"
        label="Back to Sub-task Selection"
        @click="handleBackToSubTaskSelection"
        style="margin-top: 20px"
      />
    </template>

    <div style="padding: 20px 0">
        <a
          class="text-body1"
          style="padding: 0 10px; text-decoration: underline"
          href="/?annotation=/annotation/example.json"
          >Demo</a
        >
        <router-link
          class="text-body1"
          style="padding: 0 10px; text-decoration: underline"
          to="/help"
          >Help</router-link
        >
        <a
          class="text-body1"
          style="padding: 0 10px; text-decoration: underline"
          target="_blank"
          href="https://www.youtube.com/watch?v=XsxGac7Z4Wk&list=PLD-7XrNHCcFLv938DO4yYcTrgaff9BJjN"
          >Tutorial Videos</a
        >
        <router-link
          class="text-body1"
          style="padding: 0 10px; text-decoration: underline"
          to="/about"
          >About</router-link
        >
      </div>
    </div>
  </template>
  
  <script setup>
  import Task11RetestUpload from '~/components/Task11RetestUpload.vue'
  import Task12RetestUpload from '~/components/Task12RetestUpload.vue'
  import RemainingRetestUpload from '~/components/RemainingRetestUpload.vue'
  import VersionBadge from '~/components/VersionBadge.vue'
  import { useAnnotation } from '~/hooks/annotation.js'
  import { useVideo } from '~/hooks/video.js'
  import { ref, computed } from 'vue'
  import { useMainStore } from '~/store/index.js'
  import utils from '~/libs/utils.js'
  
  const { handleOpen } = useVideo()
  const { handleLoad } = useAnnotation()
  
  const mainStore = useMainStore()
  
  const vqaFileUploaded = ref(false)
  const vqaFileName = ref('')
  const commandFileUploaded = ref(false)
  const commandFileName = ref('')
  const recommendationFileUploaded = ref(false)
  const recommendationFileName = ref('')
  const transcriptFileUploaded = ref(false)
  const transcriptFileName = ref('')
  const selectedLanguage = ref('en') // 默认英文
  
  const taskList = ref([
    'Task 1.1 moment prediction',
    'Task 1.2 emotion',
    'Task 2.1 VQA',
    'Task 2.2 request recommendation',
    'Task 3.1 memory annotation',
    'Task 3.2 memory agent',
    'Video Understanding Annotation'
  ])
  const selectedTask = ref(mainStore.selectedTask)
  
  // 计算属性：控制按钮显示
  const showOpenVideoButton = computed(() => {
    if (selectedTask.value === 'Task 2.2 request recommendation') {
      return mainStore.selectedTask22SubTask !== null
    }
    return true
  })
  
  const showLoadAnnotationButton = computed(() => {
    if (selectedTask.value === 'Task 2.2 request recommendation') {
      return false // Task 2.2 隐藏 load annotation 按钮
    }
    return true
  })
  
  // 计算属性：控制任务下拉按钮显示
  const showTaskDropdown = computed(() => {
    if (selectedTask.value === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask) {
      return false // Task 2.2 子任务界面隐藏下拉按钮
    }
    return true
  })
  
  const handleTaskSelect = (task) => {
    mainStore.clearRemainingRetest()
    mainStore.clearTask11Retest()
    selectedTask.value = task
    if (mainStore.selectedTask !== task) mainStore.clearTask12Retest()
    mainStore.selectedTask = task
    mainStore.selectedTask22SubTask = null // 重置子任务选择
    vqaFileUploaded.value = false
    vqaFileName.value = ''
    mainStore.vqaData = null
    commandFileUploaded.value = false
    commandFileName.value = ''
    mainStore.task11CommandData = null
    mainStore.selectedCommandItemId = null
    recommendationFileUploaded.value = false
    recommendationFileName.value = ''
    mainStore.recommendationData = null
    mainStore.task22VideoLoaded = false
    transcriptFileUploaded.value = false
    transcriptFileName.value = ''
    mainStore.task32TranscriptData = null
    mainStore.task32ShortTermMemory = []
    mainStore.task32LongTermMemory = []
    mainStore.selectedShortTermMemoryId = null
    mainStore.task32DrawingTarget = 'long-term'
    mainStore.selectedLongTermEventId = null
    mainStore.selectedLongTermAudioInfoId = null
    mainStore.selectedLongTermObjectId = null
  }
  
  const handleTask221Select = () => {
    mainStore.selectedTask22SubTask = '2.2.1'
  }
  
  const handleTask222Select = () => {
    mainStore.selectedTask22SubTask = '2.2.2'
  }
  
  // 处理语言切换
  const handleLanguageChange = (language) => {
    selectedLanguage.value = language
    mainStore.task222SelectedLanguage = language
    utils.notify(`Language switched to ${language === 'en' ? 'English' : 'Chinese'}`, 'info')
  }
  
  // 返回到任务选择界面
  const handleBackToTasks = () => {
    mainStore.clearRemainingRetest()
    selectedTask.value = 'Task 1.1 moment prediction'
    mainStore.selectedTask = 'Task 1.1 moment prediction'
    mainStore.selectedTask22SubTask = null
    // 重置所有文件上传状态
    vqaFileUploaded.value = false
    vqaFileName.value = ''
    mainStore.vqaData = null
    commandFileUploaded.value = false
    commandFileName.value = ''
    mainStore.task11CommandData = null
    mainStore.selectedCommandItemId = null
    recommendationFileUploaded.value = false
    recommendationFileName.value = ''
    mainStore.recommendationData = null
    mainStore.task22VideoLoaded = false
    transcriptFileUploaded.value = false
    transcriptFileName.value = ''
    mainStore.task32TranscriptData = null
    mainStore.task32ShortTermMemory = []
    mainStore.task32LongTermMemory = []
    mainStore.selectedShortTermMemoryId = null
    mainStore.task32DrawingTarget = 'long-term'
    mainStore.selectedLongTermEventId = null
    mainStore.selectedLongTermAudioInfoId = null
    mainStore.selectedLongTermObjectId = null
  }
  
  // 返回到子任务选择界面
  const handleBackToSubTaskSelection = () => {
    mainStore.clearRemainingRetest()
    mainStore.selectedTask22SubTask = null
    // 重置 Task 2.2 相关的文件上传状态
    recommendationFileUploaded.value = false
    recommendationFileName.value = ''
    mainStore.recommendationData = null
    mainStore.task22VideoLoaded = false
    transcriptFileUploaded.value = false
    transcriptFileName.value = ''
    mainStore.task32TranscriptData = null
  }
  
  const handleUploadTranscript = () => {
    utils.importFile().then((file) => {
      if (!file) return
      const { name, content } = file
      try {
        const transcriptData = JSON.parse(content)
        mainStore.clearRemainingRetest()
        transcriptFileUploaded.value = true
        transcriptFileName.value = name
        mainStore.task32TranscriptData = transcriptData
        utils.notify('Transcript file uploaded successfully!', 'positive')
      } catch (e) {
        utils.notify('Not a valid JSON file!', 'negative')
      }
    })
  }
  
  const handleUploadVQA = () => {
    utils.importFile().then((file) => {
      if (!file) return
      const { name, content } = file
      try {
        const vqaData = JSON.parse(content)
        mainStore.clearRemainingRetest()
        const vqaDataWithId = vqaData.map((item, index) => ({
          ...item,
          id: index,
          description: ''
        }))
        console.log('VQA file content:', vqaDataWithId)
        vqaFileUploaded.value = true
        vqaFileName.value = name
        mainStore.vqaData = vqaDataWithId
      } catch (e) {
        utils.notify('Not a valid JSON file!', 'negative')
      }
    })
  }
  
  const handleUploadCommand = () => {
    utils.importFile().then((file) => {
      if (!file) return
      const { name, content } = file
      try {
        const dataRaw = JSON.parse(content)
        const data = dataRaw.map((item, index) => ({ ...item, id: index }))
        commandFileUploaded.value = true
        commandFileName.value = name
        mainStore.clearTask11Retest()
        mainStore.task11CommandData = data
        mainStore.selectedCommandItemId = null
      } catch (e) {
        utils.notify('Not a valid JSON file!', 'negative')
      }
    })
  }
  
  const handleUploadRecommendation = () => {
    utils.importFile().then((file) => {
      if (!file) return
      const { name, content } = file
      try {
        const parsedData = JSON.parse(content)
        mainStore.clearRemainingRetest()
        
        // 判断是数组还是单个对象
        let recommendationDataArray = []
        if (Array.isArray(parsedData)) {
          // 如果是数组，处理每个场景
          recommendationDataArray = parsedData
        } else {
          // 如果是单个对象，包装成数组
          recommendationDataArray = [parsedData]
        }
        
        // 获取当前选择的语言
        const currentLanguage = mainStore.task222SelectedLanguage || 'en'
        
        // 转换每个场景的格式
        const convertedData = recommendationDataArray.map((scene, index) => {
          const proactiveRecommendations = scene.proactive_recommendations || []
          
          return {
            id: index,
            start_time: scene.start_time || 0,
            end_time: scene.end_time || 0,
            scene_context: scene.scene_context || '',
            actions: proactiveRecommendations.map((rec, recIndex) => ({
              id: rec.id ?? recIndex,
              action: currentLanguage === 'zh' ? 
                (rec.chinese_proactive_recommendation || rec.proactive_recommendation || '') : 
                (rec.proactive_recommendation || ''),
              type: rec.intent_category || '',
              reason: rec.reason || '',
              source: rec.source || '',
              // 保存两种语言的内容
              english_action: rec.proactive_recommendation || '',
              chinese_action: rec.chinese_proactive_recommendation || rec.proactive_recommendation || ''
            }))
          }
        })
        
        console.log('Converted recommendation file content:', convertedData)
        recommendationFileUploaded.value = true
        recommendationFileName.value = name
        mainStore.recommendationData = convertedData
        utils.notify(`Recommendation list uploaded successfully! (${convertedData.length} scenes)`, 'positive')
      } catch (e) {
        console.error('Error parsing recommendation file:', e)
        utils.notify('Not a valid JSON file!', 'negative')
      }
    })
  }
  </script>
