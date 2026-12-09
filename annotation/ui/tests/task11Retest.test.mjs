import test from 'node:test'
import assert from 'node:assert/strict'
import { prepareTask11Retest, buildTask11RetestExport } from '../src/libs/task11Retest.mjs'
const source = { recorded: [
  { id: 0, start: 10, end: 12, command: 'make a photo', explanation: 'OLD',
    'video segment': { start: -1, end: -1, type: 'OLD' }, objects: [{label: 'OLD'}] },
  { start: 11, end: 13, command: 'record a video', explanation: 'OLD',
    'video segment': {start: 9, end: 20, 'action description': 'OLD', attention: 'OLD'} }
], nonRecorded: [{ start: 0, end: 10, type: 'OLD' }] }

test('keeps events and existing segment ranges; removes all old answers and nonRecorded', () => {
  const before = structuredClone(source)
  const {commands, videoSegments} = prepareTask11Retest(source, 'a.json')
  assert.equal(commands.length, 2)
  assert.equal(commands[0].source_item_id, 0)
  assert.equal(commands[1].source_item_id, 'a.json#recorded[1]')
  assert.deepEqual(commands.map(c => [c.start_time, c.end_time, c.command]), [[10,12,'make a photo'],[11,13,'record a video']])
  assert.deepEqual([videoSegments[0].start,videoSegments[0].end],[-1,-1])
  assert.deepEqual([videoSegments[1].start,videoSegments[1].end],[9,20])
  assert.equal(videoSegments[1].type,'')
  assert.ok(!JSON.stringify({commands,videoSegments}).includes('OLD'))
  assert.deepEqual(source,before)
})

test('rejects wrong formats, invalid intervals, invalid commands and duplicate source IDs', () => {
  for (const invalid of [[], {}, {recorded:[]}, {recorded:[{...source.recorded[0],end:1}]},
    {recorded:[{...source.recorded[0],command:'unknown'}]},
    {recorded:[{...source.recorded[0],'video segment':{start:-1,end:12}}]},
    {recorded:[source.recorded[0],source.recorded[0]]}]) {
    assert.throws(() => prepareTask11Retest(invalid,'a.json'))
  }
})

test('exports new answers and explicit object ownership even when intervals overlap', () => {
  const {commands,videoSegments} = prepareTask11Retest(source,'a.json')
  commands[0].explanation = 'new reason'
  commands[0].retest_status = 'annotated'
  commands[0].object_list = [{id:'a',frame:110},{id:'deleted',frame:110}]
  commands[1].object_list = [{id:'b',frame:110}]
  commands[1].retest_status = 'cannot_remember'
  commands[1].retest_note = 'not sure'
  const output = buildTask11RetestExport(commands,videoSegments,{110:[
    {_vid:'a',x:1,y:2,width:3,height:4,labelText:'target A',expectedResponse:'new expectation'},
    {_vid:'b',x:5,y:6,width:7,height:8,labelText:'target B'},
    {_vid:'unrelated',labelText:'unrelated'}
  ]},[],{source_file:'a.json',phase:'retest'})
  assert.deepEqual(output.recorded.map(r=>r.objects.map(o=>o.label)),[['target A'],['target B']])
  assert.equal(output.recorded[0].objects[0].expectation,'new expectation')
  assert.equal(output.recorded[0].explanation,'new reason')
  assert.equal(output.recorded[0].source_item_id,0)
  assert.equal(output.recorded[1].retest.status,'cannot_remember')
  assert.equal(output.recorded[1].retest.note,'not sure')
  assert.deepEqual(output.nonRecorded,[])
  assert.ok(!JSON.stringify(output).includes('OLD'))
})
