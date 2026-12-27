<script setup lang="ts">
import { GitCompareArrows, Check } from '@lucide/vue'
import type { Row } from '~/lib/workspace'

const props = defineProps<{ entryId: number; sourceId: string; dirty: boolean; busy: boolean }>()
const emit = defineEmits<{ saving: [value: boolean]; saved: [row: Row, message?: string] }>()
const { change } = useOwner()
const titles = { status: '观看状态', rating: '个人评分', review: '短评' } as const
const labels = { first: '首次比较', same: '两边一致', local: '本站已改', remote: '收藏已改', conflict: '双方均有修改' } as const
type Field = {
  key: keyof typeof titles; change: keyof typeof labels; known: boolean
  local: unknown; remote: unknown; base: unknown
}
type Preview = {
  fields: Field[]; version: string; previous: string; preview: string; private: boolean; source_time: string | null
  can_push: boolean; requires_private_push: boolean
}
const data = ref<Preview>()
const choices = ref<Partial<Record<Field['key'], 'local' | 'remote'>>>({})
const raw = ref('')
const mode = ref<'manual'|'online'>('manual')
const pushSelected = ref(false)
type ProgressPreview = {
  progress:number; total:number; local:number; base:number | null; preview:string; can_push:boolean
  can_pull:boolean; remote_private:boolean; change: keyof typeof labels
}
const progressData = ref<ProgressPreview>()
const problem = ref('')
const waiting = ref(false)
const mismatches = computed(() => data.value?.fields.filter(f => f.change !== 'same') ?? [])
const complete = computed(() => !!data.value && mismatches.value.every(f => choices.value[f.key]))
const adopting = computed(() => Object.values(choices.value).some(v => v === 'remote'))
const retaining = computed(() => Object.values(choices.value).some(v => v === 'local'))
const url = computed(() => '/api/owner/anime/' + props.entryId + (mode.value === 'online' ? '/sync' : '/compare'))
const progressUrl = computed(() => '/api/owner/anime/' + props.entryId + '/progress-sync')
const example = computed(() => JSON.stringify({subject_id: Number(props.sourceId), subject_type: 2, type: 3, rate: 8, comment: '这集的晚霞真好看。', private: true}, null, 2))
function reset() {
  data.value = undefined
  problem.value = ''
  choices.value = {}
  pushSelected.value = false
  progressData.value = undefined
}
watch([raw, mode, () => props.dirty, () => props.sourceId], reset, { flush:'sync' })
function label(key: Field['key'], value: unknown) {
  if (value == null || value === '') return '（空）'
  if (key === 'status') return animeStatuses[value as keyof typeof animeStatuses] || String(value)
  return String(value)
}
function when(value: string) {
  return new Date(value).toLocaleString('zh-CN', { timeZone:'Asia/Shanghai', hour12:false })
}
function readSnapshot() {
  const source: unknown = JSON.parse(raw.value)
  if (!source || Array.isArray(source) || typeof source !== 'object') throw new Error()
  // Forward only collection fields. Never forward arbitrary export metadata.
  const selected = ['subject_id','subject_type','type','rate','comment','private','updated_at']
  return Object.fromEntries(Object.entries(source).filter(([key]) => selected.includes(key)))
}
async function compare() {
  if (waiting.value || props.busy || props.dirty || (mode.value === 'manual' && !raw.value.trim())) return
  reset()
  let form: Record<string, unknown>
  try { form = mode.value === 'online' ? {} : { snapshot: readSnapshot() } }
  catch { problem.value = '请粘贴一条完整的 JSON 收藏记录。'; return }
  waiting.value = true
  const submitted = raw.value
  const endpoint = url.value
  try {
    const result = await change<Preview>(endpoint, 'POST', form)
    if (!props.dirty && submitted === raw.value && endpoint === url.value) data.value = result
  } catch (err) { problem.value = messageFrom(err) }
  finally { waiting.value = false }
}
async function apply() {
  if (!data.value || !complete.value || waiting.value || props.busy || props.dirty) return
  const { version, previous, preview } = data.value
  const push = mode.value === 'online' && data.value.can_push && pushSelected.value && retaining.value
  if (push && !window.confirm('将选为“保留本站”的字段写回 Bangumi？' +
      (data.value.requires_private_push ? '\n此作品的 Bangumi 收藏会一并设为私密。' : ''))) return
  emit('saving', true)
  try {
    const result = await change<{entry: Row; pushed?: string[]}>(url.value, 'POST', {
      ...(mode.value === 'manual' ? { snapshot: readSnapshot() } : { push }),
      action: 'apply', version, previous, preview, choices: choices.value
    })
    emit('saved', result.entry, result.pushed?.length ? '本站选择已保存，Bangumi 写回已确认。' : undefined)
  } catch (err) {
    reset()
    problem.value = messageFrom(err, '保存未完成，请重新比较。')
  } finally { emit('saving', false) }
}
async function compareProgress() {
  if (waiting.value || props.busy || props.dirty) return
  reset()
  waiting.value = true
  try {
    const result = await change<ProgressPreview>(progressUrl.value, 'POST', {})
    if (!props.dirty) progressData.value = result
  }
  catch (err) { problem.value = messageFrom(err, '暂时无法读取 Bangumi 章节进度。') }
  finally { waiting.value = false }
}
async function applyProgress(choice: 'pull'|'push') {
  const snapshot = progressData.value
  if (!snapshot || waiting.value || props.busy || props.dirty) return
  if (choice === 'push') {
    if (!snapshot.can_push || !window.confirm(`将 Bangumi 的正片进度从 ${snapshot.progress} 集改为 ${snapshot.local} 集？`)) return
  } else if (!snapshot.can_pull) return
  waiting.value = true
  emit('saving', true)
  try {
    const result = await change<{entry: Row}>(progressUrl.value, 'POST', {
      action:'apply', choice, preview:snapshot.preview
    })
    emit('saved', result.entry, choice === 'push' ? 'Bangumi 观看进度已写回并核对。' : 'Bangumi 观看进度已保存到本站。')
  } catch (err) {
    reset()
    problem.value = messageFrom(err, '观看进度同步未完成，请重新读取。')
  } finally {
    waiting.value = false
    emit('saving', false)
  }
}
</script>

<template>
  <details class="compare">
    <summary><GitCompareArrows :size="16" /> 比较 Bangumi 收藏</summary>
    <p v-if="dirty" class="muted">请先保存或撤销编辑，再比较这部作品的收藏。</p>
    <template v-else>
      <div class="chips" role="group" aria-label="收藏数据来源">
        <button type="button" :disabled="waiting" :aria-pressed="mode === 'manual'" @click="mode = 'manual'">粘贴导出记录</button>
        <button type="button" :disabled="waiting" :aria-pressed="mode === 'online'" @click="mode = 'online'">读取我的收藏</button>
      </div>
      <p v-if="mode === 'online'" class="muted">使用服务器配置的 Bangumi 账号读取本作品的收藏。同步范围为状态、评分和短评。</p>
      <p v-else class="muted">仅在本站比较编号 {{ sourceId }} 的收藏，不修改观看集数。请勿粘贴账号凭证。</p>
      <details v-if="mode === 'manual'" class="example">
        <summary>查看单条收藏示例</summary>
        <pre>{{ example }}</pre>
        <p>可省略评分和短评。评分为 0 或短评为空时，采用该值会清空对应字段。</p>
      </details>
      <label v-if="mode === 'manual'" class="field">收藏记录 JSON
        <textarea v-model="raw" rows="4" maxlength="65536" autocomplete="off" spellcheck="false" placeholder="粘贴一条动画收藏记录" :disabled="waiting" />
      </label>
      <div class="actions">
        <button type="button" class="btn ghost" :disabled="waiting || (mode === 'manual' && !raw.trim())" @click="compare">
          {{ waiting ? '读取中…' : mode === 'online' ? '联网比较' : '比较差异' }}
        </button>
        <button v-if="mode === 'manual' && raw" type="button" class="more" :disabled="waiting" @click="raw = ''">清空输入</button>
      </div>
      <section v-if="data" aria-label="收藏差异">
        <p class="muted" role="status">{{ mismatches.length ? '有 ' + mismatches.length + ' 项差异，请逐项选择。' : '两边已一致，可以记录本次比较。' }}</p>
        <p v-if="data.source_time" class="muted">收藏更新时间 {{ when(data.source_time) }}（北京时间）</p>
        <p v-if="data.previous" class="muted">上次比较 {{ when(data.previous) }}（北京时间）</p>
        <fieldset v-for="item in data.fields" :key="item.key" class="choice">
          <legend>{{ titles[item.key] }} · <strong :class="{ conflict: item.change === 'conflict' }">{{ labels[item.change] }}</strong></legend>
          <p v-if="item.known" class="base">上次一致时为 {{ label(item.key, item.base) }}</p>
          <p v-if="item.change === 'same'">{{ label(item.key, item.local) }}</p>
          <div v-else class="options">
            <label v-for="side in (['local','remote'] as const)" :key="side">
              <input v-model="choices[item.key]" type="radio" :name="'keep-' + item.key" :value="side"
                     :aria-label="titles[item.key] + (side === 'local' ? '保留本站' : '采用收藏')" />
              <span>{{ side === 'local' ? '保留本站' : '采用收藏' }}<b>{{ label(item.key, item[side]) }}</b></span>
            </label>
          </div>
        </fieldset>
        <p v-if="data.private" class="privacy" role="status">{{ adopting ? '保存后整部作品会转为仅自己可见。' : '这条收藏是私密的。采用其中任一差异时，整部作品将转为仅自己可见。' }}</p>
        <label v-if="mode === 'online' && data.can_push && retaining" class="check">
          <input v-model="pushSelected" type="checkbox" />将选为「保留本站」的字段写回 Bangumi
        </label>
        <p v-if="pushSelected && retaining && data.requires_private_push" class="privacy">写回时，Bangumi 上的这部作品会设为私密。</p>
        <button class="btn primary" type="button" :disabled="!complete || busy" @click="apply">
          <Check :size="16" />{{ pushSelected && retaining ? '保存并写回 Bangumi' : adopting ? '保存选择到本站' : '确认并记录比较' }}
        </button>
      </section>
      <section v-if="mode === 'online'" class="progress-sync" aria-label="观看进度同步">
        <h3>观看进度</h3>
        <p class="muted">Bangumi 会按正片章节逐集计算已看集数，特别篇不会混入本站进度。</p>
        <button type="button" class="btn ghost" :disabled="waiting || props.dirty" @click="compareProgress">读取 Bangumi 进度</button>
        <template v-if="progressData">
          <p class="muted" role="status">{{ labels[progressData.change] }}。Bangumi {{ progressData.progress }} / {{ progressData.total }}，本站 {{ progressData.local }} 集。</p>
          <p v-if="progressData.base !== null" class="muted">上次一致时为 {{ progressData.base }} 集。</p>
          <p v-if="progressData.remote_private && progressData.change !== 'same'" class="privacy">采用 Bangumi 进度会把本站作品设为私密。</p>
          <p v-if="!progressData.can_pull" class="privacy">Bangumi 进度超过了本站总集数。</p>
          <div v-if="progressData.change !== 'same'" class="actions">
            <button type="button" class="btn primary" :disabled="waiting || !progressData.can_pull" @click="applyProgress('pull')">采用 Bangumi 进度</button>
            <button v-if="progressData.can_push" type="button" class="btn ghost" :disabled="waiting" @click="applyProgress('push')">把本站进度写回</button>
          </div>
        </template>
      </section>
      <p v-if="problem" class="problem" role="alert">{{ problem }}</p>
    </template>
  </details>
</template>

<style scoped>
.compare { margin-top: 26px; background: #f3f8ff; padding: 16px; border: 1px solid var(--edge); border-radius: 14px; }
summary { color: #25569b; font-weight: 600; }
summary svg { vertical-align: middle; }
.chips { margin-top: 12px; }
.compare :is(p, .field, .actions, .example, section, .btn.primary) { margin-top: 12px; }
.example { font-size: 14px; color: var(--copy); }
pre, .choice b, .choice p { white-space: pre-wrap; overflow-wrap: anywhere; }
pre { padding: 12px; background: white; border-radius: 12px; }
.choice { min-width: 0; margin: 14px 0 0; border: 1px solid var(--edge); padding: 12px; background: white; border-radius: 13px; font-size: 14px; }
.choice p { margin: 0 0 8px; }
.base { color: var(--muted); }
.options { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 8px; }
.options label { display: flex; align-items: start; gap: 9px; border-radius: 10px; padding: 12px; color: var(--copy); background: #f5f9ff; cursor: pointer; }
.options label:has(:checked) { box-shadow: inset 0 0 0 2px var(--blue); }
.options input { flex: none; width: 18px; height: 18px; margin: 3px 0 0; accent-color: var(--blue); }
.options b { display: block; color: var(--ink); }
.privacy, .conflict { font-size: 14px; color: #93450d; }
.progress-sync { margin-top:20px; padding-top:14px; border-top:1px dashed var(--edge); }
.progress-sync h3 { font-size:16px; }
.progress-sync .btn { margin-top:9px; }
@media(max-width:620px) { .options { grid-template-columns: minmax(0,1fr); } }
</style>
