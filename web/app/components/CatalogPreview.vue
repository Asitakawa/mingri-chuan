<script setup lang="ts">
import { Search, ExternalLink } from '@lucide/vue'
import type { Row } from '~/lib/workspace'

const props = defineProps<{ service: 'anime' | 'characters' }>()
const record = defineModel<Row>({ required:true })
type Candidate = {url:string; title:string; source_page:string; preview?:string}
type CatalogRow = Row & { images?: Candidate[] }
const emit = defineEmits<{ imageSource: [image:Candidate, mode:'link'|'copy'] }>()
const { change } = useOwner()
const isAnime = computed(() => props.service === 'anime')
const provider = computed(() => isAnime.value ? 'Bangumi' : '萌娘百科')
const lookup = ref(String(isAnime.value ? record.value.source_id || record.value.title || '' : record.value.name || ''))
const numericTitle = ref(false)
const numeric = computed(() => /^[0-9]+$/.test(lookup.value.trim()))
const result = ref<CatalogRow>()
const matches = ref<CatalogRow[]>([])
const pending = ref(false)
const copyImage = ref(false)
const problem = ref('')
const fields = computed(() => isAnime.value
  ? [['title','作品名'],['source_id','条目编号'],['season','季度'],['weekday','首播星期（仅供参考）'],['total_episodes','总集数'],['source_url','来源链接'],['cover_url','封面']]
  : [['name','角色名'],['source_url','来源链接'],['source_summary','词条摘要']])
const included = ref<string[]>([])
const success = ref(false)
function clearPreview() {
  result.value = undefined
  matches.value = []
  problem.value = ''
  success.value = false
}
watch([lookup, numericTitle], clearPreview)
watch(numeric, value => { if (!value) numericTitle.value = false })
async function preview() {
  if (!lookup.value.trim() || pending.value) return
  pending.value = true
  clearPreview()
  try {
    const query = lookup.value.trim()
    const search = isAnime.value && (!numeric.value || numericTitle.value)
    const row = await change<CatalogRow | { results: CatalogRow[] }>('/api/owner/' + props.service + '/lookup', 'POST',
      { title: query, mode: search ? 'search' : 'exact' })
    if ('results' in row && Array.isArray(row.results)) {
      matches.value = row.results
      if (!row.results.length) problem.value = '没有匹配的动画。可以换个作品名，或输入准确编号。'
      return
    }
    if ('results' in row) return
    if (!isAnime.value) row.name = String(row.title)
    fill(row)
  } catch (err) { problem.value = messageFrom(err, '查不到对应的条目，可以手动填写。') }
  finally { pending.value = false }
}
function fill(row: CatalogRow) {
  result.value = row
  included.value = fields.value.map(f=>f[0]!).filter(k=>row[k] && !record.value[k] && !['source_summary','weekday'].includes(k))
}
async function choose(row: CatalogRow) {
  fill(row)
  if (!row.dataset || !row.source_id || pending.value) return
  pending.value = true
  try {
    const exact = await change<CatalogRow>('/api/owner/anime/lookup', 'POST', { title:String(row.source_id), mode:'exact' })
    if (result.value?.source_id === row.source_id) fill(exact)
  } catch { /* Names and IDs are still usable when remote covers are unavailable. */ }
  finally { pending.value = false }
}
function applyFields() {
  if (!result.value) return
  if (included.value.some(k=>record.value[k] && record.value[k] !== result.value![k])
      && !window.confirm('部分已勾选的字段有自己的内容，确定替换这些字段吗？')) return
  for (const key of included.value) if (result.value[key]) record.value[key] = result.value[key]!
  if (included.value.includes('source_url') && result.value.source_key) record.value.source_key = result.value.source_key
  clearPreview()
  success.value = true
}
</script>
<template>
  <details class="catalog">
    <summary>{{ provider }} 资料预览</summary>
    <div class="search-row">
      <label class="field">{{ isAnime ? '作品名、Bangumi 编号或条目链接' : '萌娘百科完整词条名' }}
        <input v-model="lookup" :disabled="pending" :placeholder="isAnime ? '例如 CLANNAD 或 Bangumi 条目链接' : '例如 小栗帽'" maxlength="250" @keydown.enter.prevent="!$event.isComposing && preview()" />
      </label>
      <button type="button" class="btn ghost" :disabled="pending || !lookup.trim()" @click="preview">
        <Search :size="16" />{{ pending ? '查询中…' : '查询资料' }}
      </button>
    </div>
    <label v-if="isAnime && numeric" class="check"><input v-model="numericTitle" :disabled="pending" type="checkbox" />将数字作为作品名搜索</label>
    <p class="muted">只发送上方{{ isAnime ? '编号或作品名' : '词条名' }}给 {{ provider }}。勾选需要的字段填入表单，保存后才生效。</p>
    <p v-if="problem" role="alert" class="problem">{{ problem }}</p>
    <template v-if="result">
      <a :href="String(result.source_url)" target="_blank" rel="noopener noreferrer" class="more">
        {{ result.title }} · {{ provider }} <ExternalLink :size="15" />
      </a>
      <p v-if="result.revision" class="muted">修订号 {{ result.revision }}。摘要默认不勾选，公开使用前请核对词条授权和署名要求。</p>
      <p v-if="result.dataset" class="muted">条目信息来自 bangumi-data。{{ pending ? '正在查找封面…' : '' }}</p>
      <div v-for="field in fields" :key="field[0]">
        <label v-if="result[field[0]!]" class="check">
          <input v-model="included" type="checkbox" :value="field[0]" />
          <span>
            <strong>{{ field[1] }}</strong>
            {{ field[0] === 'weekday' ? '周' + '一二三四五六日'[Number(result.weekday)-1] : field[0] === 'cover_url' ? result.cover_source : result[field[0]!] }}
            <small v-if="record[field[0]!]">（已有值）</small>
          </span>
        </label>
      </div>
      <img v-if="result.cover_url" class="catalog-cover" :src="String(result.cover_url)" width="72" height="98" alt="封面预览"
           referrerpolicy="no-referrer" @error="($event.currentTarget as HTMLImageElement).hidden = true" :key="String(result.cover_url)" />
      <button type="button" class="btn primary" :disabled="pending || !included.length" @click="applyFields">填入勾选字段</button>
      <button v-if="matches.length" class="btn ghost" type="button" :disabled="pending" @click="result = undefined">重选作品</button>
      <div v-if="!isAnime && Array.isArray(result.images) && result.images.length" class="image-choices">
        <p class="muted">词条图片。请查看文件页的使用条款。</p>
        <label class="check copy-option"><input v-model="copyImage" type="checkbox" />保存 WebP 副本（默认只存网址）</label>
        <button v-for="(image, index) in result.images" :key="image.url" type="button" class="image-choice"
                :title="image.title" :aria-label="'加入图片库 ' + image.title" @click="emit('imageSource', image, copyImage ? 'copy' : 'link')">
          <img v-if="index < 6" :src="image.preview || image.url" alt="" loading="lazy" referrerpolicy="no-referrer" /><span>{{ image.title }}</span>
        </button>
      </div>
    </template>
    <div v-if="matches.length && !result" class="matches" role="group" aria-label="Bangumi 搜索结果">
      <button v-for="item in matches" :key="String(item.source_id)" type="button" class="match" @click="choose(item)">
        <strong>{{ item.title }}</strong><small>{{ item.premiere || '日期未知' }} · {{ item.source_id }}</small>
        <span v-if="item.original !== item.title">{{ item.original }} {{ item.platform }}</span>
      </button>
    </div>
    <p v-if="success" class="feedback" role="status">已填入，仍可修改。请检查后再保存。</p>
  </details>
</template>
<style scoped>
.catalog { grid-column: 1/-1; background: #f3f8ff; padding: 15px 17px; border: 1px solid var(--edge); border-radius: 14px; }
summary { color: #25569b; font-weight: bold; }
.search-row { display: flex; align-items: end; gap: 10px; flex-wrap: wrap; margin: 15px 0 9px; }
.search-row label { flex: 1; min-width: min(190px,100%); }
.check input { flex: none; }
.check span { overflow-wrap: anywhere; }
.catalog .primary,.problem,.feedback { margin-top: 12px; }
.matches { display:grid; gap:8px; margin-top:12px; }
.match { display:grid; gap:3px; text-align:left; padding:11px 13px; border:1px solid var(--edge); border-radius:12px; background:#fff; color:var(--ink); overflow-wrap:anywhere; }
.match:hover,.match:focus-visible { border-color:var(--sky); background:#edf6ff; }
.match small,.match span { color:var(--muted); overflow-wrap:anywhere; }
.catalog-cover { object-fit:cover; border-radius:8px; margin-block:8px; }
.copy-option { flex-basis:100%; }
.image-choices { display:flex; flex-wrap:wrap; gap:10px; margin-top:14px; }
.image-choices > p { flex-basis:100%; margin:0; }
.image-choice { position:relative; width:86px; height:104px; overflow:hidden; border-radius:10px; border:1px solid var(--edge); background:#fff; }
.image-choice img { width:100%; height:100%; object-fit:cover; }
.image-choice span { position:absolute; inset:auto 0 0; padding:4px; color:#fff; background:#163c72; font-size:11px; word-break:break-word; }
</style>
