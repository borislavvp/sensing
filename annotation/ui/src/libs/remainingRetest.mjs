import { buildRecommendationExport } from './recommendationExport.mjs'

export function retestTask(main) {
  return ({ 'Task 2.1 VQA': '2.1', 'Task 2.2 request recommendation': main.selectedTask22SubTask,
    'Task 3.1 memory annotation': '3.1', 'Task 3.2 memory agent': '3.2' })[main.selectedTask] || null
}
function range(start, end, location) {
  if (!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end < start) throw new Error(`${location}：时间区间无效。 / ${location}: Invalid time interval.`)
  return { start_time: start, end_time: end }
}
function identity(row, path, file) {
  const source = row.source_item_id ?? row.id ?? row.memory_unit_id ?? row.event_id ?? row.object_id ?? `${file}#${path}`
  if (!['string','number'].includes(typeof source) || source === '') throw new Error(`${path}：来源 ID 无效。 / ${path}: Invalid source ID.`)
  return { source_item_id: source, source_path: path, retest_status: '', retest_note: '' }
}
function list(value, name) {
  if (!Array.isArray(value)) throw new Error(`${name} 应为数组。 / ${name} must be an array.`)
  return value
}

// Read only cardinality from the old answers. Match windows rather than array
// positions, and validate the entire file before the caller changes any state.
export function recommendationCountHints(scenes, data) {
  const oldScenes = list(data, '旧 accepted 标注 / Old accepted annotations')
  if (oldScenes.length !== scenes.length) throw new Error('旧标注的场景数量与当前候选文件不一致。 / The old annotation window count does not match the current candidate file.')
  const used = new Set()
  return scenes.map(scene => {
    const matches = oldScenes.map((old, index) => ({old, index})).filter(({old}) =>
      Number.isFinite(old?.start_time) && Number.isFinite(old?.end_time) &&
      Math.abs(old.start_time - scene.start_time) < 0.001 && Math.abs(old.end_time - scene.end_time) < 0.001)
    if (matches.length !== 1 || used.has(matches[0].index)) throw new Error('旧标注的时间窗口不匹配或重复，请选择同一份视频的标注。 / Old time windows do not match or are duplicated. Choose annotations for the same video.')
    const {old, index} = matches[0]
    used.add(index)
    const count = list(old.accepted_recommendation_list, 'accepted_recommendation_list').length
    if (count > scene.actions.length) throw new Error('原接受数量超过当前候选数量，请检查候选文件是否完整。 / The prior accepted count exceeds the candidate count. Check that the candidate file is complete.')
    return count
  })
}
export function prepareRemainingRetest(task, data, file, language = 'zh') {
  if (task === '2.1' || task === '2.2.1') {
    const rows = list(data, task)
    if (!rows.length) throw new Error('文件中没有可重标的条目。 / No items available for retest.')
    const items = rows.map((row, index) => {
      const timing = task === '2.1' ? range(row.start, row.end, index + 1) : range(row.start_time, row.end_time, index + 1)
      if (!('text' in row)) throw new Error('文件与当前任务不匹配。 / This file does not match the selected task.')
      return { id: index, ...identity(row, `[${index}]`, file), ...timing, text: '',
        ...(task === '2.1' ? { description: '', object_list: [], retest_requirements: {
          expected_response: typeof row['expected response'] === 'string' && !!row['expected response'].trim(),
          bbox: Array.isArray(row.objects) && row.objects.length > 0
        } } : {}) }
    })
    if (new Set(items.map(r => String(r.source_item_id))).size !== items.length) throw new Error('来源 ID 重复。 / Duplicate source IDs.')
    return { items }
  }
  if (task === '2.2.2') {
    const scenes = list(Array.isArray(data) ? data : [data], '推荐列表 / Recommendations')
    if (!scenes.length) throw new Error('没有推荐场景。 / No recommendation windows found.')
    const items = scenes.map((scene, index) => {
      const raw = Array.isArray(scene.proactive_recommendations)
      const candidates = list(raw ? scene.proactive_recommendations : scene.recommendation_list, '原始推荐候选 / Original candidates')
      const ids = new Set()
      const actions = candidates.map(rec => {
        if (!['number','string'].includes(typeof rec.id) || rec.id === '' || ids.has(String(rec.id))) {
          throw new Error('候选 ID 缺失或重复，请上传当时的原始 recommendations 文件（不要重新生成）。 / Candidate IDs are missing or duplicated. Upload the original recommendations file; do not regenerate it.')
        }
        ids.add(String(rec.id))
        const content = raw ? (language === 'zh' ? rec.chinese_proactive_recommendation || rec.proactive_recommendation : rec.proactive_recommendation) : rec.content
        const type = raw ? rec.intent_category : rec.type
        if (typeof content !== 'string' || !content.trim() || typeof type !== 'string') throw new Error('推荐内容或类型缺失。 / Recommendation content or type is missing.')
        return { id: rec.id, action: content, type }
      })
      if (!raw && (scene.accepted_recommendation_list || []).some(rec => !ids.has(String(rec.id)))) {
        throw new Error('此旧导出缺少部分原始候选，请上传当时的原始 recommendations 文件。 / This old export is missing original candidates. Upload the original recommendations file.')
      }
      return { id: index, ...identity(scene, `[${index}]`, file), ...range(scene.start_time, scene.end_time, index + 1), actions }
    })
    return { items }
  }
  if (task === '3.2') {
    const bundles = list(data, 'Task 3.2')
    if (!bundles.length) throw new Error('文件为空。 / The file is empty.')
    const items = []
    const structure = bundles.map((bundle, bi) => {
      const short = list(bundle.short_term_memory, 'short_term_memory')
      const long = list(bundle.long_term_memory, 'long_term_memory')
      const add = (row, kind, path, group) => {
        const timing = kind === 'objects' ? range(row.time, row.time, path) : range(row.start_time, row.end_time, path)
        const item = { id: `memory-${items.length}`, ...identity(row, path, file), ...timing,
          kind, bundle_index: bi, group_index: group, label: '', memory_reason: '', memory_type: [], custom_memory_type: '',
          importance_score: null, event_context: '', info_context: '', audio_flag: null }
        if (kind === 'short_term_memory') {
          item.memory_unit_id = row.memory_unit_id ?? item.source_item_id
          item.usage_time = row.usage_time ? range(row.usage_time.start_time, row.usage_time.end_time, `${path}.usage_time`) : {start_time:null,end_time:null}
          if (row.object) item.object = { object_id: row.object.object_id ?? `${item.source_item_id}:object`, role: '', time: row.object.time ?? null, frame: row.object.frame ?? null }
        }
        if (kind === 'events') item.event_id = row.event_id ?? item.source_item_id
        if (kind === 'objects') { item.object_id = row.object_id ?? item.source_item_id; item.time = row.time; item.frame = row.frame ?? null }
        items.push(item)
      }
      short.forEach((r,i) => add(r,'short_term_memory',`[${bi}].short_term_memory[${i}]`,null))
      long.forEach((group,gi) => ['events','audio_info','objects'].forEach(kind => list(group[kind] ?? [],kind)
        .forEach((r,i) => add(r,kind,`[${bi}].long_term_memory[${gi}].${kind}[${i}]`,gi))))
      return { long_groups: long.length }
    })
    if (!items.length) throw new Error('没有可重标的 memory 条目。 / No memory items available for retest.')
    return { items, structure }
  }
  throw new Error('此任务不支持旧标注导入。 / This task does not support importing old annotations.')
}

export function task21MissingFields(item, objectMap) {
  const missing = []
  if (!item.text?.trim()) missing.push('question')
  if (item.retest_requirements?.expected_response && !item.description?.trim()) missing.push('expected_response')
  if (item.retest_requirements?.bbox && !(item.object_list || []).some(ref =>
    (objectMap[ref.frame] || []).some(obj => obj._vid === ref.id && obj.width > 0 && obj.height > 0)
  )) missing.push('bbox')
  return missing
}

export function buildRemainingRetestExport(main, annotation, labels = []) {
  const session = main.retestSession
  const metadata = { ...session.metadata, task: session.task, phase: 'retest', saved_at: new Date().toISOString() }
  const provenance = item => ({ source_item_id: item.source_item_id, source_path: item.source_path,
    retest: { ...metadata, status: item.retest_status || 'pending', note: item.retest_note || '' } })
  if (session.task === '2.1') return main.vqaData.map(item => ({
    start: item.start_time, end: item.end_time, duration: item.end_time-item.start_time,
    text: item.text, 'expected response': item.description, ...provenance(item),
    retest: { ...provenance(item).retest,
      required_fields: item.retest_requirements,
      missing_fields: task21MissingFields(item, annotation.objectAnnotationListMap),
      status: task21MissingFields(item, annotation.objectAnnotationListMap).length ? 'pending' : 'annotated'
    },
    objects: (item.object_list || []).flatMap(ref => {
      const obj = (annotation.objectAnnotationListMap[ref.frame] || []).find(o=>o._vid===ref.id)
      return obj ? [{x:obj.x,y:obj.y,width:obj.width,height:obj.height,
        label:obj.labelText || labels.find(l=>l.id===obj.labelId)?.name || '', expectedResponse:obj.expectedResponse || '',
        frame:ref.frame, time: ref.frame / annotation.video.fps}] : []
    })
  }))
  if (session.task === '2.2.1') return main.forbiddenSegments.map(item => ({start_time:item.start_time,end_time:item.end_time,text:item.text,...provenance(item)}))
  if (session.task === '2.2.2') return buildRecommendationExport(main.recommendationData,main.task222AcceptedRecommendations)
    .map((scene,i)=>{
      const item = main.recommendationData[i]
      const source = provenance(item)
      return {...scene,...source, retest: {...source.retest,
        accepted_count_hint_shown: Number.isInteger(item.source_accepted_count),
        ...(Number.isInteger(item.source_accepted_count) ? {source_accepted_count:item.source_accepted_count} : {})
      }}
    })
  if (session.task === '3.1') return { task:'3.1', retest:metadata, prompt:session.prompt,
    recording_file:session.recording_file, status:session.status || 'pending', note:session.note || '' }
  if (session.task === '3.2') {
    const output = session.structure.map(s=>({short_term_memory:[],long_term_memory:Array.from({length:s.long_groups},()=>({events:[],audio_info:[],objects:[]}))}))
    session.items.forEach(item=>{
      const row = {label:item.label,memory_reason:item.memory_reason,
        memory_type:item.memory_type.map(t=>t==='custom'?item.custom_memory_type:t), importance_score:item.importance_score,
        timestamp_created:new Date().toISOString(),...provenance(item)}
      row.retest.scope = 'metadata_only'
      if (item.kind==='objects') Object.assign(row,{object_id:item.object_id,time:item.time,frame:item.frame})
      else Object.assign(row,{start_time:item.start_time,end_time:item.end_time})
      if (item.kind==='short_term_memory') Object.assign(row,{memory_unit_id:item.memory_unit_id,usage_time:{...item.usage_time},
        event_context:item.event_context,audio_flag:item.audio_flag,...(item.object?{object:{...item.object}}:{})})
      if (item.kind==='events') Object.assign(row,{event_id:item.event_id,event_context:item.event_context})
      if (item.kind==='audio_info') row.info_context=item.info_context
      const bundle=output[item.bundle_index]
      if(item.kind==='short_term_memory') bundle.short_term_memory.push(row)
      else bundle.long_term_memory[item.group_index][item.kind].push(row)
    })
    return output
  }
  throw new Error('未知 retest 任务。 / Unknown retest task.')
}
