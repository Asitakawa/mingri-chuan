<script setup lang="ts">
const { input, result } = useMyoTool('json')
const error = ref('')
watch(input, () => { error.value = '' })
function format(minify: boolean) {
  try {
    result.value = JSON.stringify(JSON.parse(input.value), null, minify ? 0 : 2)
    error.value = ''
  } catch {
    result.value = ''
    error.value = '这段 JSON 格式不正确，请检查括号、引号和逗号。'
  }
}
</script>

<template>
  <MyoPage room="json">
    <MyoTool v-model="input" label="JSON 文本" placeholder='{ "hello": "明日川" }' :result="result" :error="error" code>
      <template #hint>长整数请用引号包裹，以免丢失精度。</template>
      <button class="btn primary" :disabled="!input.trim()" @click="format(false)">格式化</button>
      <button class="btn ghost" :disabled="!input.trim()" @click="format(true)">压缩</button>
    </MyoTool>
  </MyoPage>
</template>
