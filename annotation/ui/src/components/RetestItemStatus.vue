<template>
  <div class="q-pa-sm" @click.stop>
    <div class="text-caption">来源 ID / Source ID: {{ item.source_item_id }}</div>
    <q-select dense outlined v-model="item.retest_status" :options="options" emit-value map-options label="本轮状态 / Retest status" />
    <div v-if="missingFields.length" class="text-caption text-orange-9 q-mt-xs">
      待完成 / Missing: {{ missingFields.map(field => fieldLabels[field] || field).join('、') }}
    </div>
    <q-input dense v-model="item.retest_note" label="备注 / Notes (optional)" />
  </div>
</template>
<script setup>
import { computed } from 'vue'
const props = defineProps({ item: { type: Object, required: true }, missingFields: { type: Array, default: () => [] } })
const fieldLabels = { question: '问题内容 / Question', expected_response: 'expected response', bbox: '目标框 / Bounding box' }
const options = computed(() => [
  {label:'待填写 / Pending',value:''}, {label:'已完成 / Completed',value:'annotated',disable: props.missingFields.length > 0},
  {label:'记不清 / Cannot remember',value:'cannot_remember'}, {label:'无法判断 / Cannot judge',value:'unable_to_judge'}
])
</script>
