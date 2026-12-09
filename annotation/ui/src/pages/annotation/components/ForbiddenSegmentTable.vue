<template>
  <q-card class="q-pa-md">
    <q-card-section>
      <div class="text-h6">Forbidden Video Segments</div>
      <p class="text-caption">Segments that are not allowed to be used</p>
      
      <q-table
        :rows="mainStore.forbiddenSegments"
        :columns="columns"
        row-key="id"
        flat
        bordered
        :pagination="pagination"
      >
        <template v-slot:body="props">
          <q-tr :props="props">
            <q-td key="index" :props="props">
              {{ props.rowIndex + 1 }}
            </q-td>
            <q-td key="start" :props="props">
              {{ utils.toFixed2(props.row.start_time) }}s
            </q-td>
            <q-td key="end" :props="props">
              {{ utils.toFixed2(props.row.end_time) }}s
            </q-td>
            <q-td key="reason" :props="props">
              <q-input v-if="mainStore.retestSession?.task === '2.2.1'" v-model="props.row.text" type="textarea" autogrow label="重填不适合打扰的理由 / Re-enter why interruption is inappropriate" />
              <span v-else>{{ props.row.text }}</span>
            </q-td>
            <q-td key="actions" :props="props">
              <template v-if="mainStore.retestSession?.task === '2.2.1'">
                <q-btn outline label="定位 / Locate" @click="locate(props.row)" />
                <RetestItemStatus :item="props.row" />
              </template>
              <q-btn-group v-else flat>
                <!-- 可选：添加编辑按钮 -->
                <q-btn
                  flat
                  color="primary"
                  icon="edit"
                  size="sm"
                  @click="handleEditSegment(props.row)"
                >
                  <q-tooltip>Edit this segment</q-tooltip>
                </q-btn>
                <q-btn
                  flat
                  color="negative"
                  icon="delete"
                  size="sm"
                  @click="handleDeleteSegment(props.row.id)"
                >
                  <q-tooltip>Delete this segment</q-tooltip>
                </q-btn>
              </q-btn-group>
            </q-td>
          </q-tr>
        </template>
        
        <template v-slot:no-data>
          <div class="full-width row flex-center text-grey q-gutter-sm">
            <span>No forbidden segments added yet</span>
          </div>
        </template>
      </q-table>
    </q-card-section>
  </q-card>
</template>

<script setup>
import RetestItemStatus from '~/components/RetestItemStatus.vue'
import { ref } from 'vue'
import utils from '~/libs/utils.js'
import { useMainStore } from '~/store/index.js'
import { useAnnotationStore } from '~/store/annotation.js'

const mainStore = useMainStore()
const annotationStore = useAnnotationStore()

const columns = [
  {
    name: 'index',
    label: '#',
    field: 'index',
    align: 'left',
    sortable: false
  },
  {
    name: 'start',
    label: 'Start Time',
    field: 'start_time',
    align: 'left',
    sortable: true
  },
  {
    name: 'end',
    label: 'End Time',
    field: 'end_time',
    align: 'left',
    sortable: true
  },
  {
    name: 'reason',
    label: 'Reason',
    field: 'text',
    align: 'left',
    sortable: false
  },
  {
    name: 'actions',
    label: 'Actions',
    field: 'actions',
    align: 'center',
    sortable: false
  }
]

function locate(row) {
  annotationStore.leftCurrentFrame = utils.time2index(row.start_time)
  annotationStore.rightCurrentFrame = utils.time2index(row.end_time)
}
const pagination = ref({
  rowsPerPage: 10
})

// 修改编辑功能
const handleEditSegment = (segment) => {
  if (mainStore.retestSession?.task === '2.2.1') return
  // 获取视频进度条当前的起止时间
  const currentStartTime = utils.index2time(annotationStore.leftCurrentFrame)
  const currentEndTime = utils.index2time(annotationStore.rightCurrentFrame)
  
  // 验证时间范围
  if (currentStartTime >= currentEndTime) {
    utils.notify('Invalid current time range: start time must be less than end time', 'negative')
    return
  }
  
  // 弹出编辑对话框，只编辑原因，但使用当前进度条的时间
  utils.prompt('Edit Forbidden Segment', 
    `Time range will be updated to: ${utils.toFixed2(currentStartTime)}s - ${utils.toFixed2(currentEndTime)}s\n\nPlease edit the reason:`, 
    segment.text)
    .onOk((newReason) => {
      if (!newReason || newReason.trim() === '') {
        utils.notify('Reason is required', 'negative')
        return
      }
      
      const index = mainStore.forbiddenSegments.findIndex(s => s.id === segment.id)
      if (index !== -1) {
        // 更新时间和理由
        mainStore.forbiddenSegments[index].start_time = currentStartTime
        mainStore.forbiddenSegments[index].end_time = currentEndTime
        mainStore.forbiddenSegments[index].text = newReason.trim()
        
        // 重新排序
        mainStore.forbiddenSegments.sort((a, b) => a.start_time - b.start_time)
        
        utils.notify(`Segment updated: ${utils.toFixed2(currentStartTime)}s - ${utils.toFixed2(currentEndTime)}s`, 'positive')
      }
    })
}

const handleDeleteSegment = (segmentId) => {
  if (mainStore.retestSession?.task === '2.2.1') return
  utils.confirm('Are you sure you want to delete this forbidden segment?').onOk(() => {
    const index = mainStore.forbiddenSegments.findIndex(segment => segment.id === segmentId)
    if (index !== -1) {
      mainStore.forbiddenSegments.splice(index, 1)
      utils.notify('Segment deleted successfully', 'positive')
    }
  })
}
</script>