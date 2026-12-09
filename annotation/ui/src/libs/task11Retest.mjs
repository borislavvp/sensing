export function prepareTask11Retest(data, sourceFile) {
  if (!data || !Array.isArray(data.recorded) || !data.recorded.length) {
    throw new Error('请上传包含非空 recorded 数组的 Task 1.1 标注 JSON。 / Upload Task 1.1 JSON containing a non-empty recorded array.')
  }
  const ids = new Set()
  const videoSegments = {}
  const commands = data.recorded.map((item, index) => {
    if (!item || !Number.isFinite(item.start) || !Number.isFinite(item.end) || item.start < 0 || item.end < item.start ||
        !['make a photo', 'record a video'].includes(item.command)) {
      throw new Error(`第 ${index + 1} 条的事件时间或拍照／录像类型无效。 / Item ${index + 1} has an invalid event time or photo/video command type.`)
    }
    const sourceId = item.source_item_id ?? item.id ?? `${sourceFile}#recorded[${index}]`
    if (!['string', 'number'].includes(typeof sourceId) || sourceId === '' || ids.has(String(sourceId))) {
      throw new Error(`第 ${index + 1} 条的来源 ID 无效或重复。 / Item ${index + 1} has an invalid or duplicate source ID.`)
    }
    ids.add(String(sourceId))
    const old = item['video segment']
    const unset = !old || (old.start === -1 && old.end === -1)
    if (!unset && (!Number.isFinite(old.start) || !Number.isFinite(old.end) || old.start < 0 || old.end < old.start)) {
      throw new Error(`第 ${index + 1} 条的视频区间无效。 / Item ${index + 1} has an invalid video interval.`)
    }
    videoSegments[index] = {
      start: unset ? -1 : old.start, end: unset ? -1 : old.end, time_locked: !unset,
      actionDescription: '', type: '', attention: '', intention: ''
    }
    return {
      id: index, source_item_id: sourceId, source_index: index,
      start_time: item.start, end_time: item.end, command: item.command,
      explanation: '', object_list: [], retest_status: '', retest_note: ''
    }
  })
  return { commands, videoSegments }
}

export function buildTask11RetestExport(commands, videoSegments, objectMap, labels, metadata) {
  return {
    recorded: commands.map(cmd => {
      const segment = videoSegments[cmd.id]
      // Use explicit ownership, not time-window overlap, to associate targets.
      const objects = (cmd.object_list || []).flatMap(ref => {
        const obj = (objectMap[ref.frame] || []).find(o => o._vid === ref.id)
        return obj ? [{
          x: obj.x, y: obj.y, width: obj.width, height: obj.height,
          label: obj.labelText || labels.find(l => l.id === obj.labelId)?.name || '',
          expectation: obj.expectedResponse || ''
        }] : []
      })
      return {
        start: cmd.start_time, end: cmd.end_time, command: cmd.command, explanation: cmd.explanation,
        source_item_id: cmd.source_item_id, source_index: cmd.source_index,
        retest: { ...metadata, status: cmd.retest_status || 'pending', note: cmd.retest_note || '' },
        'video segment': {
          start: segment.start, end: segment.end, 'action description': segment.actionDescription,
          type: segment.type, attention: segment.attention, intention: segment.intention
        },
        objects
      }
    }),
    nonRecorded: []
  }
}
