<script setup lang="ts">
import { Shuffle } from '@lucide/vue'
const { input, result } = useMyoTool('draw', '散步\n看一集动画\n整理照片\n泡杯茶')
const items = computed(() => input.value.split(/\r?\n/).map(item => item.trim()).filter(Boolean))
function draw() {
  if (!items.value.length) return
  result.value = items.value[Math.floor(Math.random() * items.value.length)]!
}
</script>

<template>
  <MyoPage room="draw">
    <MyoTool v-model="input" label="候选项，每行一项" placeholder="每行写一个选项" :result="result" draw>
      <template #hint>共 {{ items.length }} 个选项</template>
      <button class="btn primary" :disabled="!items.length" @click="draw">
        <Shuffle :size="16" aria-hidden="true" />抽一个
      </button>
    </MyoTool>
  </MyoPage>
</template>
