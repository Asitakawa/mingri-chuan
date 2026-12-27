<script setup lang="ts">
const { input, result } = useMyoTool('text')
const count = computed(() => Array.from(input.value).length)
const lines = computed(() => input.value ? input.value.split(/\r?\n/) : [])
function transform(action: 'lines' | 'trim' | 'unique') {
  if (action === 'lines') {
    result.value = input.value.trim().split(/\s+/).join('\n')
    return
  }
  const cleaned = lines.value.map(line => line.trim()).filter(Boolean)
  result.value = (action === 'unique' ? [...new Set(cleaned)] : cleaned).join('\n')
}
</script>

<template>
  <MyoPage room="text">
    <MyoTool v-model="input" label="原文" placeholder="粘贴一段文字或一份清单" :result="result">
      <template #hint>{{ count }} 个字符 · {{ lines.length }} 行</template>
      <button class="btn primary" :disabled="!input.trim()" @click="transform('lines')">按空格拆行</button>
      <button class="btn ghost" :disabled="!input.trim()" @click="transform('trim')">去除空行</button>
      <button class="btn ghost" :disabled="!input.trim()" @click="transform('unique')">逐行去重</button>
    </MyoTool>
  </MyoPage>
</template>
