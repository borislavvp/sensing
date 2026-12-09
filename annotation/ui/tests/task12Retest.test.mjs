import test from 'node:test'
import assert from 'node:assert/strict'
import { prepareTask12Retest, task12RetestStatus } from '../src/libs/task12Retest.mjs'

const original = [{ start: 12.345, end: 67.89, duration: 55.545,
  emotions: [{ emotion_label: 'Stress', emotion_level: '5', description: 'OLD ANSWER' }],
  objects: [{ label: 'OLD OBJECT', X: 3 }], extra: 'OLD HIDDEN ANSWER' }]

test('preserves exact intervals and stable correspondence without copying any answers', () => {
  const copy = structuredClone(original)
  const [segment] = prepareTask12Retest(original, 'P01_task12.json')
  assert.equal(segment.start, original[0].start)
  assert.equal(segment.end, original[0].end)
  assert.equal(segment.source_item_id, 'P01_task12.json#1')
  assert.equal(segment.source_index, 0)
  assert.equal(segment.retest_status, '')
  assert.equal(segment.retest_note, '')
  assert.ok(!JSON.stringify(segment).includes('OLD'))
  assert.ok(!('emotions' in segment))
  assert.ok(!('objects' in segment))
  assert.deepEqual(original, copy)
  assert.deepEqual(prepareTask12Retest(original, 'P01_task12.json'), [segment])
})

test('preserves existing IDs including zero and rejects duplicate identities', () => {
  assert.equal(prepareTask12Retest([{ ...original[0], id: 0 }], 'a.json')[0].source_item_id, 0)
  assert.equal(prepareTask12Retest([{ ...original[0], source_item_id: 'original-1' }], 'a.json')[0].source_item_id, 'original-1')
  assert.throws(() => prepareTask12Retest([{ ...original[0], id: 1 }, { ...original[0], id: 1 }], 'a.json'), /重复/)
})

test('rejects wrong task formats and invalid ranges before applying any state', () => {
  for (const data of [null, {}, [], [{ start: 1, end: 2 }], [{ ...original[0], start: -1 }],
    [{ ...original[0], end: 0 }], [{ ...original[0], start: '12' }]]) {
    assert.throws(() => prepareTask12Retest(data, 'a.json'))
  }
})

test('distinguishes missing answers, complete answers and uncertainty', () => {
  assert.equal(task12RetestStatus({}, []), 'pending')
  assert.equal(task12RetestStatus({}, [{ label: null, level: null }]), 'pending')
  assert.equal(task12RetestStatus({}, [{ label: 'Joy', level: null }]), 'pending')
  assert.equal(task12RetestStatus({}, [{ label: 'Joy', level: 3 }]), 'annotated')
  assert.equal(task12RetestStatus({}, [{ label: 'other', customLabel: '', level: 3 }]), 'pending')
  assert.equal(task12RetestStatus({ retest_status: 'cannot_remember' }, []), 'cannot_remember')
  assert.equal(task12RetestStatus({ retest_status: 'unable_to_judge' }, [{ label: 'Joy', level: 3 }]), 'unable_to_judge')
})

test('creates exactly the original number of blank emotions per interval, including zero', async () => {
  const { createTask12RetestEmotions } = await import('../src/libs/task12Retest.mjs')
  const segments = prepareTask12Retest([
    { ...original[0], emotions: [...original[0].emotions, ...original[0].emotions] },
    { ...original[0], emotions: [] },
    original[0]
  ], 'counts.json')
  assert.deepEqual(segments.map(s => s.source_emotion_count), [2, 0, 1])
  const rows = createTask12RetestEmotions(segments)
  assert.equal(rows.length, 3)
  assert.equal(new Set(rows.map(r => r.id)).size, 3)
  for (const segment of segments) {
    const group = rows.filter(r => r.segmentId === segment.id)
    assert.equal(group.length, segment.source_emotion_count)
    for (const row of group) {
      assert.equal(row.label, null)
      assert.equal(row.level, null)
      assert.equal(row.description, '')
      assert.equal(row.customLabel, '')
    }
    assert.equal(task12RetestStatus(segment, group), group.length ? 'pending' : 'annotated')
  }
  rows[0].label = 'Joy'
  rows[0].level = 2
  const firstGroup = rows.filter(r => r.segmentId === segments[0].id)
  assert.equal(task12RetestStatus(segments[0], firstGroup), 'pending')
  firstGroup[1].label = 'Surprise'
  firstGroup[1].level = 4
  assert.equal(task12RetestStatus(segments[0], firstGroup), 'annotated')
  assert.equal(task12RetestStatus(segments[0], firstGroup.slice(0, 1)), 'pending')
  assert.equal(task12RetestStatus(segments[0], [...firstGroup, firstGroup[0]]), 'pending')
  assert.equal(rows[2].label, null)
})
