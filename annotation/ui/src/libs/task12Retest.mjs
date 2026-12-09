// Preserve timing, identity and emotion count, but never old answer content.
export function prepareTask12Retest(data, sourceFile) {
  if (!Array.isArray(data) || data.length === 0) {
    throw new Error('请上传 Task 1.2 导出的非空 JSON 数组。 / Upload a non-empty JSON array exported from Task 1.2.')
  }
  const ids = new Set()
  return data.map((item, index) => {
    if (!item || !Number.isFinite(item.start) || !Number.isFinite(item.end) ||
        item.start < 0 || item.end <= item.start || !Array.isArray(item.emotions)) {
      throw new Error(`第 ${index + 1} 条不是有效的 Task 1.2 标注（需要 start、end、emotions）。 / Item ${index + 1} is not a valid Task 1.2 annotation (start, end and emotions are required).`)
    }
    const sourceId = item.source_item_id ?? item.id ?? `${sourceFile}#${index + 1}`
    if (!['string', 'number'].includes(typeof sourceId) || sourceId === '' || ids.has(String(sourceId))) {
      throw new Error(`第 ${index + 1} 条的来源 ID 无效或重复。 / Item ${index + 1} has an invalid or duplicate source ID.`)
    }
    ids.add(String(sourceId))
    return {
      id: `retest-1.2-${index + 1}`, source_item_id: sourceId, source_index: index,
      start: item.start, end: item.end, duration: item.end - item.start,
      source_emotion_count: item.emotions.length,
      retest_status: '', retest_note: ''
    }
  })
}

export function createTask12RetestEmotions(segments) {
  return segments.flatMap(segment => Array.from({ length: segment.source_emotion_count }, (_, index) => ({
    id: `${segment.id}-emotion-${index + 1}`,
    segmentId: segment.id,
    label: null,
    level: null,
    description: '',
    customLabel: ''
  })))
}

export function task12RetestStatus(segment, emotions) {
  if (['cannot_remember', 'unable_to_judge'].includes(segment.retest_status)) return segment.retest_status
  if (segment.source_emotion_count != null && emotions.length !== segment.source_emotion_count) return 'pending'
  return (emotions.length > 0 || segment.source_emotion_count === 0) && emotions.every(e =>
    e.label && (e.label !== 'other' || e.customLabel?.trim()) && [1, 2, 3, 4, 5].includes(Number(e.level))
  ) ? 'annotated' : 'pending'
}
