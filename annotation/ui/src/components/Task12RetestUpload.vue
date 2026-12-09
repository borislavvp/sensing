<template>
  <div class="q-pa-md">
    <q-btn outline color="primary" icon="file_upload" label="Retest Upload · 重标导入" @click="upload" />
    <div v-if="mainStore.task12Retest" class="q-mt-sm">
      <q-banner class="bg-blue-1 text-dark rounded-borders">
        第一轮重标 · 已导入 {{ mainStore.task12Segments.length }} 个固定区间，保留原情绪条数，旧情绪及对象答案已清空。
        <div>Round 1 · {{ mainStore.task12Segments.length }} fixed intervals imported. Original emotion counts are preserved; old emotion and object answers are cleared.</div>
        <div>请根据原视频和提供的时间位置，尽量回想录制当天的情境，重新完成标注。请先不要查看旧答案，也不要求刻意与上次保持一致。记不清或无法判断的地方请标出来。</div>
        <div>Use the original video and time cues to recall the recording-day context and annotate again. Do not view old answers or try to match them. Mark anything you cannot remember or judge.</div>
        <div class="q-mt-sm">来源 / Source: {{ mainStore.task12Retest.source_file }}。通过侧栏 Save 单独保存，再开始第二轮核验。 Save separately using Save in the sidebar before round-two verification.</div>
      </q-banner>
      <div class="row q-col-gutter-sm q-mt-xs">
        <q-input class="col-12 col-md-3" dense outlined label="参与者编号 / Participant ID" v-model="mainStore.task12Retest.participant_id" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="原录制日期 / Recording date" hint="未知可留空 / Leave blank if unknown" v-model="mainStore.task12Retest.recording_date" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="原标注日期 / Annotation date" hint="未知可留空 / Leave blank if unknown" v-model="mainStore.task12Retest.annotation_date" />
        <q-input class="col-12 col-md-3" dense outlined stack-label type="date" label="本次补测日期 / Retest date" v-model="mainStore.task12Retest.retest_date" />
      </div>
    </div>
    <div v-else class="text-caption q-mt-sm">
      上传原 Task 1.2 标注 JSON：保留时间区间、来源 ID 和原情绪条数，自动生成空白行，重新填写情绪类别与强度。
      <div>Upload the original Task 1.2 annotation JSON. Time intervals, source IDs and original emotion counts are preserved. Fill in the blank rows with emotion categories and intensities.</div>
    </div>
  </div>
</template>

<script setup>
import utils from '~/libs/utils.js'
import { prepareTask12Retest, createTask12RetestEmotions } from '~/libs/task12Retest.mjs'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
const mainStore = useMainStore()
const annotationStore = useAnnotationStore()

async function upload() {
  try {
    const file = await utils.importFile()
    if (!file) return
    const segments = prepareTask12Retest(JSON.parse(file.content), file.name)
    const duration = annotationStore.video.duration
    if (annotationStore.hasVideo && Number.isFinite(duration) && segments.some(s => s.end > duration)) {
      throw new Error('标注时间超出了当前视频，请打开对应的原视频后再导入。 / Annotation times exceed this video. Open the matching original video before importing.')
    }
    const apply = () => {
      // Discard old annotations, including overlays that could reveal answers.
      annotationStore.emotionAnnotationList = createTask12RetestEmotions(segments)
      annotationStore.objectAnnotationListMap = {}
      annotationStore.regionAnnotationListMap = {}
      annotationStore.skeletonAnnotationListMap = {}
      annotationStore.actionAnnotationList = []
      mainStore.task12Segments = segments
      mainStore.selectedSegmentId = null
      const now = new Date()
      const localDate = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
      mainStore.task12Retest = {
        source_file: file.name, participant_id: '', recording_date: '', annotation_date: '',
        retest_date: localDate, phase: 'retest', emotion_count_fixed: true, imported_at: now.toISOString()
      }
      utils.notify(`已导入 ${segments.length} 个区间，旧答案已清空。请选择区间后重新标注。 / Imported ${segments.length} intervals with old answers cleared. Select an interval to annotate again.`, 'positive')
    }
    if (mainStore.task12Segments.length || annotationStore.emotionAnnotationList.length ||
        Object.values(annotationStore.objectAnnotationListMap).some(list => list.length)) {
      utils.confirm('导入重标材料将清空当前标注。请先保存已有结果；原 JSON 文件不会被修改。 / Importing retest materials clears current annotations. Save first. The original JSON file remains unchanged.').onOk(apply)
    } else apply()
  } catch (error) {
    utils.notify(error instanceof SyntaxError ? '文件不是有效的 JSON。 / Invalid JSON file.' : error.message, 'negative')
  }
}
</script>
