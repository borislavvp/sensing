import test from 'node:test'
import assert from 'node:assert/strict'
import { buildRecommendationExport } from '../src/libs/recommendationExport.mjs'

const scenes = [{
  start_time: 300, end_time: 600,
  actions: [
    { id: 0, type: 'Command', action: 'Take a photo' },
    { id: 1, type: 'Command', action: 'Take a photo' },
    { id: 2, type: 'Fun_Fact', action: 'Original fact' }
  ]
}]
const accepted = (overrides = {}) => ({
  scene_index: 0, original_id: 0, type: 'Command',
  original_action: 'Take a photo', action: 'Take a photo',
  ...overrides
})

test('unchanged acceptance retains every original candidate, including ID zero', () => {
  const [result] = buildRecommendationExport(scenes, [accepted()])
  assert.deepEqual(result.recommendation_list, scenes[0].actions.map(a => ({
    id: a.id, type: a.type.toLowerCase(), content: a.action
  })))
  assert.equal(result.accepted_recommendation_list[0].id, 0)
  assert.equal(result.accepted_recommendation_list[0].modified_content, '')
})

test('modified acceptance retains its source and exports both texts, time and unselected objects', () => {
  const objects = { 8800: [{ label: 'camera', x: 10, y: 20 }] }
  const [result] = buildRecommendationExport(scenes, [accepted({
    action: 'Take a video', time_interval: [280, 620],
    selected_for_objects: false, object_list: objects
  })])
  assert.deepEqual(result.recommendation_list, scenes[0].actions.map(a => ({
    id: a.id, type: a.type.toLowerCase(), content: a.action
  })))
  assert.deepEqual(result.accepted_recommendation_list[0], {
    id: 0, number: 1, type: 'command', original_content: 'Take a photo',
    modified_content: 'Take a video', time_interval: [280, 620], object_list: objects
  })
})

test('reverting an edit clears modified content even if a stale field remains', () => {
  const [result] = buildRecommendationExport(scenes, [accepted({ modified_content: 'Old edit' })])
  assert.equal(result.accepted_recommendation_list[0].modified_content, '')
  assert.deepEqual(result.recommendation_list.map(r => r.id), [0, 1, 2])
})

test('IDs are scoped to scenes and ranking follows accepted order', () => {
  const result = buildRecommendationExport([...scenes, scenes[0]], [
    accepted({ original_id: 2, original_action: 'Original fact', action: 'Original fact' }),
    accepted()
  ])
  assert.deepEqual(result[0].accepted_recommendation_list.map(r => [r.id, r.number]), [[2, 1], [0, 2]])
  assert.deepEqual(result[0].recommendation_list.map(r => r.id), [0, 1, 2])
  assert.equal(result[1].recommendation_list.length, 3)
  assert.deepEqual(result[1].accepted_recommendation_list, [])
})

test('older in-memory entries recover original text by ID without mutating input', () => {
  const entry = accepted({ original_action: undefined, action: 'Edited photo request' })
  const before = structuredClone(entry)
  const [result] = buildRecommendationExport(scenes, [entry])
  assert.equal(result.accepted_recommendation_list[0].original_content, 'Take a photo')
  assert.equal(result.accepted_recommendation_list[0].modified_content, 'Edited photo request')
  assert.deepEqual(entry, before)
})

test('source snapshot preserves the language that was accepted', () => {
  const [result] = buildRecommendationExport(scenes, [accepted({
    original_action: '拍照', action: '拍一张照片'
  })])
  assert.equal(result.accepted_recommendation_list[0].original_content, '拍照')
  assert.equal(result.accepted_recommendation_list[0].modified_content, '拍一张照片')
})
