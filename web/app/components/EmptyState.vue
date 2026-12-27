<script setup lang="ts">
import { Wind, CloudOff } from '@lucide/vue'
defineProps<{ title: string; note?: string; failed?: boolean }>()
defineEmits<{ retry: [] }>()
</script>
<template>
  <div class="empty-state" role="status">
    <component :is="failed ? CloudOff : Wind" :size="35" :stroke-width="1.5" />
    <strong>{{ failed ? '暂时没有连上明日川' : title }}</strong>
    <p v-if="note && !failed">{{ note }}</p>
    <button v-if="failed" type="button" class="btn ghost" @click="$emit('retry')">再试一次</button>
    <slot v-else />
  </div>
</template>
