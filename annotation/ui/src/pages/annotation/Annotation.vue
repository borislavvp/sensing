<template>
  <AnnotationSkeleton v-if="!annotationStore.hasVideo" />
  <div v-else>
    <Task1_1 v-if="mainStore.selectedTask === 'Task 1.1 moment prediction'" />
    <Task1_2 v-else-if="mainStore.selectedTask === 'Task 1.2 emotion'" />
    <Task2_1 v-else-if="mainStore.selectedTask === 'Task 2.1 VQA'" />
    <Task2_2_1 v-else-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.1'" />
    <Task2_2_2 v-else-if="mainStore.selectedTask === 'Task 2.2 request recommendation' && mainStore.selectedTask22SubTask === '2.2.2'" />
    <Task3_1 v-else-if="mainStore.selectedTask === 'Task 3.1 memory annotation'" />
    <Task3_2 v-else-if="mainStore.selectedTask === 'Task 3.2 memory agent'" />
    <TaskVideoUnderstanding v-else-if="mainStore.selectedTask === 'Video Understanding Annotation'" />
  </div>
</template>

<script setup>
import { useAnnotationStore } from '~/store/annotation.js'
import { useMainStore } from '~/store/index.js'

import AnnotationSkeleton from './components/AnnotationSkeleton.vue'
import Task1_1 from './tasks/Task1_1.vue'
import Task1_2 from './tasks/Task1_2.vue'
import Task2_1 from './tasks/Task2_1.vue'
import Task2_2_1 from './tasks/Task2_2_1.vue'
import Task2_2_2 from './tasks/Task2_2_2.vue'
import Task3_1 from './tasks/Task3_1.vue'
import Task3_2 from './tasks/Task3_2.vue'
import TaskVideoUnderstanding from './tasks/TaskVideoUnderstanding.vue'

const annotationStore = useAnnotationStore()
const mainStore = useMainStore()
</script>
