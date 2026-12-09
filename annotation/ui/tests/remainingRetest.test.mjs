import test from 'node:test'
import assert from 'node:assert/strict'
import { prepareRemainingRetest, buildRemainingRetestExport, task21MissingFields } from '../src/libs/remainingRetest.mjs'
const metadata={source_file:'old.json',participant_id:'P01'}
const annotation={objectAnnotationListMap:{},video:{fps:30}}

test('VQA keeps event identity and clears question, response and objects',()=>{
 const source=[{id:0,start:1,end:5,text:'OLD QUESTION','expected response':'OLD RESPONSE',objects:[{label:'OLD'}]}]
 const original=structuredClone(source)
 const {items}=prepareRemainingRetest('2.1',source,'old.json')
 assert.equal(items[0].source_item_id,0)
 assert.deepEqual([items[0].start_time,items[0].end_time],[1,5])
 assert.equal(items[0].text,'');assert.equal(items[0].description,'');assert.deepEqual(items[0].object_list,[])
 assert.ok(!JSON.stringify(items).includes('OLD'));assert.deepEqual(source,original)
 items[0].text='new question';items[0].description='new response'
 items[0].object_list=[{id:'mine',frame:60}]
 const result=buildRemainingRetestExport({retestSession:{task:'2.1',metadata},vqaData:items},
  {video:{fps:30},objectAnnotationListMap:{60:[{_vid:'mine',labelText:'new target',width:20,height:10}, {_vid:'other',labelText:'wrong target'}]}})
 assert.equal(result[0]['expected response'],'new response');assert.equal(result[0].objects.length,1)
 assert.equal(result[0].objects[0].time,2);assert.equal(result[0].retest.status,'annotated')
})

test('PTJ exports fixed intervals, new reasons, source identity and uncertainty',()=>{
 const {items}=prepareRemainingRetest('2.2.1',[{start_time:4,end_time:20,text:'OLD'}],'ptj.json')
 assert.equal(items[0].text,'')
 items[0].text='new reason';items[0].retest_status='unable_to_judge'
 const [result]=buildRemainingRetestExport({retestSession:{task:'2.2.1',metadata},forbiddenSegments:items},annotation)
 assert.deepEqual([result.start_time,result.end_time],[4,20]);assert.equal(result.text,'new reason')
 assert.equal(result.source_path,'[0]');assert.equal(result.retest.status,'unable_to_judge')
})

const candidate={id:0,intent_category:'Task_Assistance',proactive_recommendation:'English candidate',chinese_proactive_recommendation:'中文候选'}
test('recommendation retest retains only original candidates; zero acceptance can be completed',()=>{
 const {items}=prepareRemainingRetest('2.2.2',[{start_time:0,end_time:300,proactive_recommendations:[candidate],
 accepted_recommendation_list:[{id:0,modified_content:'OLD EDIT',time_interval:[20,30]}]}],'raw.json','zh')
 assert.equal(items[0].actions[0].action,'中文候选');assert.ok(!JSON.stringify(items).includes('OLD EDIT'))
 const main={retestSession:{task:'2.2.2',metadata},recommendationData:items,task222AcceptedRecommendations:[]}
 let [result]=buildRemainingRetestExport(main,annotation)
 assert.equal(result.retest.status,'pending')
 items[0].retest_status='annotated'
 ;[result]=buildRemainingRetestExport(main,annotation)
 assert.equal(result.retest.status,'annotated');assert.deepEqual(result.accepted_recommendation_list,[])
 assert.equal(result.recommendation_list[0].id,0)
})

test('incomplete old candidate exports and duplicate IDs are rejected',()=>{
 for(const scene of [
  {recommendation_list:[{type:'t',content:'missing id'}]},
  {recommendation_list:[{id:1,type:'t',content:'x'}],accepted_recommendation_list:[{id:2}]},
  {proactive_recommendations:[candidate,candidate]}
 ]) assert.throws(()=>prepareRemainingRetest('2.2.2',[{start_time:0,end_time:300,...scene}],'old.json'))
})

test('3.2 preserves all groups and timestamps without answers, geometry or default ratings',()=>{
 const old={start_time:5,end_time:10,label:'OLD',memory_reason:'OLD',memory_type:['OLD'],importance_score:5,event_context:'OLD',info_context:'OLD'}
 const source=[{short_term_memory:[{...old,memory_unit_id:'stm1',usage_time:{start_time:30,end_time:40},audio_flag:1,
 object:{object_id:'obj1',role:'OLD',frame:6,time:0.2,bbox:[1,2,3,4]}}],long_term_memory:[
 {events:[{...old,event_id:0}],audio_info:[old],objects:[{object_id:'o',time:12,frame:360,label:'OLD',bbox:[1,2,3,4]}]},
 {events:[{...old,event_id:9}],audio_info:[],objects:[]}]}, {short_term_memory:[],long_term_memory:[]}]
 const prepared=prepareRemainingRetest('3.2',source,'memory.json')
 assert.equal(prepared.items.length,5)
 assert.ok(!JSON.stringify(prepared).includes('OLD'));assert.ok(!JSON.stringify(prepared).includes('bbox'))
 assert.ok(prepared.items.every(i=>i.importance_score===null))
 prepared.items[0].importance_score=2;prepared.items[0].audio_flag=0
 prepared.items[0].memory_type=['custom'];prepared.items[0].custom_memory_type='new type'
 const output=buildRemainingRetestExport({retestSession:{task:'3.2',metadata,...prepared}},annotation)
 assert.equal(output.length,2);assert.equal(output[0].long_term_memory.length,2)
 assert.equal(output[0].long_term_memory[0].events[0].event_id,0)
 assert.equal(output[0].long_term_memory[0].events[0].importance_score,null)
 assert.equal(output[0].short_term_memory[0].importance_score,2)
 assert.equal(output[0].short_term_memory[0].audio_flag,0)
 assert.deepEqual(output[0].short_term_memory[0].usage_time,{start_time:30,end_time:40})
 assert.deepEqual(output[0].short_term_memory[0].memory_type,['new type'])
 assert.equal(output[0].long_term_memory[0].objects[0].retest.scope,'metadata_only')
 assert.ok(!JSON.stringify(output).includes('bbox'))
})

test('3.1 saves only the original prompt and new recording reference',()=>{
 const output=buildRemainingRetestExport({retestSession:{task:'3.1',metadata,prompt:'Recall your day',recording_file:'new.wav',status:'recorded',note:''}},annotation)
 assert.equal(output.prompt,'Recall your day');assert.equal(output.recording_file,'new.wav');assert.equal(output.status,'recorded')
 assert.ok(!('scenes' in output))
})

test('wrong task input and invalid ranges fail before state changes',()=>{
 assert.throws(()=>prepareRemainingRetest('2.1',[{start:0,end:1,emotions:[]}],'a'))
 assert.throws(()=>prepareRemainingRetest('2.2.1',[{start_time:10,end_time:1,text:''}],'a'))
 assert.throws(()=>prepareRemainingRetest('3.2',[{scenes:[]}],'a'))
})


test('VQA derives optional requirements independently without retaining old content',()=>{
 const rows = [
  {text:'OLD QUESTION', 'expected response':'OLD RESPONSE', objects:[{label:'OLD TARGET',x:10,y:20,width:50,height:30}]},
  {text:'OLD QUESTION', 'expected response':'OLD RESPONSE', objects:[]},
  {text:'OLD QUESTION', 'expected response':'   ', objects:[{label:'OLD TARGET'}]},
  {text:'OLD QUESTION'},
  {text:'OLD QUESTION', 'expected response':null, objects:[]}
 ].map((row,index)=>({...row,start:index,end:index+1}))
 const {items}=prepareRemainingRetest('2.1',rows,'vqa.json')
 assert.deepEqual(items.map(r=>r.retest_requirements),[
  {expected_response:true,bbox:true},{expected_response:true,bbox:false},
  {expected_response:false,bbox:true},{expected_response:false,bbox:false},{expected_response:false,bbox:false}
 ])
 assert.ok(!JSON.stringify(items).includes('OLD'))
 assert.deepEqual(task21MissingFields(items[0],{}),['question','expected_response','bbox'])
 assert.deepEqual(task21MissingFields(items[3],{}),['question'])
 items[0].text='new question';items[0].description='new answer';items[0].object_list=[{id:'box',frame:30}]
 assert.deepEqual(task21MissingFields(items[0],{}),['bbox'])
 assert.deepEqual(task21MissingFields(items[0],{30:[{_vid:'box',width:0,height:4}]}),['bbox'])
 const objectMap={30:[{_vid:'box',width:4,height:5}]}
 assert.deepEqual(task21MissingFields(items[0],objectMap),[])
 let result=buildRemainingRetestExport({retestSession:{task:'2.1',metadata},vqaData:items},{video:{fps:30},objectAnnotationListMap:objectMap})
 assert.equal(result[0].retest.status,'annotated')
 assert.deepEqual(result[0].retest.required_fields,{expected_response:true,bbox:true})
 result=buildRemainingRetestExport({retestSession:{task:'2.1',metadata},vqaData:items},annotation)
 assert.equal(result[0].retest.status,'pending')
 assert.deepEqual(result[0].retest.missing_fields,['bbox'])
 items[0].retest_status='unable_to_judge'
 result=buildRemainingRetestExport({retestSession:{task:'2.1',metadata},vqaData:items},annotation)
 assert.equal(result[0].retest.status,'pending')
 items[3].text='question only'
 result=buildRemainingRetestExport({retestSession:{task:'2.1',metadata},vqaData:items},annotation)
 assert.equal(result[3].retest.status,'annotated')
})

test('old acceptance counts are matched by window, including zero, without answer content', async()=>{
 const {recommendationCountHints}=await import('../src/libs/remainingRetest.mjs')
 const scenes=[{start_time:0,end_time:300,actions:[candidate]}, {start_time:300,end_time:600,actions:[candidate,candidate]}]
 const old=[{start_time:300,end_time:600,accepted_recommendation_list:[{original_content:'HIDDEN',id:8},{modified_content:'HIDDEN',id:9}]},
  {start_time:0,end_time:300,accepted_recommendation_list:[]}]
 const before=structuredClone(scenes)
 assert.deepEqual(recommendationCountHints(scenes,old),[0,2])
 assert.deepEqual(scenes,before)
 for(const bad of [old.slice(1),[old[0],old[0]], [{...old[1],end_time:290},old[0]],
  [{...old[1],accepted_recommendation_list:undefined},old[0]], [{...old[1],accepted_recommendation_list:[{},{}]},old[0]]]) {
  assert.throws(()=>recommendationCountHints(scenes,bad))
 }
})

test('exports count-assisted retest provenance while accepting a different number',()=>{
 const {items}=prepareRemainingRetest('2.2.2',[{start_time:0,end_time:300,proactive_recommendations:[candidate]}],'raw.json')
 const main={retestSession:{task:'2.2.2',metadata:{...metadata,count_source_file:'old_accepted.json'}},recommendationData:items,task222AcceptedRecommendations:[]}
 assert.equal(buildRemainingRetestExport(main,annotation)[0].retest.accepted_count_hint_shown,false)
 items[0].source_accepted_count=1
 let [result]=buildRemainingRetestExport(main,annotation)
 assert.equal(result.retest.source_accepted_count,1)
 assert.equal(result.retest.accepted_count_hint_shown,true)
 assert.deepEqual(result.accepted_recommendation_list,[])
 items[0].source_accepted_count=0
 ;[result]=buildRemainingRetestExport(main,annotation)
 assert.equal(result.retest.source_accepted_count,0)
 assert.equal(result.retest.accepted_count_hint_shown,true)
})
