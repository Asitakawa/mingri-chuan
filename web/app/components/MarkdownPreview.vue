<script setup lang="ts">
import { Eye, RefreshCw } from '@lucide/vue'

const props = defineProps<{ itemId?: number; body: string; disabled?: boolean }>()
const { change } = useOwner()
const blocks = ref<Article['blocks']>([])
const error = ref('')
const pending = ref(false)
watch(() => props.body, () => { blocks.value = []; error.value = '' })
function onToggle(event: Event) {
  if ((event.target as HTMLDetailsElement).open && !blocks.value.length) void preview()
}
async function preview() {
  if (pending.value || props.disabled || !props.body.trim()) return
  pending.value = true
  error.value = ''
  try {
    const submitted = props.body
    const result = await change<Pick<Article, 'blocks'>>('/api/owner/content/preview', 'POST', {
      body: submitted, ...(props.itemId ? { item_id: props.itemId } : {})
    })
    if (props.body === submitted) blocks.value = result.blocks
  } catch (err) { error.value = messageFrom(err, '预览失败，请检查正文后重试。') }
  finally { pending.value = false }
}
</script>
<template>
  <details class="markdown-preview" @toggle="onToggle">
    <summary><Eye :size="16" />正文预览</summary>
    <p class="muted">{{ body.trim() ? '由本站按阅读页格式渲染，不会保存或发布。修改正文后可刷新预览。' : '写一点正文再预览吧。' }}</p>
    <button type="button" class="btn ghost" :disabled="disabled || pending || !body.trim()" @click="preview">
      <RefreshCw :size="16" />{{ pending ? '渲染中…' : '刷新预览' }}
    </button>
    <div v-if="blocks.length" class="prose preview-output" role="region" aria-label="正文效果">
      <StoryBlocks :blocks="blocks" />
    </div>
    <p v-if="error" class="problem" role="alert">{{ error }}</p>
  </details>
</template>
<style scoped>
.markdown-preview { padding: 12px 16px; border: 1px dashed #b6cee7; border-radius: 14px; }
summary { color: var(--blue-dark); font-size: 14px; }
.markdown-preview .btn { margin-top: 8px; }
.preview-output { margin-top: 16px; padding: 15px; border-top: 1px solid var(--edge); background: white; }
.preview-output :deep(img) { max-height: 40vh; margin: 18px auto; border-radius: 10px; }
</style>
