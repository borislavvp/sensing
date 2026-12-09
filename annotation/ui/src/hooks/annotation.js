import { copyToClipboard, exportFile } from 'quasar'
import { ref, nextTick } from 'vue'

import { buildRemainingRetestExport, retestTask } from '~/libs/remainingRetest.mjs'
import { buildTask11RetestExport } from '~/libs/task11Retest.mjs'
import { task12RetestStatus } from '~/libs/task12Retest.mjs'
import utils from '~/libs/utils.js'
import { buildRecommendationExport } from '~/libs/recommendationExport.mjs'
import { useAnnotationStore } from '~/store/annotation.js'
import { useConfigurationStore } from '~/store/configuration.js'
import { useMainStore } from '~/store/index.js'

export const useAnnotation = () => {
  const configurationStore = useConfigurationStore()
  const annotationStore = useAnnotationStore()
  const mainStore = useMainStore()
  const submitLoading = ref(false)
  const loadAnnotation = (obj) => {
    try {
      const { version, annotation, config } = obj
      // version
      if (version !== PACKAGE_VERSION) {
        utils.notify(
          'Version mismatch, weird stuff is likely to happen! ' + version + ' != ' + PACKAGE_VERSION,
          'warning'
        )
      }
      // config
      configurationStore.importConfig(config)
      // annotation
      annotationStore.importAnnotation(annotation)
      mainStore.clearTask12Retest()
      mainStore.clearTask11Retest()
      mainStore.clearRemainingRetest()
      utils.notify('Annotation load successfully!', 'positive')
    } catch (e) {
      utils.notify(e.toString(), 'negative')
      throw e
    }
  }
  const loadAnnotationFromFile = () => {
    utils.importFile().then((file) => {
      loadAnnotation(JSON.parse(file.content))
    })
    if( mainStore.selectedTask === 'Task 1.1 moment prediction' ){
      loadTask1_1AnnotationFromFile()
    }
  }
  const loadTask1_1AnnotationFromFile = () => {
    utils.importFile().then(async (file) => {
      const { recorded,nonRecorded } = JSON.parse(file.content)
      recorded.forEach((seg, idx) => {
        mainStore.task11VideoSegments[idx] = {
          start: seg['video segment']?.start || -1,
          end: seg['video segment']?.end || -1,
          'action description': seg['video segment']?.['action description'] || '',
          type: seg['video segment']?.type || '',
          emotion: seg['video segment']?.emotion || ''
        }
    })
    await nextTick();
    mainStore.task11NonRecordedSegments.splice(0, mainStore.task11NonRecordedSegments.length, ...nonRecorded)
    })
  }
  return {
    loadAnnotation,
    handleLoad: () => {
      if (annotationStore.hasVideo) {
        utils.confirm('Are you sure to load? This would override current data!').onOk(() => {
          loadAnnotationFromFile()
        })
      } else {
        loadAnnotationFromFile()
      }
    },
    handleSave: () => {
      utils.prompt('Save', 'Enter annotation filename for saving',
        mainStore.retestSession && mainStore.retestSession.task === retestTask(mainStore)
          ? mainStore.retestSession.metadata.source_file.replace(/\.json$/i, '') + '_retest'
          : mainStore.selectedTask === 'Task 1.2 emotion' && mainStore.task12Retest
          ? mainStore.task12Retest.source_file.replace(/\.json$/i, '') + '_retest'
          : mainStore.selectedTask === 'Task 1.1 moment prediction' && mainStore.task11Retest
            ? mainStore.task11Retest.source_file.replace(/\.json$/i, '') + '_retest' : 'annotations').onOk((filename) => {
        if (mainStore.retestSession && mainStore.retestSession.task === retestTask(mainStore)) {
          const output = buildRemainingRetestExport(mainStore, annotationStore, configurationStore.objectLabelData)
          exportFile(filename.replace(/\.json$/i, '') + '.json', new Blob([JSON.stringify(output, null, 2)]), { mimeType: 'application/json' })
          mainStore.drawer = false
          return
        }
        // Task 2.2.1: export forbidden segments JSON
        if (mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1') {
          const forbiddenSegments = mainStore.forbiddenSegments.map(segment => ({
            start_time: segment.start_time,
            end_time: segment.end_time,
            text: segment.text
          }))
          exportFile(filename + '.json', new Blob([JSON.stringify(forbiddenSegments, null, 2)]), { mimeType: 'application/json' })
          mainStore.drawer = false
          return
        }

        // Task 2.2.2: export ranking JSON (moved from DrawerAnnotationControl.vue)
        if (mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2') {
          if (!mainStore.task222AcceptedRecommendations || mainStore.task222AcceptedRecommendations.length === 0) {
            utils.notify('No accepted recommendations to save', 'warning')
            return
          }

          const exportData = buildRecommendationExport(
            mainStore.recommendationData, mainStore.task222AcceptedRecommendations
          )

          exportFile(filename + '.json', new Blob([JSON.stringify(exportData, null, 2)]), { mimeType: 'application/json' })
          mainStore.drawer = false
          return
        }

        // Task 2.1: export VQA JSON
        if (mainStore.selectedTask === 'Task 2.1 VQA' && Array.isArray(mainStore.vqaData)) {
          const segments = mainStore.vqaData.map((seg) => {
            const start = seg.start_time
            const end = seg.end_time
            const objects = []
            const startF = utils.time2index(start)
            const endF = utils.time2index(end)
            for (let f = startF; f <= endF; f++) {
              const list = annotationStore.objectAnnotationListMap[f] || []
              for (const obj of list) {
                objects.push({
                  x: obj.x,
                  y: obj.y,
                  width: obj.width,
                  height: obj.height,
                  label: obj.labelText || (configurationStore.objectLabelData.find((l) => l.id === obj.labelId)?.name || ''), 
                  expectedResponse: obj.expectedResponse || ''
                })
              }
            }
            return {
              start,
              end,
              duration: end - start,
              text: seg.text,
              'expected response': seg.description || '',
              objects
            }
          })
          exportFile(filename + '.json', new Blob([JSON.stringify(segments)]), { mimeType: 'text/plain' })
          mainStore.drawer = false
          return
        }

        // Task 1.1: export command annotations JSON
        if (mainStore.selectedTask === 'Task 1.1 moment prediction' && Array.isArray(mainStore.task11CommandData)) {
          if (mainStore.task11Retest) {
            const output = buildTask11RetestExport(
              mainStore.task11CommandData, mainStore.task11VideoSegments,
              annotationStore.objectAnnotationListMap, configurationStore.objectLabelData,
              { ...mainStore.task11Retest, saved_at: new Date().toISOString() }
            )
            exportFile(filename + '.json', new Blob([JSON.stringify(output, null, 2)]), { mimeType: 'application/json' })
            mainStore.drawer = false
            return
          }
          const segments = mainStore.task11CommandData.map((cmd) => {
            const videoSeg = (mainStore.task11VideoSegments && mainStore.task11VideoSegments[cmd.id]) || {
              start: -1,
              end: -1,
              actionDescription: '',
              type: '',
              attention: '',
              intention:''
            }
            // aggregate objects within the chosen time window
            // prefer confirmed video segment; if not confirmed, fall back to command interval
            let objects = []
            if (annotationStore.video.frames) {
              const windowStartSec =
                typeof videoSeg.start === 'number' && videoSeg.start >= 0 ? videoSeg.start : cmd.start_time
              const windowEndSec =
                typeof videoSeg.end === 'number' && videoSeg.end >= 0 ? videoSeg.end : cmd.end_time
              const startF = utils.time2index(windowStartSec)
              const endF = utils.time2index(windowEndSec)
              for (let f = startF; f <= endF; f++) {
                const list = annotationStore.objectAnnotationListMap[f] || []
                for (const obj of list) {
                  objects.push({
                    x: obj.x,
                    y: obj.y,
                    width: obj.width,
                    height: obj.height,
                    label:
                      obj.labelText ||
                      (configurationStore.objectLabelData.find((l) => l.id === obj.labelId)?.name || ''),
                    expectation: obj.expectedResponse || ''
                  })
                }
              }
            }
            return {
              start: cmd.start_time,
              end: cmd.end_time,
              command: cmd.command,
              explanation: cmd.explanation,
              'video segment': {
                start: videoSeg.start,
                end: videoSeg.end,
                'action description': videoSeg.actionDescription || '',
                type: videoSeg.type || '',
                attention: videoSeg.attention || '',
                intention: videoSeg.intention || ''
              },
              objects
            }
          })
          exportFile(filename + '.json', new Blob([JSON.stringify({recorded:segments, nonRecorded: mainStore.task11NonRecordedSegments})]), { mimeType: 'text/plain' })
          mainStore.drawer = false
        }

        // Task 1.2: export emotion annotations JSON
        if (mainStore.selectedTask === 'Task 1.2 emotion') {
          // Export each segment with its emotions and objects
          const segments = mainStore.task12Segments.map((segment) => {
            // Collect emotions for this segment
            const emotions = annotationStore.emotionAnnotationList
              .filter((emotion) => emotion.segmentId === segment.id)
              .map((emotion) => {
                const emotionLabel = emotion.label === 'other' ? (emotion.customLabel || 'other') : emotion.label
                return {
                  emotion_label: emotionLabel,
                  emotion_level: String(emotion.level || ''),
                  description: emotion.description || ''
                }
              })

            // Collect objects within this segment's time range
            const objects = []
            if (annotationStore.video.frames) {
              const startF = utils.time2index(segment.start)
              const endF = utils.time2index(segment.end)
              for (let f = startF; f <= endF; f++) {
                const list = annotationStore.objectAnnotationListMap[f] || []
                const time = utils.index2time(f)
                for (const obj of list) {
                  objects.push({
                    X: obj.x,
                    Y: obj.y,
                    Width: obj.width,
                    Height: obj.height,
                    label: obj.labelText || '',
                    time: parseFloat(time.toFixed(2))
                  })
                }
              }
            }

            return {
              start: segment.start,
              end: segment.end,
              duration: segment.duration,
              ...(mainStore.task12Retest ? {
                source_item_id: segment.source_item_id,
                source_index: segment.source_index,
                retest: {
                  ...mainStore.task12Retest,
                  source_emotion_count: segment.source_emotion_count,
                  saved_at: new Date().toISOString(),
                  status: task12RetestStatus(segment, annotationStore.emotionAnnotationList.filter(e => e.segmentId === segment.id)),
                  note: segment.retest_note || ''
                }
              } : {}),
              emotions: emotions,
              objects: objects
            }
          })

          // If no segments, export empty array or single segment with current selection
          const output = segments.length > 0 ? segments : []

          exportFile(filename + '.json', new Blob([JSON.stringify(output, null, 2)]), { mimeType: 'text/plain' })
          mainStore.drawer = false
          return
        }

        // Task 3.1: export scenes + vivid_details + vague_details
        if (mainStore.selectedTask === 'Task 3.1 memory annotation' && Array.isArray(mainStore.task31Scenes)) {
          const scenes = mainStore.task31Scenes.map((scene) => {
            const { id, vague_events, why_cannot_remember, key_objects, ...sceneData } = scene
            // Ensure vague_details exists (migrate from old format if needed)
            if (!sceneData.vague_details && (vague_events || why_cannot_remember)) {
              sceneData.vague_details = [{
                vague_id: 1,
                start_time: scene.start_time,
                end_time: scene.end_time,
                fuzzy_part: vague_events || '',
                why_cannot_remember: why_cannot_remember || ''
              }]
            }
            // Strip is_correct from vivid_details
            if (sceneData.vivid_details && Array.isArray(sceneData.vivid_details)) {
              sceneData.vivid_details = sceneData.vivid_details.map(({ is_correct, ...v }) => v)
            }
            return sceneData
          })
          exportFile(filename + '.json', new Blob([JSON.stringify({ scenes }, null, 2)]), { mimeType: 'application/json' })
          mainStore.drawer = false
          return
        }

        // Task 3.2: export memory agent JSON
        if (mainStore.selectedTask === 'Task 3.2 memory agent') {
          // Helper function to process memory_type with custom
          const processMemoryType = (memoryType, customMemoryType) => {
            if (!Array.isArray(memoryType)) return []
            // Replace 'custom' with custom value if exists
            return memoryType.map(type => {
              if (type === 'custom' && customMemoryType) {
                return customMemoryType
              }
              return type
            })
          }
          
 // Format short term memory according to new task3_2.md format
 const shortTermMemory = mainStore.task32ShortTermMemory.map((item) => {
  const { id, info_context, custom_memory_type, ...itemData } = item
  
  // Ensure usage_time exists
  const usageTime = itemData.usage_time || {
    start_time: 0,
    end_time: 0
  }
  
  // Build the formatted memory unit
  const memoryUnit = {
    memory_unit_id: itemData.memory_unit_id || `stm_${Date.now()}${Math.floor(Math.random() * 1000)}`,
    label: itemData.label || '',
    start_time: itemData.start_time || 0, // From transcript
    end_time: itemData.end_time || 0, // From transcript
    memory_reason: itemData.memory_reason || '',
    memory_type: processMemoryType(itemData.memory_type, custom_memory_type),
    importance_score: itemData.importance_score || 3,
    usage_time: {
      start_time: usageTime.start_time || 0, // User input
      end_time: usageTime.end_time || 0 // User input
    },
    event_context: itemData.event_context || '',
    audio_flag: itemData.audio_flag !== undefined ? itemData.audio_flag : 0,
    timestamp_created: itemData.timestamp_created || new Date().toISOString()
  }
  
  // Add object if it exists
  if (itemData.object && itemData.object.object_id) {
    memoryUnit.object = {
      object_id: itemData.object.object_id,
      role: itemData.object.role || '',
      bbox: itemData.object.bbox || [],
      frame: itemData.object.frame || 0,
      time: itemData.object.time || 0
    }
  }
  
  return memoryUnit
})

          // Format long term memory
          let longTermMemory = []
          if (mainStore.task32LongTermMemory && mainStore.task32LongTermMemory.length > 0) {
            const ltm = mainStore.task32LongTermMemory[0]
            const formattedLTM = {
              events: (ltm.events || []).map((event) => {
                const { id, ...eventData } = event
                return {
                  event_id: eventData.event_id,
                  label: eventData.label || '',
                  start_time: eventData.start_time,
                  end_time: eventData.end_time,
                  event_context: eventData.event_context || '',
                  memory_reason: eventData.memory_reason || '',
                  memory_type: processMemoryType(eventData.memory_type, eventData.custom_memory_type),
                  importance_score: eventData.importance_score || 3,
                  timestamp_created: eventData.timestamp_created || new Date().toISOString()
                }
              }),
              audio_info: (ltm.audio_info || []).map((audio) => {
                const { id, ...audioData } = audio
                return {
                  label: audioData.label || '',
                  start_time: audioData.start_time,
                  end_time: audioData.end_time,
                  info_context: audioData.info_context || '',
                  memory_reason: audioData.memory_reason || '',
                  memory_type: processMemoryType(audioData.memory_type, audioData.custom_memory_type),
                  importance_score: audioData.importance_score || 3,
                  timestamp_created: audioData.timestamp_created || new Date().toISOString()
                }
              }),
              objects: (ltm.objects || []).map((obj) => {
                const { id, ...objData } = obj
                return {
                  object_id: objData.object_id,
                  label: objData.label || '',
                  memory_reason: objData.memory_reason || '',
                  memory_type: processMemoryType(objData.memory_type, objData.custom_memory_type),
                  importance_score: objData.importance_score || 3,
                  bbox: objData.bbox || [],
                  frame: objData.frame || 0,
                  time: objData.time || 0,
                  timestamp_created: objData.timestamp_created || new Date().toISOString()
                }
              })
            }
            longTermMemory = [formattedLTM]
          }

          // Combine into final format according to task3_2.md
          // Format: [{ short_term_memory: [...], long_term_memory: [...] }]
          const output = [{
            short_term_memory: shortTermMemory.length > 0 ? shortTermMemory : [],
            long_term_memory: longTermMemory.length > 0 ? longTermMemory : []
          }]

          exportFile(filename + '.json', new Blob([JSON.stringify(output, null, 2)]), { mimeType: 'application/json' })
          mainStore.drawer = false
          return
        }

        // default export
        const data = {
          version: PACKAGE_VERSION,
          annotation: annotationStore.exportAnnotation(),
          config: configurationStore.exportConfig()
        }
        exportFile(filename + '_data.json', new Blob([JSON.stringify(data)]), { mimeType: 'text/plain' })
        mainStore.drawer = false
      })
    },
    handleSubmit: () => {
      submitLoading.value = true
      const data = {
        version: PACKAGE_VERSION,
        annotation: annotationStore.exportAnnotation(),
        config: configurationStore.exportConfig()
      }
      console.debug('Submitting to: ' + mainStore.submitURL)
      fetch(mainStore.submitURL, {
        method: 'post',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(data)
      })
        .then((res) => {
          submitLoading.value = false
          if (res.ok) {
            console.debug('Success', res)
            res.json().then((data) => {
              const { message, clipboard, type } = data
              if (message) {
                utils.notify('Server: ' + message, type || 'positive')
              }
              if (clipboard) {
                copyToClipboard(clipboard)
                  .then(() => {
                    utils.notify('Copied to clipboard: ' + clipboard, 'positive', 0, 'center')
                  })
                  .catch(() => {
                    utils.notify('Failed to copy to clipboard, please do it manually: ' + clipboard, 'negative', 10000)
                  })
              }
            })
          } else {
            utils.notify(`Failed to submit: ${res.statusText} (${res.status})`, 'warning')
          }
        })
        .catch((err) => {
          submitLoading.value = false
          utils.notify('Failed to submit: ' + err, 'negative')
        })
    },
    submitLoading
  }
}