<template>
  <q-card flat class="q-pa-md" v-if="session">
    <q-select outlined v-model="selectedId" :options="options" emit-value map-options label="选择原记忆条目 / Select original memory item" @update:model-value="locate" />
    <div v-if="item" class="q-mt-md">
      <div class="row items-center q-gutter-sm"><div>{{ kindNames[item.kind] }} · {{ item.start_time }}–{{ item.end_time }} s（固定 / Fixed）</div><q-btn outline label="定位视频 / Locate in video" @click="locate" :disable="!annotation.video.frames" /></div>
      <RetestItemStatus :item="item" />
      <div class="row q-col-gutter-md">
        <q-input class="col-12" outlined v-model="item.label" label="Label / 名称" />
        <q-input v-if="['short_term_memory','events'].includes(item.kind)" class="col-12" outlined type="textarea" v-model="item.event_context" label="Event Context / 事件背景" />
        <q-input v-if="item.kind==='audio_info'" class="col-12" outlined type="textarea" v-model="item.info_context" label="Info Context / 信息背景" />
        <q-input class="col-12" outlined type="textarea" v-model="item.memory_reason" label="Memory Reason / 记忆原因" />
        <q-select class="col-12 col-md-6" outlined multiple v-model="item.memory_type" :options="memoryTypes" emit-value map-options label="Memory Type / 记忆类型" />
        <q-input v-if="item.memory_type.includes('custom')" class="col-12 col-md-6" outlined v-model="item.custom_memory_type" label="Custom Memory Type / 自定义类型" />
        <q-select class="col-12 col-md-6" outlined clearable v-model="item.importance_score" :options="[1,2,3,4,5]" label="Importance / 重要性（1–5）" />
        <template v-if="item.kind==='short_term_memory'">
          <q-select class="col-12 col-md-6" outlined clearable v-model="item.audio_flag" :options="[{label:'0 — No / 否',value:0},{label:'1 — Yes / 是',value:1}]" emit-value map-options label="Audio Flag / 音频标记" />
          <div class="col-12">Usage Time / 使用时间：{{ item.usage_time.start_time ?? '未提供 / Not provided' }}–{{ item.usage_time.end_time ?? '未提供 / Not provided' }} s（原区间 / Original interval）</div>
          <q-input v-if="item.object" class="col-12" outlined v-model="item.object.role" label="Object Role / 对象角色" />
        </template>
      </div>
    </div>
  </q-card>
</template>
<script setup>
import { computed, ref, watch } from 'vue'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'
import utils from '~/libs/utils.js'
import RetestItemStatus from '~/components/RetestItemStatus.vue'
const main=useMainStore(), annotation=useAnnotationStore()
const session=computed(()=>main.retestSession)
const selectedId=ref(null)
const kindNames={short_term_memory:'Short-term / 短期记忆',events:'Long-term / Events / 长期事件',audio_info:'Long-term / Audio / 长期音频信息',objects:'Long-term / Objects / 长期对象'}
const options=computed(()=>(session.value?.items || []).map(r=>({label:`${kindNames[r.kind]} · ${r.start_time}–${r.end_time}s · ${r.source_item_id}`,value:r.id})))
const item=computed(()=>session.value?.items.find(r=>r.id===selectedId.value))
watch(session,()=>{selectedId.value=session.value?.items[0]?.id ?? null},{immediate:true})
function locate(){if(!item.value || !annotation.video.frames)return;annotation.leftCurrentFrame=utils.time2index(item.value.start_time);annotation.rightCurrentFrame=utils.time2index(item.value.end_time)}
const memoryTypes=[
 {label:'Task Reminder / 任务提醒',value:'task_reminder'}, {label:'Harvest / 收获',value:'harvest'}, {label:'Knowledge / 知识',value:'knowledge'},
 {label:'Possibly Useful Info / 可能有用的信息',value:'possibly_useful_info'}, {label:'Permanent Precious Memory / 永久珍贵记忆',value:'permanent_precious_memory'}, {label:'Custom / 自定义',value:'custom'}
]
</script>
