<script setup lang="ts">
import { Copy, Dices, FileText, ShieldCheck } from '@lucide/vue'

const props = defineProps<{
  label: string
  placeholder: string
  result: string
  error?: string
  code?: boolean
  draw?: boolean
}>()
const input = defineModel<string>({ required: true })
const output = ref<HTMLElement>()
const feedback = ref('')
const copying = ref(false)
watch([input, () => props.result], () => { feedback.value = '' })

async function copy() {
  const value = props.result
  if (!value || copying.value) return
  copying.value = true
  try {
    await navigator.clipboard.writeText(value)
    if (props.result === value) feedback.value = '已复制'
  } catch {
    // LAN previews are often HTTP. Keep the result selectable without clipboard permissions.
    if (props.result !== value || !output.value) return
    const selection = window.getSelection()
    selection?.selectAllChildren(output.value)
    feedback.value = selection?.toString()
      ? '已选中结果，请用系统的复制功能。'
      : '浏览器未开放剪贴板权限，请选中结果后复制。'
  } finally {
    copying.value = false
  }
}
</script>

<template>
  <div class="workspace" :class="{ code }">
    <div class="editor">
      <div class="line">
        <label for="myo-input">{{ label }}</label>
        <button class="more" type="button" :disabled="!input" @click="input = ''">清空</button>
      </div>
      <textarea id="myo-input" v-model="input" rows="9" :maxlength="draw ? 10000 : 120000"
                :placeholder="placeholder" autocomplete="off" autocapitalize="off" spellcheck="false"
                :aria-invalid="!!error" :aria-describedby="error ? 'myo-error' : 'myo-hint'" />
      <p v-if="error" id="myo-error" class="problem hint" role="alert">{{ error }}</p>
      <p v-else id="myo-hint" class="muted hint"><slot name="hint" /></p>
      <div class="actions"><slot /></div>
    </div>
    <div class="result">
      <div class="line">
        <h2>{{ draw ? '抽签结果' : '处理结果' }}</h2>
        <button class="more" type="button" :disabled="!result || copying" @click="copy">
          <Copy :size="15" aria-hidden="true" />复制结果
        </button>
      </div>
      <div class="sheet">
        <pre v-if="result" ref="output" :class="{ drawn: draw }" tabindex="0">{{ result }}</pre>
        <div v-else class="empty">
          <component :is="draw ? Dices : FileText" :size="32" :stroke-width="1.5" aria-hidden="true" />
          <p>{{ draw ? '点一下「抽一个」，看看抽到了什么。' : '处理后的内容会显示在这里。' }}</p>
        </div>
      </div>
      <p role="status" class="copy-notice" :class="feedback === '已复制' ? 'feedback' : 'muted'">
        {{ feedback }}
        <span v-if="result && !feedback" class="sr-only">{{ draw ? '抽到了' + result : '处理完成，可以复制结果。' }}</span>
      </p>
    </div>
  </div>
  <p class="privacy muted"><ShieldCheck :size="16" aria-hidden="true" />内容只在当前标签页处理，刷新后清空。</p>
</template>

<style scoped>
.workspace { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 28px; }
.line { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; }
.line h2, .line label { font-size: 16px; font-weight: 650; }
.line button { min-width: 44px; }
.line button:disabled { color: var(--muted); opacity: 1; text-decoration: none; }
textarea, .sheet { width: 100%; height: clamp(220px,30vh,360px); border-radius: 14px; }
textarea { background: #fcfdff; font-size: 16px; padding: 15px; }
textarea[aria-invalid=true] { border-color: #aa2d43; }
.sheet { background: color-mix(in srgb,var(--soft) 48%,white); }
pre { font: inherit; margin: 0; height: 100%; padding: 16px; overflow: auto; white-space: pre-wrap; border-radius: inherit; }
.code textarea, .code pre { font-family: Consolas,monospace; }
.empty, .drawn { height: 100%; display: grid; align-content: safe center; justify-items: center; text-align: center; padding: 16px; }
.empty { gap: 10px; color: var(--copy); font-size: 14px; }
.empty svg { color: var(--tone); }
.drawn { color: #93401c; font-size: 24px; font-weight: 700; }
.hint { margin-top: 9px; }
.copy-notice:not(:empty) { margin-top: 9px; }
.actions { gap: 8px; margin-top: 16px; }
.privacy { display: flex; gap: 6px; align-items: center; margin-top: 22px; font-size: 13px; }
@media(max-width:820px) {
  .workspace { grid-template-columns: minmax(0,1fr); gap: 14px; }
  textarea { height: 185px; }
  .sheet { height: auto; }
  pre { height: auto; max-height: 340px; }
  .empty, .drawn { min-height: 110px; height: auto; }
  .privacy { margin-top: 18px; }
}
@media(max-width:480px) { .actions :deep(.btn) { padding-inline: 10px; } }
</style>
