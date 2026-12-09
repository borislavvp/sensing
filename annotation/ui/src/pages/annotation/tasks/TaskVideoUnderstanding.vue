<template>
  <main class="understanding q-pa-md">
    <header class="row items-center justify-between q-mb-md">
      <div><h5 class="q-my-none">Video Understanding Annotation</h5><div class="text-caption">{{ annotationStore.video.name }} · {{ formatTime(duration) }}</div></div>
      <div class="row items-center q-gutter-sm">
        <span class="text-caption">{{ participant || 'Local draft' }}</span><span :class="saveState === 'Failed to save' ? 'text-negative' : 'text-grey-7'">{{ saveState }}</span>
        <q-btn v-if="saveState === 'Failed to save'" outline label="Retry save" @click="retrySave" />
        <q-btn outline icon="file_upload" label="Load annotations" @click="pickJson" />
        <q-btn color="primary" icon="download" label="Export JSON" @click="downloadJson" />
      </div>
    </header>
    <div class="workspace">
    <div class="media-pane"><section>
        <div class="player-wrap" @click="markStart"><video ref="player" :src="annotationStore.video.src" class="player bg-black" playsinline @timeupdate="tick" @loadedmetadata="metadata" /><div v-if="startMarked" class="start-badge">Start {{ formatTime(start) }} · press M to end</div></div>
        <div class="row items-center q-gutter-sm q-mt-sm">
          <q-btn dense outline icon="fast_rewind" label="−5 s" @click="seek(-5)" />
          <q-btn dense outline icon="first_page" label="Mark start" @click="markStart" />
          <q-btn dense outline icon="last_page" label="End & annotate (M)" @click="finishCut" />
          <q-btn dense outline icon="fast_forward" label="+5 s" @click="seek(5)" />
          <strong>{{ formatTime(current) }} / {{ formatTime(duration) }}</strong>
          <q-select v-model="speed" :options="[0.5,1,1.5,2]" label="Speed" dense outlined style="width:105px" @update:model-value="setSpeed" />
          <q-btn flat dense label="Shortcuts" @click="showShortcuts = !showShortcuts" />
        </div>
        <p v-if="showShortcuts" class="text-caption q-mt-sm">Click video or [ to mark start · M to end and annotate · Space play/pause · ←/→ seek 2 s · Shift+←/→ seek 10 s · J/K previous/next visible event · / search. Shortcuts pause while typing.</p>
    </section>
    <section class="timeline q-mt-lg">
      <div class="row items-center justify-between"><h6 class="q-my-none">Recording overview</h6><strong>{{ formatTime(current) }} / {{ formatTime(duration) }}</strong></div>
      <div class="text-caption text-grey-7">Use the slider to seek. Orange bars show parts with pending proposals.</div>
      <div class="slider-wrap q-mt-sm"><div class="slider-events"><span v-for="bin in eventBins" :key="bin.index" class="slider-event" :class="bin.pending ? 'pending' : 'accepted'" :style="{left:`${bin.index / 240 * 100}%`,opacity:Math.min(1,0.35+bin.count*0.18)}" :title="`${bin.count} events${bin.pending ? ` · ${bin.pending} pending` : ''}`" /></div><q-slider v-model="sliderTime" :min="0" :max="duration || 1" :step="0.1" label :label-value="formatTime(sliderTime)" @update:model-value="seekTo" /></div>
      <div class="overview-labels"><span>0:00</span><span>{{ formatTime(duration / 2) }}</span><span>{{ formatTime(duration) }}</span></div>
    </section>
    <section v-if="participant" class="timeline q-mt-md">
      <div class="row items-center justify-between"><h6 class="q-my-none">Review tracks</h6><span class="text-caption">{{ coverageDoc?.intervals.length || 0 }} context coverage · {{ privacyDoc?.intervals.length || 0 }} privacy events</span></div>
      <p class="text-caption q-mb-sm">Mark inspected facets to make absent events usable as negatives. Privacy intervals are kept separate from context events.</p>
      <div class="row q-gutter-sm"><q-btn outline label="Mark context coverage" @click="openTrack('coverage')" /><q-btn outline label="Mark privacy exposure" @click="openTrack('privacy')" /><q-btn outline label="Mark privacy coverage" @click="openTrack('privacy_coverage')" /></div>
      <div v-for="row in coverageDoc?.intervals || []" :key="row.id" class="track-row"><span>{{ formatTime(row.start_s) }}–{{ formatTime(row.end_s) }} · {{ row.complete_facets.join(', ') }} · {{ row.annotation_complete ? 'complete' : 'partial' }}</span><q-btn flat dense icon="delete" aria-label="Delete coverage" @click="deleteTrack('coverage',row.id)" /></div>
      <div v-for="row in privacyDoc?.intervals || []" :key="row.id" class="track-row"><span>{{ formatTime(row.start_s) }}–{{ formatTime(row.end_s) }} · {{ row.category }}</span><q-btn flat dense icon="delete" aria-label="Delete privacy interval" @click="deleteTrack('privacy',row.id)" /></div>
      <div v-for="row in privacyCoverageDoc?.intervals || []" :key="row.id" class="track-row"><span>{{ formatTime(row.start_s) }}–{{ formatTime(row.end_s) }} · privacy checked: {{ row.complete_categories.join(', ') }} · {{ row.annotation_complete ? 'complete' : 'partial' }}</span><q-btn flat dense icon="delete" aria-label="Delete privacy coverage" @click="deleteTrack('privacy_coverage',row.id)" /></div>
    </section>
    </div>
    <aside class="review-panel">
      <div class="review-heading"><div><div class="text-h6">Events</div><div class="text-caption">{{ pendingCount }} pending · {{ acceptedCount }} accepted · {{ rejectedCount }} rejected</div></div><q-btn v-if="pendingCount" dense color="orange-8" icon="skip_next" label="Next pending" @click="nextPending" /></div>
      <q-input ref="searchInput" v-model="searchText" dense outlined clearable debounce="150" placeholder="Search events (/)" class="q-mt-md"><template #prepend><q-icon name="search" /></template></q-input>
      <div class="filter-row q-mt-sm"><q-select v-model="statusFilter" dense outlined :options="['All','Pending','Accepted','Rejected']" label="Status" /></div>
      <q-select v-model="timeFilter" dense outlined :options="timeOptions" emit-value map-options label="Recording section" class="q-mt-sm" />
      <q-toggle v-model="nearPlayhead" dense label="Near playhead (±5 min)" class="q-mt-xs" />
      <div class="text-caption text-grey-7 q-mb-xs">{{ filteredEvents.length }} shown · chronological order</div>
      <q-virtual-scroll v-if="filteredEvents.length" :items="filteredEvents" :virtual-scroll-item-size="70" class="review-list" v-slot="{ item }">
        <button :key="item.event_id || item.id" type="button" class="review-row" :class="{ selected:(item.event_id || item.id)===selectedId }" @click="edit(item)">
          <span class="row-main"><span class="event-time">{{ formatTime(item.start_s) }}–{{ formatTime(item.end_s) }}</span><span class="status-pill" :class="item.status || 'accepted'">{{ item.status || 'accepted' }}</span></span>
          <span class="event-description">{{ item.description }}</span>
          <span class="event-meta">{{ item.origin==='llm' ? 'AI proposal' : 'Manual' }}</span>
        </button>
      </q-virtual-scroll>
      <div v-else class="empty-list">No events match these filters.</div>
      <div v-if="participant" class="q-mt-md">
        <div class="row items-center justify-between"><strong>Structured facts</strong><span class="text-caption">{{ factsDoc?.facts?.filter(x=>x.status==='pending').length || 0 }} need review</span></div>
        <p class="text-caption q-mb-xs">Generated from accepted descriptions. Verify against the recording before benchmark use.</p>
        <q-virtual-scroll v-if="factsDoc?.facts?.length" :items="factsDoc.facts" :virtual-scroll-item-size="55" class="fact-list" v-slot="{ item }">
          <button :key="item.fact_id" type="button" class="review-row" @click="editFact(item)"><span class="row-main"><span class="event-time">{{ formatTime(item.start_s) }}</span><span class="status-pill" :class="item.status">{{ item.status }}</span></span><span class="event-description">{{ item.subject }} · {{ item.relation }} · {{ item.value }}</span></button>
        </q-virtual-scroll>
      </div>
    </aside>
    </div>
    <q-dialog v-model="editorOpen" persistent><q-card class="cut-dialog q-pa-md">
          <div class="text-h6">{{ selectedId ? 'Edit event' : 'New event' }}</div>
          <div v-if="selectedItem?.origin==='llm'" class="proposal-source q-mb-sm"><strong>AI proposal · {{ selectedItem.status }}</strong><div>{{ selectedItem.source_refs?.find(x=>x.kind==='transcript')?.excerpt }}</div><div v-for="lead in selectedItem.source_refs?.filter(x=>x.kind!=='transcript') || []" :key="lead.path" class="text-caption">Lead: {{ lead.text }}</div><div class="text-caption">Confirm against the recording before accepting.</div></div>
          <div class="text-caption q-mb-sm">Cut: {{ formatTime(start) }}–{{ formatTime(end) }}. Record only what the evidence supports.</div>
          <div class="preview-wrap"><video ref="previewPlayer" :src="annotationStore.video.src" class="preview-player bg-black" playsinline @timeupdate="previewTick" @loadedmetadata="previewReady" @seeking="previewClamp" /><div class="preview-caption">Selected cut only · {{ formatTime(start) }}–{{ formatTime(end) }}</div></div>
          <div class="q-mt-md text-caption">Drag the left and right handles to adjust the cut.</div>
          <q-range :model-value="cutRange" :min="cutWindowMin" :max="cutWindowMax" :step="0.01" label :left-label-value="formatPrecise(start)" :right-label-value="formatPrecise(end)" color="primary" @update:model-value="adjustCut" />
          <div class="overview-labels"><span>{{ formatTime(cutWindowMin) }}</span><span>{{ formatTime(cutWindowMax) }}</span></div>
          <q-btn outline icon="replay" label="Replay cut" class="q-my-sm" @click="previewCut" />
          <div class="row q-col-gutter-sm"><q-input class="col-6" v-model.number="start" type="number" step="0.01" label="Start (s)" outlined dense /><q-input class="col-6" v-model.number="end" type="number" step="0.01" label="End (s)" outlined dense /></div>
          <q-input v-model="description" type="textarea" autogrow label="One independently verifiable occurrence" outlined class="q-mt-sm" />
          <q-select v-model="evidenceModality" :options="['video','audio','both']" label="Evidence" outlined dense class="q-mt-sm" />
          <div class="row q-gutter-sm q-mt-md"><q-btn color="primary" :label="selectedItem?.origin==='llm' ? 'Save edits' : 'Save event'" @click="save()" /><q-btn v-if="selectedItem?.origin==='llm'" color="positive" label="Accept" @click="save('accepted')" /><q-btn v-if="selectedItem?.origin==='llm'" color="negative" outline label="Reject" @click="save('rejected')" /><q-btn flat label="Cancel" @click="cancelEdit" /><q-btn v-if="selectedId && selectedItem?.origin!=='llm'" flat color="negative" label="Delete" @click="remove" /></div>
          <div v-if="message" :class="messageError ? 'text-negative' : 'text-positive'" class="q-mt-sm">{{ message }}</div>
    </q-card></q-dialog>
    <q-dialog v-model="factEditorOpen"><q-card class="cut-dialog q-pa-md">
      <div class="text-h6">Review structured fact</div>
      <p v-if="factDraft.needs_reextract" class="text-negative">The source event changed. Re-run fact extraction before verifying this proposal.</p>
      <p class="text-caption">{{ factSource?.description }} · {{ formatTime(factDraft?.start_s) }}–{{ formatTime(factDraft?.end_s) }}</p>
      <div class="row q-col-gutter-sm"><q-input class="col-6" v-model="factDraft.subject" label="Subject ID" outlined dense /><q-select class="col-6" v-model="factDraft.relation" :options="factRelations" label="Relation" outlined dense /></div>
      <div class="row q-col-gutter-sm q-mt-sm"><q-input class="col-6" v-model="factDraft.value" label="Value ID" outlined dense /><q-input class="col-6" v-model="factDraft.object" label="Object ID (optional)" outlined dense /></div>
      <q-select v-model="factDraft.facet" :options="facets" label="Facet" outlined dense class="q-mt-sm" />
      <q-input v-model="factDraft.evidence_excerpt" label="Exact excerpt from event description" outlined dense class="q-mt-sm" />
      <p class="text-caption">Check the original cut before verifying. A spoken mention does not establish visual presence.</p>
      <div class="row q-gutter-sm"><q-btn color="positive" label="Verify" @click="saveFact('verified')" /><q-btn outline color="negative" label="Reject" @click="saveFact('rejected')" /><q-btn flat label="Cancel" @click="factEditorOpen=false" /></div>
      <div v-if="factError" class="text-negative">{{ factError }}</div>
    </q-card></q-dialog>
    <q-dialog v-model="trackOpen"><q-card class="cut-dialog q-pa-md">
      <div class="text-h6">{{ trackKind === 'coverage' ? 'Context coverage' : trackKind === 'privacy_coverage' ? 'Privacy coverage' : 'Privacy exposure' }}</div>
      <p class="text-caption">Use full-video seconds. Mark only the range and categories actually checked.</p>
      <div class="row q-col-gutter-sm"><q-input class="col-6" v-model.number="trackStart" type="number" step="0.01" label="Start (s)" outlined dense /><q-input class="col-6" v-model.number="trackEnd" type="number" step="0.01" label="End (s)" outlined dense /></div>
      <template v-if="trackKind !== 'privacy'">
        <q-select v-model="trackModalities" :options="['video','audio','transcript']" multiple use-chips label="Modalities inspected" outlined dense class="q-mt-sm" />
        <q-select v-model="trackFacets" :options="trackKind === 'coverage' ? facets : privacyCategories" multiple use-chips :label="trackKind === 'coverage' ? 'Facets checked for presence and absence' : 'Privacy categories checked for presence and absence'" outlined dense class="q-mt-sm" />
        <q-toggle v-if="trackKind === 'coverage' && trackFacets.includes('semantic_topic') && trackModalities.includes('transcript') && !trackModalities.includes('audio')" v-model="transcriptVerified" label="Transcript checked against recording audio" />
        <q-toggle v-model="trackComplete" label="Review complete for selected categories" />
      </template>
      <template v-else>
        <q-select v-model="privacyCategory" :options="privacyCategories" label="Privacy category" outlined dense class="q-mt-sm" />
        <q-select v-model="privacyModality" :options="['video','audio','both']" label="Evidence modality" outlined dense class="q-mt-sm" />
        <q-input v-model="privacyRegion" label="Region or object reference (optional)" outlined dense class="q-mt-sm" />
      </template>
      <div class="row q-gutter-sm q-mt-md"><q-btn color="primary" label="Save interval" @click="saveTrack" /><q-btn flat label="Cancel" @click="trackOpen=false" /></div>
      <div v-if="trackError" class="text-negative q-mt-sm">{{ trackError }}</div>
    </q-card></q-dialog>
  </main>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useAnnotationStore } from '~/store/annotation.js'
import { clamp } from './understandingTimeline.js'

const annotationStore = useAnnotationStore()
const facets = ['activity','place','object','interaction','environment','social','acoustic','semantic_topic','temporal']
const recordTypes = ['context_interval','atomic_event','audio_event','topic_interval']
const privacyCategories = ['face_visible','screen_content','readable_text','private_speech','restricted_location']
const factRelations = ['performs','has_state','located_at','interacts_with','mentions','discusses','requests','produces_sound','participates_in','ends']
const player = ref(null), previewPlayer = ref(null), current = ref(0), duration = ref(0), speed = ref(1), sliderTime = ref(0)
const annotations = ref([]), selectedId = ref(null), message = ref(''), messageError = ref(false)
const start = ref(0), end = ref(0), recordType = ref('atomic_event'), facet = ref('unclassified')
const description = ref(''), evidenceModality = ref('video'), certainty = ref('supported'), uncertaintyReason = ref('')
const showShortcuts = ref(false), editorOpen = ref(false), startMarked = ref(false)
const participant = ref(''), proposedDoc = ref(null), newDoc = ref(null)
const factsDoc = ref(null), factDraft = ref({}), factEditorOpen = ref(false), factError = ref('')
const coverageDoc = ref(null), privacyDoc = ref(null), trackOpen = ref(false), trackKind = ref('coverage')
const privacyCoverageDoc = ref(null)
const trackStart = ref(0), trackEnd = ref(0), trackModalities = ref(['video']), trackFacets = ref([]), trackComplete = ref(true)
const transcriptVerified = ref(false)
const privacyCategory = ref('face_visible'), privacyModality = ref('video'), privacyRegion = ref(''), trackError = ref('')
const searchInput = ref(null), searchText = ref(''), statusFilter = ref('All'), facetFilter = ref('All'), nearPlayhead = ref(false)
const timeFilter = ref(-1)
const saveState = ref('Loading draft…'), revision = ref(0)
const failedKind = ref(null)
let savePending = false, saving = false, loadToken = 0
const filePending = { proposed: false, new: false }, fileSaving = { proposed: false, new: false }
const trackPending = { coverage: false, privacy: false, privacy_coverage: false }, trackSaving = { coverage: false, privacy: false, privacy_coverage: false }
const identity = computed(() => ({ name: annotationStore.video.name || '', size: annotationStore.video.size || 0, last_modified: annotationStore.video.lastModified || 0 }))
const identityKey = computed(() => JSON.stringify(identity.value))
const legacyKey = computed(() => `vidat-video-understanding:${annotationStore.video.name || annotationStore.video.src}`)
const sorted = computed(() => [...annotations.value].sort((a,b) => a.start_s-b.start_s || a.end_s-b.end_s))
const timeOptions = computed(() => [{label:'All times',value:-1},...Array.from({length:Math.ceil(duration.value/600)},(_,index)=>({label:`${formatTime(index*600)}–${formatTime(Math.min(duration.value,(index+1)*600))}`,value:index}))])
const filteredEvents = computed(() => sorted.value.filter(item => {
  if(statusFilter.value !== 'All' && (item.status || 'accepted') !== statusFilter.value.toLowerCase())return false
  if(facetFilter.value !== 'All' && item.facet !== facetFilter.value)return false
  if(timeFilter.value>=0 && (item.end_s<timeFilter.value*600 || item.start_s>Math.min(duration.value,(timeFilter.value+1)*600)))return false
  if(nearPlayhead.value && Math.min(Math.abs(item.start_s-current.value),Math.abs(item.end_s-current.value))>300 && !(item.start_s<=current.value && item.end_s>=current.value))return false
  const query=(searchText.value||'').trim().toLocaleLowerCase()
  return !query || `${item.description} ${item.facet} ${item.record_type} ${item.source_refs?.[0]?.excerpt||''}`.toLocaleLowerCase().includes(query)
}))
const pendingCount = computed(() => annotations.value.filter(x => x.status === 'pending').length)
const acceptedCount = computed(() => annotations.value.filter(x => (x.status||'accepted') === 'accepted').length)
const rejectedCount = computed(() => annotations.value.filter(x => x.status === 'rejected').length)
const eventBins = computed(() => {
  if(!duration.value)return []
  const bins=new Map()
  for(const item of annotations.value){if(item.status==='rejected')continue;const index=clamp(Math.floor(item.start_s/duration.value*240),0,239);const bin=bins.get(index)||{index,count:0,pending:0};bin.count++;if(item.status==='pending')bin.pending++;bins.set(index,bin)}
  return [...bins.values()].sort((a,b)=>a.index-b.index)
})
const selectedItem = computed(() => annotations.value.find(x => (x.event_id || x.id) === selectedId.value))
const factSource = computed(() => annotations.value.find(x => x.event_id === factDraft.value?.event_id))
const parentOptions = computed(() => annotations.value.filter(x=>x.record_type==='context_interval' && x.status==='accepted' && (x.event_id||x.id)!==selectedId.value && x.start_s<=start.value && x.end_s>=end.value).map(x=>({label:`${formatTime(x.start_s)}–${formatTime(x.end_s)} · ${x.description}`,value:x.event_id||x.id})))
const relatedOptions = computed(() => annotations.value.filter(x=>(x.event_id||x.id)!==selectedId.value).map(x=>({label:`${formatTime(x.start_s)} · ${x.description}`,value:x.event_id||x.id})))
const cutRange = computed(() => ({ min: Number(start.value) || 0, max: Number(end.value) || 0 }))
const cutWindowMin = ref(0), cutWindowMax = ref(1)
const round = x => Math.round(x*100)/100
const formatTime = x => { const s=Math.max(0, Math.floor(x || 0)); return `${Math.floor(s/3600) ? `${Math.floor(s/3600)}:` : ''}${String(Math.floor(s/60)%60).padStart(2,'0')}:${String(s%60).padStart(2,'0')}` }
const formatPrecise = x => `${formatTime(x)}.${String(Math.round((Number(x)||0)*100)%100).padStart(2,'0')}`
const percent = (time, total) => `${total ? time / total * 100 : 0}%`
function tick(){ current.value=player.value?.currentTime||0; sliderTime.value=current.value }
async function metadata(){ duration.value=player.value?.duration||annotationStore.video.duration||0; await loadDraft() }
function setSpeed(){if(player.value)player.value.playbackRate=speed.value}
function seek(delta){if(player.value)player.value.currentTime=clamp(current.value+delta,0,duration.value)}
function seekTo(time){if(player.value)player.value.currentTime=clamp(time,0,duration.value)}
function nextPending(){const list=sorted.value.filter(x=>x.status==='pending');const item=list.find(x=>x.start_s>=current.value-0.01 && (x.event_id||x.id)!==selectedId.value)||list[0];if(item){statusFilter.value='Pending';facetFilter.value='All';timeFilter.value=-1;nearPlayhead.value=false;searchText.value='';edit(item)}}
function retrySave(){if(participant.value){if(['coverage','privacy','privacy_coverage'].includes(failedKind.value))saveReviewTrack(failedKind.value);else queueFileSave(failedKind.value||'new')}else queueSave()}
function markStart(){start.value=round(player.value?.currentTime||0);startMarked.value=true;selectedId.value=null;message.value=''}
function setCutWindow(){cutWindowMin.value=Math.max(0, start.value-30);cutWindowMax.value=Math.min(duration.value, end.value+30)}
function finishCut(){if(!startMarked.value){message.value='Click the video or Mark start first.';messageError.value=true;return}end.value=round(player.value?.currentTime||0);if(end.value<start.value){message.value='End must follow start.';messageError.value=true;return}player.value?.pause();setCutWindow();editorOpen.value=true;nextTick(previewReady)}
function previewReady(){if(previewPlayer.value)previewPlayer.value.currentTime=start.value}
function previewCut(){if(!previewPlayer.value)return;previewPlayer.value.currentTime=start.value;previewPlayer.value.play()}
function previewClamp(){if(previewPlayer.value && (previewPlayer.value.currentTime<start.value || previewPlayer.value.currentTime>end.value))previewPlayer.value.currentTime=start.value}
function previewTick(){if(previewPlayer.value && previewPlayer.value.currentTime>=end.value){previewPlayer.value.pause();previewPlayer.value.currentTime=start.value}}
function adjustCut(range){start.value=round(range.min);end.value=round(range.max);if(previewPlayer.value){previewPlayer.value.pause();previewPlayer.value.currentTime=start.value}}
function cancelEdit(){previewPlayer.value?.pause();editorOpen.value=false;clear()}
function clear(){selectedId.value=null;startMarked.value=false;start.value=round(current.value);end.value=round(current.value);recordType.value='atomic_event';facet.value='unclassified';description.value='';evidenceModality.value='video';certainty.value='supported';uncertaintyReason.value='';message.value=''}
function edit(item){selectedId.value=item.event_id || item.id;start.value=item.start_s;end.value=item.end_s;recordType.value=item.record_type;facet.value=item.facet;description.value=item.description;evidenceModality.value=item.evidence_modality;certainty.value=item.certainty||'supported';uncertaintyReason.value=item.uncertainty_reason||'';player.value.currentTime=item.start_s;player.value.pause();setCutWindow();editorOpen.value=true;nextTick(previewReady)}
function save(decision){
  if(!Number.isFinite(start.value)||!Number.isFinite(end.value)||start.value<0||end.value<start.value||end.value>duration.value||!description.value.trim()){message.value='Enter a description and an interval inside the video.';messageError.value=true;return}
  const original = selectedItem.value
  if((decision||original?.status||'accepted')==='accepted' && evidenceModality.value==='transcript'){message.value='Check the recording and choose video or audio evidence before accepting.';messageError.value=true;return}
  const id = selectedId.value || `H-${crypto.randomUUID()}`
  const interval={start_s:round(start.value),end_s:round(end.value)}
  const modalities=evidenceModality.value==='both'?['video','audio']:[evidenceModality.value]
  const item={...(original||{}),event_id:id,origin:original?.origin||'human',status:decision||original?.status||'accepted',taxonomy_version:'1.0',record_type:recordType.value,facet:facet.value,
    ...interval,description:description.value.trim(),evidence_modality:evidenceModality.value,
    evidence:modalities.map(modality=>({modality,...interval})),certainty:(decision==='accepted'&&certainty.value==='pending')?'supported':certainty.value,uncertainty_reason:uncertaintyReason.value.trim(),
    reviewed_at:decision?new Date().toISOString():original?.reviewed_at||new Date().toISOString()}
  const index=annotations.value.findIndex(x=>(x.event_id||x.id)===id)
  if(index<0)annotations.value.push(item);else annotations.value[index]=item
  if(participant.value)queueFileSave(item.origin==='llm'?'proposed':'new');else queueSave()
  cancelEdit()
}
function remove(){const origin=selectedItem.value?.origin;annotations.value=annotations.value.filter(x=>(x.event_id||x.id)!==selectedId.value);if(participant.value)queueFileSave(origin==='llm'?'proposed':'new');else queueSave();cancelEdit()}
async function request(method,payload){const response=await fetch('/api/video-understanding/draft',{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});if(!response.ok)throw Error((await response.json()).detail||`HTTP ${response.status}`);return response.json()}
async function participantRequest(method,path,payload){const response=await fetch(`/api/video-understanding/participant-events${path}`,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});if(!response.ok)throw Error((await response.json()).detail||`HTTP ${response.status}`);return response.json()}
async function loadFacts(){if(!participant.value)return;try{const response=await fetch('/api/video-understanding/facts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...identity.value,duration_s:duration.value})});if(!response.ok)throw Error((await response.json()).detail);factsDoc.value=(await response.json()).facts}catch(error){message.value=`Fact load failed: ${error.message}`;messageError.value=true}}
function editFact(item){factDraft.value={...item};factError.value='';factEditorOpen.value=true;seekTo(item.start_s);player.value?.pause()}
async function saveFact(status){
  if(!factsDoc.value||!factDraft.value)return
  if(status==='verified'&&factDraft.value.needs_reextract){factError.value='Re-run extraction for the changed event first.';return}
  const id=/^[a-z][a-z0-9_]{0,79}$/
  if(!id.test(factDraft.value.subject)||!id.test(factDraft.value.value)||(factDraft.value.object&&!id.test(factDraft.value.object))){factError.value='Use lowercase snake_case IDs.';return}
  if(!factSource.value?.description.toLocaleLowerCase().includes((factDraft.value.evidence_excerpt||'').toLocaleLowerCase())||!factDraft.value.evidence_excerpt?.trim()){factError.value='Use an exact excerpt from the event description.';return}
  const index=factsDoc.value.facts.findIndex(x=>x.fact_id===factDraft.value.fact_id)
  const old=factsDoc.value.facts[index]
  const dimensionByFacet={activity:'activity',interaction:'activity',object:'activity',place:'place',environment:'environment',acoustic:'environment',social:'social',semantic_topic:'semantic_content',temporal:'temporal'}
  factsDoc.value.facts[index]={...factDraft.value,object:factDraft.value.object||null,dimension:dimensionByFacet[factDraft.value.facet],status}
  try{
    const response=await fetch(`/api/video-understanding/facts/${participant.value}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...identity.value,duration_s:duration.value,facts:factsDoc.value})})
    if(!response.ok)throw Error((await response.json()).detail||`HTTP ${response.status}`)
    factsDoc.value.revision=(await response.json()).revision;factEditorOpen.value=false
  }catch(error){factsDoc.value.facts[index]=old;factError.value=error.message}
}
async function saveReviewTrack(kind){
  trackPending[kind]=true
  if(trackSaving[kind])return
  trackSaving[kind]=true
  while(trackPending[kind]){
    trackPending[kind]=false
    const doc=kind==='coverage'?coverageDoc.value:kind==='privacy_coverage'?privacyCoverageDoc.value:privacyDoc.value
    const snapshot=JSON.parse(JSON.stringify(doc))
    try{
      const response=await fetch(`/api/video-understanding/review-track/${participant.value}/${kind}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...identity.value,duration_s:duration.value,[kind]:snapshot})})
      if(!response.ok)throw Error((await response.json()).detail||`HTTP ${response.status}`)
      doc.revision=(await response.json()).revision;saveState.value='Saved in participant/events';failedKind.value=null;message.value='';messageError.value=false
    }catch(error){saveState.value='Failed to save';failedKind.value=kind;message.value=`Save failed: ${error.message}`;messageError.value=true;break}
  }
  trackSaving[kind]=false
}
function openTrack(kind){trackKind.value=kind;trackStart.value=startMarked.value?start.value:round(current.value);trackEnd.value=Math.min(duration.value,Math.max(trackStart.value+1,round(current.value+60)));trackFacets.value=[];trackModalities.value=['video'];transcriptVerified.value=false;trackError.value='';trackOpen.value=true}
function saveTrack(){
  if(!Number.isFinite(trackStart.value)||!Number.isFinite(trackEnd.value)||trackStart.value<0||trackEnd.value<=trackStart.value||trackEnd.value>duration.value){trackError.value='Choose a valid interval inside the video.';return}
  const base={id:`${trackKind.value==='coverage'?'C':'R'}-${crypto.randomUUID()}`,start_s:round(trackStart.value),end_s:round(trackEnd.value)}
  if(trackKind.value!=='privacy'){
    if(!trackModalities.value.length||!trackFacets.value.length){trackError.value='Choose inspected modalities and facets.';return}
    if(trackKind.value==='coverage'){
      if(trackFacets.value.includes('semantic_topic')&&!trackModalities.value.includes('audio')&&!(trackModalities.value.includes('transcript')&&transcriptVerified.value)){trackError.value='Topic coverage needs audio or a transcript checked against audio.';return}
      if(trackFacets.value.some(x=>['place','object','interaction'].includes(x))&&!trackModalities.value.includes('video')){trackError.value='Visual facets need video review.';return}
      coverageDoc.value.intervals.push({...base,reviewed_modalities:[...trackModalities.value],complete_facets:[...trackFacets.value],annotation_complete:trackComplete.value,transcript_verified:transcriptVerified.value})
    }else{
      if(trackFacets.value.some(x=>x!=='private_speech')&&!trackModalities.value.includes('video')){trackError.value='Visual privacy coverage needs video.';return}
      if(trackFacets.value.includes('private_speech')&&!trackModalities.value.includes('audio')){trackError.value='Private speech coverage needs audio.';return}
      privacyCoverageDoc.value.intervals.push({...base,reviewed_modalities:[...trackModalities.value],complete_categories:[...trackFacets.value],annotation_complete:trackComplete.value})
    }
  }else{
    if(privacyCategory.value==='private_speech'&&privacyModality.value==='video'){trackError.value='Private speech requires audio evidence.';return}
    privacyDoc.value.intervals.push({...base,category:privacyCategory.value,evidence_modality:privacyModality.value,region:privacyRegion.value.trim()||null})
  }
  saveReviewTrack(trackKind.value);trackOpen.value=false
}
function deleteTrack(kind,id){const doc=kind==='coverage'?coverageDoc.value:kind==='privacy_coverage'?privacyCoverageDoc.value:privacyDoc.value;doc.intervals=doc.intervals.filter(x=>x.id!==id);saveReviewTrack(kind)}
async function loadDraft(){
  const token=++loadToken;saveState.value='Loading events…'
  try{
    const result=await participantRequest('POST','',{...identity.value,duration_s:duration.value})
    if(token!==loadToken)return
    participant.value=result.participant;proposedDoc.value=result.proposed;newDoc.value=result.new;coverageDoc.value=result.coverage;privacyDoc.value=result.privacy;privacyCoverageDoc.value=result.privacy_coverage;await loadFacts()
    annotations.value=[...result.proposed.events,...result.new.events]
    saveState.value='Saved in participant/events'
    try{
      const old=await request('POST',identity.value)
      if(token!==loadToken)return
      const known=new Set(annotations.value.map(x=>x.event_id||x.id))
      const browserDraft=JSON.parse(localStorage.getItem(legacyKey.value)||'null')
      const oldEvents=[...(old.annotations||[]),...(browserDraft?.annotations||[])]
      const migrated=oldEvents.filter(x=>{const id=x.event_id||x.id;if(!id||known.has(id))return false;known.add(id);return true}).map(x=>{
        const interval={start_s:x.start_s,end_s:x.end_s}
        const modality=x.evidence_modality||'video'
        return {...x,event_id:x.event_id||x.id,origin:'human',status:'accepted',certainty:x.certainty||'supported',taxonomy_version:'1.0',
          evidence:(modality==='both'?['video','audio']:[modality]).map(part=>({modality:part,...interval}))}
      })
      if(migrated.length){annotations.value.push(...migrated);queueFileSave('new')}
    }catch{ /* Older browser drafts are optional. */ }
  }catch(error){
    if(token!==loadToken)return
    participant.value='';proposedDoc.value=null;newDoc.value=null;coverageDoc.value=null;privacyDoc.value=null;privacyCoverageDoc.value=null;factsDoc.value=null
    message.value=`Participant events unavailable: ${error.message}. Using local draft until the video is in participant/video.`;messageError.value=true
    try{const result=await request('POST',identity.value);if(token!==loadToken)return;revision.value=result.revision||0;const legacy=JSON.parse(localStorage.getItem(legacyKey.value)||'null');annotations.value=result.annotations?.length?result.annotations:legacy?.annotations||[];saveState.value='Local draft'}catch(loadError){saveState.value='Failed to save';message.value=loadError.message}
  }
}
function queueFileSave(kind){filePending[kind]=true;saveState.value='Saving…';if(!fileSaving[kind])flushFileSave(kind)}
async function flushFileSave(kind){
  fileSaving[kind]=true
  while(filePending[kind]){
    filePending[kind]=false
    const document=kind==='proposed'?proposedDoc.value:newDoc.value
    const payload={...document,events:annotations.value.filter(x=>(kind==='proposed')===(x.origin==='llm'))}
    try{
      const result=await participantRequest('PUT',`/${participant.value}/${kind}`,{...identity.value,duration_s:duration.value,[kind]:payload})
      document.revision=result.revision
      failedKind.value=null
      if(kind==='new')localStorage.removeItem(legacyKey.value)
      saveState.value=filePending[kind]?'Saving…':'Saved in participant/events';message.value='';messageError.value=false
    }catch(error){failedKind.value=kind;saveState.value='Failed to save';message.value=`Save failed: ${error.message}`;messageError.value=true;break}
  }
  fileSaving[kind]=false
}
function queueSave(){savePending=true;saveState.value='Saving…';if(!saving)flushSave()}
async function flushSave(){if(saving)return;saving=true;while(savePending){savePending=false;const key=identityKey.value;const payload={...identity.value,duration_s:duration.value,annotations:JSON.parse(JSON.stringify(annotations.value)),revision:revision.value};try{const result=await request('PUT',payload);if(key!==identityKey.value)break;revision.value=result.revision;localStorage.removeItem(legacyKey.value);saveState.value=savePending?'Saving…':'Saved locally';message.value='';messageError.value=false}catch(error){saveState.value='Failed to save';message.value=`Save failed: ${error.message}`;messageError.value=true;break}}saving=false}
function downloadJson(){const payload={schema_version:'1.0',task:'Video Understanding Annotation',video_name:annotationStore.video.name,duration_s:duration.value,annotations:annotations.value};const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));const link=document.createElement('a');link.href=url;link.download=`${(annotationStore.video.name||'video').replace(/\.[^.]+$/,'')}_understanding.json`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function pickJson(){
  const input=document.createElement('input');input.type='file';input.accept='.json,application/json'
  input.onchange=async()=>{
    if(!input.files?.[0])return
    try{
      const data=JSON.parse(await input.files[0].text())
      if(data.task!=='Video Understanding Annotation'||!Array.isArray(data.annotations))throw Error('Not a Video Understanding Annotation export')
      if(data.video_name&&annotationStore.video.name&&data.video_name!==annotationStore.video.name)throw Error('Annotations belong to a different video')
      if(participant.value){
        const merged=new Map(annotations.value.map(item=>[item.event_id||item.id,item]))
        let changedProposed=false,changedNew=false
        for(const imported of data.annotations){
          const id=imported.event_id||imported.id
          if(!id)continue
          const existing=merged.get(id)
          if(imported.origin==='llm'){
            if(!imported.proposal||!imported.source_refs?.length)continue
            if(existing?.proposal && JSON.stringify(existing.proposal)!==JSON.stringify(imported.proposal))continue
            changedProposed=true
          }else changedNew=true
          merged.set(id,{...imported,event_id:id,origin:imported.origin==='llm'?'llm':'human',taxonomy_version:'1.0'})
        }
        annotations.value=[...merged.values()]
        if(changedProposed)queueFileSave('proposed')
        if(changedNew)queueFileSave('new')
      }else{annotations.value=data.annotations;queueSave()}
      message.value='Annotations loaded';messageError.value=false
    }catch(error){message.value=error.message;messageError.value=true}
  }
  input.click()
}
function onShortcut(event){if(event.target.closest('input,textarea,[contenteditable="true"],.q-select'))return;const key=event.key.toLowerCase();if(key==='/' && !editorOpen.value){event.preventDefault();searchInput.value?.focus();return}if(key==='m' && !editorOpen.value){event.preventDefault();finishCut()}else if(editorOpen.value){if(key===' '){event.preventDefault();previewPlayer.value?.paused?previewCut():previewPlayer.value?.pause()}else if(key==='escape'){event.preventDefault();cancelEdit()}else if((event.ctrlKey||event.metaKey)&&key==='enter'){event.preventDefault();save()}return}else if(key===' '){event.preventDefault();player.value?.paused?player.value?.play():player.value?.pause()}else if(key==='arrowleft'||key==='arrowright'){event.preventDefault();seek((key==='arrowleft'?-1:1)*(event.shiftKey?10:2))}else if(key==='['){markStart()}else if(key==='j'||key==='k'){const list=filteredEvents.value;const i=selectedId.value?list.findIndex(item=>(item.event_id||item.id)===selectedId.value):-1;const item=list[clamp(i+(key==='k'?1:-1),0,list.length-1)];if(item)edit(item)}}
watch(identityKey,()=>{loadToken++;annotations.value=[];revision.value=0;duration.value=0;participant.value='';proposedDoc.value=null;newDoc.value=null;coverageDoc.value=null;privacyDoc.value=null;privacyCoverageDoc.value=null;factsDoc.value=null})
onMounted(()=>{duration.value=annotationStore.video.duration||0;window.addEventListener('keydown',onShortcut)})
onBeforeUnmount(()=>{loadToken++;window.removeEventListener('keydown',onShortcut)})
</script>

<style scoped>
.understanding{max-width:1100px;margin:auto}.player-wrap{position:relative;cursor:crosshair}.player{display:block;width:100%;max-height:60vh;pointer-events:none}.start-badge{position:absolute;top:12px;left:12px;background:#1976d2;color:white;padding:6px 10px;border-radius:4px;pointer-events:none}.timeline{border:1px solid #d9dee3;border-radius:8px;padding:16px}.slider-wrap{position:relative;padding-top:12px}.slider-events{position:absolute;left:8px;right:8px;top:0;height:16px;pointer-events:none}.slider-event{position:absolute;width:3px;height:16px;background:#bd842b}.slider-event.pending{background:#e07b13}.slider-event.rejected{background:#999}.slider-event.active{background:#1976d2}.overview-labels{display:flex;justify-content:space-between;font-size:12px;color:#68747f}.event-list{display:flex;gap:4px;overflow-x:auto;white-space:nowrap}.event-chip{flex-shrink:0}.cut-dialog{width:640px;max-width:95vw;max-height:90vh;overflow-y:auto}.preview-wrap{position:relative}.preview-player{display:block;width:100%;max-height:250px;pointer-events:none}.preview-caption{position:absolute;bottom:0;left:0;right:0;background:#0009;color:white;padding:4px 8px;font-size:12px}.proposal-source{background:#fff3e0;border-left:3px solid #e07b13;padding:8px}
.understanding{max-width:1600px}.workspace{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(350px,1fr);gap:20px;align-items:start}.media-pane{min-width:0}.review-panel{min-width:0;position:sticky;top:12px;background:#fff;border:1px solid #d9dee3;border-radius:8px;padding:16px}.review-heading{display:flex;align-items:center;justify-content:space-between;gap:10px}.filter-row{display:grid;grid-template-columns:1fr 1fr;gap:8px}.review-list{height:min(68vh,780px);border-top:1px solid #e5e9ee;border-bottom:1px solid #e5e9ee}.review-row{display:block;width:100%;padding:9px 11px;border:0;border-bottom:1px solid #e7ebee;background:white;text-align:left;cursor:pointer;min-height:70px}.review-row:hover,.review-row:focus-visible{background:#f2f7fb;outline:none}.review-row.selected{background:#e8f2ff}.row-main{display:flex;align-items:center;justify-content:space-between;gap:8px}.event-time{font-size:12px;font-weight:700;font-variant-numeric:tabular-nums}.status-pill{padding:2px 7px;border-radius:10px;font-size:11px;text-transform:capitalize;background:#e5f5ea;color:#21613c}.status-pill.pending{background:#fff0d6;color:#92500a}.status-pill.rejected{background:#ededed;color:#686868}.event-description{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px;margin-top:3px}.event-meta{display:block;color:#68747f;font-size:11px;margin-top:2px}.empty-list{padding:26px;text-align:center;color:#68747f}@media(max-width:1000px){.workspace{grid-template-columns:1fr}.review-panel{position:static}.review-list{height:420px}}
.track-row{display:flex;align-items:center;justify-content:space-between;gap:8px;border-top:1px solid #e5e9ee;padding:3px 0;font-size:12px}.fact-list{height:210px;border:1px solid #e5e9ee}
</style>
