<template>
  <div v-if="task" class="q-pa-md full-width">
    <q-btn outline color="primary" icon="file_upload" :label="task === '3.1' ? '开始口述 Retest / Start Spoken Recall' : 'Retest Upload · 重标导入'" @click="upload" />
    <div v-if="task === '2.2.2' && !active" class="text-caption q-mt-sm">请上传当时的原始 recommendations 文件；旧 accepted 导出若缺少候选或 ID，不能用来重标。<div>Upload the original recommendations file. An old accepted export with missing candidates or IDs cannot be used for retest.</div></div>
    <div v-if="active" class="q-mt-sm">
      <q-banner class="bg-blue-1 text-dark">
        第一轮重标 / Round 1 · Task {{ task }} · {{ session.items.length }} {{ task === '2.2.2' ? '场景 / Windows' : '条目 / Items' }}
        <div>请根据原视频和提供的时间位置，尽量回想录制当天的情境。请先不要查看旧答案，也不要求刻意与上次保持一致。记不清或无法判断的地方请标出来。</div>
        <div>Use the original video and time cues to recall the recording-day context. Do not view old answers or try to match them. Mark anything you cannot remember or judge.</div>
        <div>先保存本轮结果，再进行第二轮核验。Save this round separately before round-two verification. 来源 / Source: {{ session.metadata.source_file }}</div>
        <div v-if="task === '2.1'">每条事件都重填问题；expected response 和 bbox 只在原来填写过时要求重标，具体要求显示在各行。旧答案和旧框不会展示。</div>
        <div v-if="task === '2.1'">Re-enter every question. Re-enter the expected response and redraw boxes only where originally provided; each row shows what is required. Old answers and boxes are hidden.</div>
        <div v-if="task === '2.2.2'">每个场景重新选择推荐；即使一条都不接受，也请标记“已完成”。零接受可以保存。</div>
        <div v-if="task === '2.2.2'">Select recommendations again for each window. Mark it Completed even if none are accepted; zero selections can be saved.</div>
        <div v-if="task === '3.2'">只重填原条目的 metadata，保留时间位置；本轮不重画目标框，导出不包含旧 bbox。评分留空表示未填写。</div>
        <div v-if="task === '3.2'">Re-enter metadata for the original items; times stay fixed. Do not redraw boxes; old boxes are excluded from export. A blank score means unanswered.</div>
      </q-banner>
      <div class="row q-col-gutter-sm q-mt-sm">
        <q-input class="col-12 col-md-3" dense outlined label="参与者编号 / Participant ID" v-model="session.metadata.participant_id" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="原录制日期 / Recording date" hint="未知可留空 / Leave blank if unknown" v-model="session.metadata.recording_date" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="原标注日期 / Annotation date" hint="未知可留空 / Leave blank if unknown" v-model="session.metadata.annotation_date" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="本次补测日期 / Retest date" v-model="session.metadata.retest_date" />
      </div>
      <q-btn class="q-mt-sm" outline color="primary" icon="save" label="Save Retest / 保存重标" @click="save" />
      <div v-if="task === '2.2.2'" class="q-mt-sm">
        <q-btn outline color="primary" icon="file_upload" label="导入旧接受数量 / Import Prior Counts" @click="uploadCounts" />
        <div class="text-caption q-mt-xs">上传原 task2.2.2_accepted.json，只读取每个窗口接受了几条，不显示原选择。数量仅供参考，不限制本次选择。<div>Upload the original task2.2.2_accepted.json to show only the accepted count per window, not the old choices. Counts are a reference, not a required total.</div></div>
        <div v-if="session.metadata.count_source_file" class="text-caption">数量来源 / Count source: {{ session.metadata.count_source_file }}</div>
      </div>
      <div v-if="task === '3.1'" class="q-mt-md">
        <p>沿用上次的任务提示和回看安排，用原录音工具重新录制口述回忆。请单独提交新录音；此页面只保存补测记录，不录音或上传音频。</p>
        <p>Use the original prompt and video-review procedure. Record spoken recall again with the original recording tool and submit the new audio separately. This page saves the retest record only; it does not record or upload audio.</p>
        <q-input outlined type="textarea" v-model="session.prompt" label="原口述任务提示 / Original recall prompt" hint="由组织者提供，不粘贴旧回忆答案 / Provided by the organizer; do not paste old recall answers" />
        <q-input outlined class="q-mt-sm" v-model="session.recording_file" label="新录音文件名／路径 / New audio filename or path" hint="仅记录引用，不上传音频 / Reference only; audio is not uploaded" />
        <q-select class="q-mt-sm" outlined v-model="session.status" :options="[{label:'待录制 / Not recorded',value:'pending'},{label:'已录制并单独保存 / Recorded and saved separately',value:'recorded'},{label:'无法判断 / Cannot judge',value:'unable_to_judge'}]" emit-value map-options label="录制状态 / Recording status" />
        <q-input v-model="session.note" label="备注 / Notes" />
      </div>
      <RetestItemStatus v-if="task === '2.2.2' && currentScene" :item="currentScene" />
    </div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { exportFile } from 'quasar'
import utils from '~/libs/utils.js'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { prepareRemainingRetest, retestTask, buildRemainingRetestExport, recommendationCountHints } from '~/libs/remainingRetest.mjs'
import RetestItemStatus from './RetestItemStatus.vue'
const main = useMainStore()
const annotation = useAnnotationStore()
const config = useConfigurationStore()
const task = computed(()=>retestTask(main))
const session = computed(()=>main.retestSession)
const active = computed(()=>session.value?.task === task.value)
const currentScene = computed(()=>main.recommendationData?.[main.task222SelectedSceneIndex])
async function upload() {
  try {
    const target = task.value
    const file = target === '3.1' ? {name:'task3.1',content:''} : await utils.importFile()
    if (!file) return
    const prepared = target === '3.1' ? {items:[],prompt:'',recording_file:'',status:'pending',note:''}
      : prepareRemainingRetest(target,JSON.parse(file.content),file.name,main.task222SelectedLanguage)
    const duration = annotation.video.duration
    if (annotation.hasVideo && Number.isFinite(duration) && prepared.items.some(r=>r.end_time > duration)) throw new Error('标注区间超出当前视频，请打开对应的原视频。 / Annotation times exceed this video. Open the matching original video.')
    const apply = () => {
      main.clearRemainingRetest()
      annotation.objectAnnotationListMap = {}
      annotation.regionAnnotationListMap = {}
      annotation.skeletonAnnotationListMap = {}
      annotation.actionAnnotationList = []
      annotation.emotionAnnotationList = []
      const now = new Date()
      main.retestSession = {task:target,...prepared,metadata:{source_file:file.name,participant_id:'',recording_date:'',annotation_date:'',
        retest_date:`${now.getFullYear()}-${String(now.getMonth()+1).padStart(2,'0')}-${String(now.getDate()).padStart(2,'0')}`, imported_at:now.toISOString()}}
      if(target==='2.1') {main.vqaData=main.retestSession.items;main.selectedVQAItemId=null}
      if(target==='2.2.1') main.forbiddenSegments=main.retestSession.items
      if(target==='2.2.2') {
        main.clearTask222Data()
        main.task222SelectedSceneIndex=0
        main.recommendationData=main.retestSession.items
      }
      if(target==='3.1') {main.task31Scenes=[];main.selectedSceneId=null}
      if(target==='3.2') {
        main.task32ShortTermMemory=[];main.task32LongTermMemory=[];main.task32TranscriptData=null
        main.selectedShortTermMemoryId=null;main.selectedLongTermEventId=null;main.selectedLongTermAudioInfoId=null;main.selectedLongTermObjectId=null
      }
      utils.notify('重标材料已就绪，旧答案未导入。 / Retest ready; old answers were not imported.', 'positive')
    }
    if (annotation.hasVideo || main.retestSession) utils.confirm('开始新一轮重标会清空当前标注，请先保存。原文件不会被修改。 / Starting a new retest clears current annotations. Save first. Original files remain unchanged.').onOk(apply)
    else apply()
  } catch(error) {utils.notify(error instanceof SyntaxError ? '文件不是有效 JSON。 / Invalid JSON file.' : error.message,'negative')}
}
async function uploadCounts() {
  const currentSession = session.value
  try {
    const file = await utils.importFile()
    if (!file || session.value !== currentSession || currentSession?.task !== '2.2.2') return
    const counts = recommendationCountHints(main.recommendationData, JSON.parse(file.content))
    main.recommendationData.forEach((scene, index) => { scene.source_accepted_count = counts[index] })
    currentSession.metadata.count_source_file = file.name
    utils.notify('已导入各窗口的原接受数量，本轮选择保持不变。 / Prior counts imported; current selections are unchanged.', 'positive')
  } catch (error) {
    utils.notify(error instanceof SyntaxError ? '文件不是有效 JSON。 / Invalid JSON file.' : error.message, 'negative')
  }
}
function save() {
  const name=session.value.metadata.source_file.replace(/\.json$/i,'')+'_retest'
  utils.prompt('Save Retest','新结果单独保存 / Save retest results separately',name).onOk(filename=>{
    const output=buildRemainingRetestExport(main,annotation,config.objectLabelData)
    exportFile(filename.replace(/\.json$/i,'')+'.json',new Blob([JSON.stringify(output,null,2)]),{mimeType:'application/json'})
  })
}
</script>
