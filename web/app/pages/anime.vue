<script setup lang="ts">
import { Clapperboard, ExternalLink, ListVideo, Library, Search, PencilLine, Plus, ChevronDown, Undo2, Check } from '@lucide/vue'

type AnimePage = PageData<Anime> & {
  sections: string[]; seasons: string[]; season: string; section_counts: Record<string, number>
  summary: Record<Anime['status'], number> & { total: number; episodes: number }
}
type ProgressChange = Pick<Anime, 'id' | 'title' | 'progress' | 'status' | 'updated_at' | 'total_episodes'>

const { isOwner, change } = useOwner()
const route = useRoute()
const library = ref(route.query.view === 'library')
const season = ref(typeof route.query.season === 'string' ? route.query.season : '')
const section = ref('')
const order = ref('')
const status = ref('')
const query = ref('')
const search = ref('')
const page = ref(1)
const size = 24
const busy = ref<number>()
const issue = ref('')
const notice = ref('')
const undo = ref<ProgressChange>()
const opened = ref<number>()
const scope = computed(() => library.value ? 'library' : 'season')
const current = computed(() => library.value ? '' : season.value)
const { data, error, refresh, status: fetching } = await useFetch<AnimePage>('/api/anime', {
  query: { scope, season: current, section, status, q: query, order, page, size }, retry: 0
})
const seasons = computed(() => data.value?.seasons || [])
const selected = computed(() => seasons.value.includes(season.value) ? season.value : seasons.value[0] || '')
const summary = computed(() => data.value?.summary)
const options = computed(() => {
  const result = data.value?.sections || []
  return [...new Set(['续作','新作','原创', ...result])].filter(s => result.includes(s))
})
const filtered = computed(() => !!(query.value || section.value || status.value))
let timer: ReturnType<typeof setTimeout>
watch(search, value => {
  clearTimeout(timer)
  timer = setTimeout(() => { query.value = value.trim() }, 220)
})
onBeforeUnmount(() => clearTimeout(timer))
watch([query, library, season, section, status, order], () => { page.value = 1; opened.value = undefined }, { flush: 'sync' })
watch(page, () => { opened.value = undefined })
watch(isOwner, valid => { if (!valid) clearFeedback() })

function label(s: string) {
  return /^(\d{4})-(01|04|07|10)$/.test(s) ? s.slice(0,4) + ' 年 ' + Number(s.slice(5)) + ' 月' : (s || '未分季度')
}
function clearFeedback() {
  issue.value = notice.value = ''
  undo.value = undefined
}
function reset() {
  status.value = section.value = query.value = search.value = ''
  page.value = 1
}
function switchMode(showLibrary: boolean) {
  if (library.value === showLibrary) return
  library.value = showLibrary
  order.value = ''
  reset()
}
function chooseSeason(event: Event) {
  season.value = (event.target as HTMLSelectElement).value
  section.value = ''
}
async function updateProgress(entry: ProgressChange, reverting = false) {
  if (busy.value || !isOwner.value) return
  const total = entry.total_episodes
  if (!reverting && entry.progress === total) return
  busy.value = entry.id
  issue.value = ''
  const progress = reverting ? entry.progress : entry.progress + 1
  const next = reverting ? entry.status : total === progress ? 'completed' : 'watching'
  try {
    const saved = await change<Anime>('/api/owner/anime/' + entry.id, 'PATCH', {
      progress, status: next, expected_version: entry.updated_at
    })
    undo.value = reverting ? undefined : {
      id: entry.id, title: entry.title, progress: entry.progress, status: entry.status,
      total_episodes: total, updated_at: saved.updated_at
    }
    notice.value = '《' + entry.title + '》' + (progress ? (reverting ? '已恢复到第 ' : '已记到第 ') + progress + ' 集'
      + (next === 'completed' ? '，已看完' : '') : '已撤销，恢复为' + animeStatuses[next])
    if (page.value > 1 && data.value?.results.length === 1 && status.value && next !== status.value) page.value--
    else await refresh()
  } catch (e) {
    const conflict = (e as { statusCode?:number }).statusCode === 409
    if (conflict) { clearFeedback(); await refresh() }
    issue.value = messageFrom(e)
  } finally { busy.value = undefined }
}
useHead({ title: '追番档案 · 明日川' })
</script>

<template>
  <div class="wrap page compact-page">
    <section class="anime-banner" aria-labelledby="anime-title">
      <div class="banner-copy">
        <h1 id="anime-title"><Clapperboard :size="28" />追番档案</h1>
        <p v-if="summary?.total" class="season-tally">
          {{ library || !data?.season ? '全部番剧' : label(data.season) }} · 共 {{ summary.total }} 部
          <span v-if="summary.episodes"> · 已看 {{ summary.episodes }} 集</span>
        </p>
        <p v-else>这一季，想从哪部动画开始？</p>
        <div v-if="summary?.total" class="stats" role="group" aria-label="按观看状态筛选">
          <template v-for="(title, key) in animeStatuses" :key="key">
            <button v-if="summary[key] || status === key" type="button" :aria-pressed="status === key"
                    @click="status = status === key ? '' : key">
              {{ title }} <b>{{ summary[key] }}</b>
            </button>
          </template>
        </div>
        <NuxtLink v-if="isOwner" class="more" to="/private?tab=anime"><PencilLine :size="16" />管理追番</NuxtLink>
      </div>
      <div class="anime-scene" aria-hidden="true">
        <img src="/art/world/anime-manga.webp" alt="" width="874" height="1300" />
      </div>
    </section>
    <div class="anime-top toolbar">
      <div class="mode">
        <button type="button" :aria-pressed="!library" @click="switchMode(false)"><ListVideo :size="17" />季度追番表</button>
        <button type="button" :aria-pressed="library" @click="switchMode(true)"><Library :size="17" />个人番剧库</button>
      </div>
      <label class="search"><Search :size="17" /><input v-model="search" aria-label="搜索动画" type="search" maxlength="100" placeholder="搜索作品名或短评" /></label>
    </div>
    <div class="anime-filter toolbar">
      <select v-if="!library && seasons.length" :value="selected" aria-label="追番季度" @change="chooseSeason">
        <option v-for="s in seasons" :key="s" :value="s">{{ label(s) }}</option>
      </select>
      <select v-if="library" v-model="order" aria-label="番剧排序">
        <option value="">按季度</option><option value="recent">最近更新</option>
      </select>
      <div v-if="!library && options.length" class="chips">
        <button :aria-pressed="!section" @click="section = ''">全部</button>
        <button v-for="s in options" :key="s" :aria-pressed="section === s" @click="section = s">
          {{ s }} <small aria-hidden="true">{{ data?.section_counts[s] }}</small>
        </button>
      </div>
      <select v-model="status" aria-label="观看状态">
        <option value="">全部状态</option>
        <option v-for="(title, key) in animeStatuses" :key="key" :value="key">{{ title }}</option>
      </select>
      <span v-if="data" class="muted" aria-live="polite">{{ fetching === 'pending' ? '查找中…' : filtered ? '找到 ' + data.count + ' 部' : '' }}</span>
    </div>
    <div v-if="isOwner && notice" class="progress-notice" role="status">
      <Check :size="18" /><span>{{ notice }}</span>
      <button v-if="undo" type="button" class="more" :disabled="!!busy" @click="updateProgress(undo, true)"><Undo2 :size="16" />撤销</button>
    </div>
    <p v-if="issue" class="problem" role="alert">{{ issue }}</p>
    <div v-if="data?.results.length" class="show-list panel" :aria-busy="fetching === 'pending'">
      <article v-for="(entry, index) in data.results" :key="entry.id" class="show">
        <button type="button" class="show-row" :aria-expanded="opened === entry.id" @click="opened = opened === entry.id ? undefined : entry.id">
          <span class="number">{{ String(index+1+(page-1)*size).padStart(2, '0') }}</span>
          <span class="show-text">
            <img v-if="entry.cover_url" class="cover-thumb" :src="entry.cover_url" alt="" loading="lazy" referrerpolicy="no-referrer" />
            <span class="show-title">{{ entry.title }}</span>
            <span v-if="entry.review" class="review">{{ entry.review }}</span>
            <span v-if="library || entry.weekday" class="muted">{{ label(entry.season) }}{{ entry.weekday ? ' · 每周' + '一二三四五六日'[entry.weekday-1] : '' }}</span>
          </span>
          <span v-if="entry.section" class="group" :class="{ original: entry.section === '原创', fresh: entry.section === '新作' }">{{ entry.section }}</span>
          <span class="progress-info">
            <span>{{ animeStatuses[entry.status] }}</span>
            <small v-if="entry.progress || entry.total_episodes">{{ entry.progress }} / {{ entry.total_episodes ?? '?' }} 集</small>
          </span>
          <ChevronDown :size="17" />
        </button>
        <div v-if="opened === entry.id" class="show-details">
          <div>
            <strong>{{ label(entry.season) }}</strong>
            <p>已看 {{ entry.progress }} 集{{ entry.total_episodes ? '，共 ' + entry.total_episodes + ' 集' : '，总集数待定' }}{{ entry.rating ? ' · 评分 ' + entry.rating + ' / 10' : '' }}</p>
            <progress v-if="entry.total_episodes" :value="entry.progress" :max="entry.total_episodes" aria-label="观看进度" />
            <p v-if="entry.review">{{ entry.review }}</p>
          </div>
          <div class="actions">
            <a v-if="entry.source_url" class="more" :href="entry.source_url" target="_blank" rel="noreferrer noopener">作品资料<ExternalLink :size="15" /></a>
            <template v-if="isOwner">
              <button class="btn primary" :disabled="!!busy || entry.total_episodes === entry.progress" @click="updateProgress(entry)"><Plus :size="17" />看完一集</button>
              <NuxtLink class="btn ghost" :to="'/private?tab=anime&id=' + entry.id"><PencilLine :size="16" />编辑</NuxtLink>
            </template>
          </div>
        </div>
      </article>
    </div>
    <EmptyState v-else :title="filtered ? '没有找到对应的动画' : '还没有收录动画'" :failed="!!error" @retry="refresh()">
      <button v-if="filtered" class="btn ghost" @click="reset">清除筛选</button>
    </EmptyState>
    <Pager v-if="data" v-model="page" :size="size" :total="data.count" />
  </div>
</template>
<style scoped>
.anime-banner { display: grid; align-items: stretch; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: clamp(12px, 3vw, 28px); min-height: 244px; border: 2px solid #383245; border-radius: 5px; background: #fffaf4; padding: clamp(14px, 2.5vw, 24px); box-shadow: 6px 6px #e2d9ec; }
.anime-scene { align-self: stretch; overflow: hidden; min-height: 196px; position: relative; border: 2px solid #383245; background: #ebe8e9; }
.anime-scene img { width: 100%; height: 100%; position: absolute; inset: 0; object-fit: cover; object-position: 50% 21%; }
.banner-copy { min-width: 0; align-self: center; }
h1,.stats,.stats button,.progress-notice { display: flex; align-items: center; }
h1 { gap: 11px; font-size: clamp(26px,3.2vw,36px); line-height: 1.4; color: #193f78; }
h1 svg { color: #3768ac; }
.banner-copy p { margin-block: 5px 9px; color: #385679; font-size: 15px; }
.stats { flex-wrap: wrap; gap: 8px; }
.stats button { padding-inline: 15px; min-height: 44px; border: 1px solid #cbdff7; border-radius: 24px; background: #ffffffc9; color: #2b538a; gap: 9px; font-size: 14px; }
.stats button:hover { border-color: var(--sky); }
.stats button[aria-pressed=true] { background: var(--blue-dark); color: white; }
.stats b { font-size: 16px; font-variant-numeric: tabular-nums; }
.progress-notice { padding: 8px 18px; border: 1px solid #bbdfd6; border-radius: 16px; color: #1b6052; background: #edfdf7; gap: 10px; margin-bottom: 18px; overflow-wrap: anywhere; }
.progress-notice button { margin-left: auto; flex-shrink: 0; }
.chips button { min-height: 44px; overflow-wrap: anywhere; }
.chips small { margin-left: 2px; font-size: 13px; font-variant-numeric: tabular-nums; }
.mode { display: inline-flex; background: #e8f1fe; padding: 5px; border-radius: 16px; }
.mode button { display: flex; align-items: center; justify-content: center; min-height: 44px; gap: 7px; padding-inline: 18px; border-radius: 12px; color: var(--copy); font-weight: 600; font-size: 15px; }
.mode button[aria-pressed=true] { color: #2152aa; background: white; box-shadow: var(--shadow); }
.anime-filter { justify-content: flex-start; }
.anime-filter > .muted { margin-left: auto; }
.show-list { padding: 0 22px; border-color: #cfc4db; border-radius: 5px; }
.show + .show { border-top: 1px solid #e0d8e7; }
.show-row { width: 100%; display: grid; grid-template-columns: 39px minmax(0,1fr) 85px 90px 22px; gap: 14px; min-height: 83px; padding: 15px 5px; align-items: center; text-align: left; }
.show-row:hover .show-title,.show-row[aria-expanded=true] .show-title { color: var(--blue); }
.show-row[aria-expanded=true] svg { transform: rotate(180deg); }
.show-row svg { color: var(--muted); transition: transform .22s; grid-column: 5; }
.number { text-align: center; font: 600 25px var(--hand); color: #5174ae; }
.show-text { display: grid; grid-template-columns: auto minmax(0,1fr); gap: 4px 10px; align-items:center; }
.show-text .cover-thumb { grid-row:1 / span 3; width:44px; height:60px; border-radius:7px; object-fit:cover; background:#e5eef9; }
.show-title { font-weight: 600; font-size: 17px; line-height: 1.45; overflow-wrap: anywhere; }
.group { overflow-wrap: anywhere; max-width: 100%; font-size: 13px; color: #59469a; background: #eee9ff; padding: 3px 12px; border-radius: 22px; justify-self: center; }
.group.fresh { color: #236b59; background: #e0f6ef; }
.group.original { color: #994f27; background: #fff0e3; }
.review { white-space: nowrap; text-overflow: ellipsis; overflow: hidden; font-size: 14px; color: var(--muted); }
.progress-info { grid-column: 4; text-align: center; color: #325e9e; font-size: 14px; display: grid; }
.show-details { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px; border-radius: 15px; background: #f2f7ff; padding: 18px 24px; margin: 0 0 15px; font-size: 14px; }
.show-details p { white-space: pre-wrap; margin-top: 5px; }
progress { accent-color: var(--blue); max-width: 100%; }
@media(max-width:760px) {
  .anime-banner { grid-template-columns: minmax(0, 1fr); min-height: 0; }
  .anime-scene { min-height: 0; height: clamp(112px, 31vw, 190px); }
  .banner-copy h1 { gap: 7px; }
  .banner-copy p { font-size: 14px; margin-block: 6px 10px; }
  .stats { gap: 6px; }
  .stats button { padding-inline: 12px; }
  .anime-top,.anime-filter { margin-block: 16px; }
  .chips button { padding-inline: 11px; }
  .progress-notice { font-size: 14px; padding: 6px 12px; }
  .show-list { padding: 0 12px; }
  .show-row { grid-template-columns: 24px minmax(0,1fr) auto 16px; gap: 8px; padding: 13px 0; }
  .number { font-size: 20px; }
  .show-title { font-size: 15px; }
  .show-row svg { grid-column: 4; }
  .progress-info { grid-column: 3; grid-row: 1; font-size: 13px; }
  .group { grid-column: 2; grid-row: 2; justify-self: start; padding: 1px 10px; font-size: 12px; }
  .mode,.search { width: 100%; }
  .mode button { flex: 1; padding-inline: 6px; }
  .anime-filter .chips { order: 1; width: 100%; }
  .anime-filter select { font-size: 16px; max-width: 55%; }
  .anime-filter > .muted:empty { display: none; }
  .anime-top .search input[type=search]:not([type=range],[type=checkbox],[type=radio]) { font-size: 16px; }
  .show-details { padding: 15px; }
}
</style>
