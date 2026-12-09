<template>
  <div class="q-pa-md">
    <q-btn outline color="primary" icon="file_upload" label="Retest Upload · 重标导入" @click="upload" />
    <div v-if="mainStore.task11Retest" class="q-mt-sm">
      <q-banner class="bg-blue-1 text-dark rounded-borders">
        第一轮重标 · 已导入 {{ mainStore.task11CommandData.length }} 个原拍照／录像事件，已有时间区间固定，旧原因、目标框及其他答案已清空。
        <div>Round 1 · {{ mainStore.task11CommandData.length }} original photo/video events imported. Existing time intervals stay fixed; old reasons, boxes and other answers are cleared.</div>
        <div>请根据原视频和提供的时间位置，尽量回想录制当天的情境，重新完成标注。请先不要查看旧答案，也不要求刻意与上次保持一致。记不清或无法判断的地方请标出来。</div>
        <div>Use the original video and time cues to recall the recording-day context and annotate again. Do not view old answers or try to match them. Mark anything you cannot remember or judge.</div>
        <div class="q-mt-sm">来源 / Source: {{ mainStore.task11Retest.source_file }}。通过侧栏 Save 单独保存，再开始第二轮核验。 Save separately using Save in the sidebar before round-two verification.</div>
      </q-banner>
      <div class="row q-col-gutter-sm q-mt-xs">
        <q-input class="col-12 col-md-3" dense outlined label="参与者编号 / Participant ID" v-model="mainStore.task11Retest.participant_id" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="原录制日期 / Recording date" hint="未知可留空 / Leave blank if unknown" v-model="mainStore.task11Retest.recording_date" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="原标注日期 / Annotation date" hint="未知可留空 / Leave blank if unknown" v-model="mainStore.task11Retest.annotation_date" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="本次补测日期 / Retest date" v-model="mainStore.task11Retest.retest_date" />
      </div>
    </div>
    <div v-else class="text-caption q-mt-sm">
      上传原 Task 1.1 标注 JSON：保留原事件、拍照／录像提示与来源 ID，重新框选目标并填写拍摄原因。
      <div>Upload the original Task 1.1 annotation JSON. Original events, photo/video prompts and source IDs are preserved. Redraw targets and re-enter the reasons for capturing them.</div>
    </div>
  </div>
</template>

<script setup>
import utils from '~/libs/utils.js'
import { prepareTask11Retest } from '~/libs/task11Retest.mjs'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
const mainStore = useMainStore()
const annotationStore = useAnnotationStore()

async function upload() {
  try {
    const file = await utils.importFile()
    if (!file) return
    const { commands, videoSegments } = prepareTask11Retest(JSON.parse(file.content), file.name)
    const duration = annotationStore.video.duration
    if (annotationStore.hasVideo && Number.isFinite(duration) && (commands.some(c => c.end_time > duration) || Object.values(videoSegments).some(s => s.end > duration))) {
      throw new Error('标注时间超出了当前视频，请打开对应的原视频后再导入。 / Annotation times exceed this video. Open the matching original video before importing.')
    }
    const apply = () => {
      // Discard old annotations, including overlays that could reveal answers.
      annotationStore.emotionAnnotationList = []
      annotationStore.objectAnnotationListMap = {}
      annotationStore.regionAnnotationListMap = {}
      annotationStore.skeletonAnnotationListMap = {}
      annotationStore.actionAnnotationList = []
      mainStore.task11CommandData = commands
      mainStore.task11VideoSegments = videoSegments
      mainStore.task11NonRecordedSegments = []
      mainStore.selectedCommandItemId = null
      const now = new Date()
      const localDate = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
      mainStore.task11Retest = {
        source_file: file.name, participant_id: '', recording_date: '', annotation_date: '',
        retest_date: localDate, phase: 'retest', scope: 'recorded', imported_at: now.toISOString()
      }
      utils.notify(`已导入 ${commands.length} 个区间，旧答案已清空。请选择区间后重新标注。 / Imported ${commands.length} intervals with old answers cleared. Select an interval to annotate again.`, 'positive')
    }
    if (mainStore.task11CommandData?.length || annotationStore.emotionAnnotationList.length ||
        Object.values(annotationStore.objectAnnotationListMap).some(list => list.length)) {
      utils.confirm('导入重标材料将清空当前标注。请先保存已有结果；原 JSON 文件不会被修改。 / Importing retest materials clears current annotations. Save first. The original JSON file remains unchanged.').onOk(apply)
    } else apply()
  } catch (error) {
    utils.notify(error instanceof SyntaxError ? '文件不是有效的 JSON。 / Invalid JSON file.' : error.message, 'negative')
  }
}
</script>
