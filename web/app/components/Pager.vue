<script setup lang="ts">
import { ChevronLeft, ChevronRight } from '@lucide/vue'
const props = defineProps<{ total: number; size: number }>()
const page = defineModel<number>({ required: true })
const pages = computed(() => Math.ceil(props.total / props.size))
</script>
<template>
  <nav v-if="pages > 1" class="pager" aria-label="分页">
    <button class="btn ghost" :disabled="page === 1" @click="page--"><ChevronLeft :size="16" />上一页</button>
    <span>{{ page }} / {{ pages }}</span>
    <button class="btn ghost" :disabled="page >= pages" @click="page++">下一页<ChevronRight :size="16" /></button>
  </nav>
</template>
