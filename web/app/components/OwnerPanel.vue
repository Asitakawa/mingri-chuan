<script setup lang="ts">
import { FilePlus2, Save, Trash2, ShieldCheck, RotateCcw, Search, ListRestart, CheckSquare } from '@lucide/vue'
import { panels, emptyRow, formBody, titleOf, summaryOf, pictureKey, listFilters, searchHints, contentKinds, bulkOptions, type Row, type Tab } from '~/lib/workspace'

const props = defineProps<{ tab: Tab }>()
const route = useRoute()
const { change, checkSession } = useOwner()
const resource = computed(() => '/api/owner/' + panels[props.tab].route)
const record = ref<Row>(emptyRow(props.tab,route.query.kind))
const list = ref<Row[]>([])
const busy = ref(false)
const loading = ref(true)
const listPending = ref(false)
const listError = ref('')
const results = ref<HTMLElement>()
let generation = 0
const problem = ref('')
const notice = ref('')
const entryVersion = ref(0)
const panel = ref<HTMLElement>()
const page = ref(1)
const size = 15
const count = ref(0)
const listQuery = ref('')
const listSearch = ref('')
const activeFilters = listFilters[props.tab]
const filterValues = reactive<Record<string, string>>(Object.fromEntries(activeFilters.map(f => [f.key, ''])))
const initialPlace = Number(route.query.place)
const placeFilter = ref(props.tab === 'content' && route.query.kind === 'travel' && Number.isSafeInteger(initialPlace) && initialPlace > 0 ? initialPlace : null)
if (props.tab === 'content' && typeof route.query.kind === 'string' && Object.hasOwn(contentKinds, route.query.kind)) {
  filterValues.kind = route.query.kind
}
const filtering = computed(() => !!placeFilter.value || !!listSearch.value.trim() || Object.values(filterValues).some(Boolean))
let searchTimer: ReturnType<typeof setTimeout>
const image = shallowRef<File | null>(null)
const removing = ref(false)
const initial = ref('')
const dirty = computed(() => !!initial.value && (JSON.stringify(record.value) !== initial.value || image.value || removing.value))
const ask = () => !dirty.value || window.confirm('有尚未保存的更改，确定离开吗？')
const isSite = computed(() => props.tab === 'site')
const canEdit = computed(() => !loading.value && (props.tab !== 'postcards' || record.value.id) && (!isSite.value || !!record.value.name))
const incoming = route.query.id ? Number(route.query.id) : 0
const selecting = ref(false)
const selectedIds = ref<number[]>([])
const bulkMode = ref(false)
const bulkBusy = ref(false)
const bulkOperation = ref('')
const bulkActions = computed(() => bulkOptions[props.tab] || {})
const selectedCount = computed(() => selectedIds.value.length)
const allVisibleSelected = computed(() => !!list.value.length && list.value.every(row => selectedIds.value.includes(Number(row.id))))
const bulkProblem = ref('')
const bulkNotice = ref('')
const editsSelected = computed(() => selectedIds.value.includes(Number(record.value.id)))
const bulkDisabled = computed(() => busy.value || bulkBusy.value || selecting.value || loading.value || listPending.value)
function clearFilters() {
  placeFilter.value = null
  listSearch.value = listQuery.value = ''
  for (const filter of activeFilters) filterValues[filter.key] = ''
  page.value = 1
}
function toggleSelected(id: number) {
  selectedIds.value = selectedIds.value.includes(id) ? selectedIds.value.filter(item => item !== id) : [...selectedIds.value, id]
}
function toggleAllVisible() {
  const ids = list.value.map(row => Number(row.id))
  selectedIds.value = allVisibleSelected.value ? selectedIds.value.filter(id => !ids.includes(id)) : [...new Set([...selectedIds.value, ...ids])]
}
function toggleBulkMode() {
  bulkMode.value = !bulkMode.value
  selectedIds.value = []
  bulkOperation.value = bulkProblem.value = bulkNotice.value = ''
}
async function bulkApply() {
  if (!selectedIds.value.length || !bulkOperation.value || bulkDisabled.value || (editsSelected.value && dirty.value)) return
  const label = bulkActions.value[bulkOperation.value]
  const consequence = props.tab === 'places' ? '\n下级地点和相关游记会随地点的公开范围一同变化。' : ''
  if (!window.confirm(`确定对 ${selectedIds.value.length} 条记录执行“${label}”吗？` + consequence)) return
  const refreshId = editsSelected.value ? Number(record.value.id) : 0
  const rows = list.value.filter(row => selectedIds.value.includes(Number(row.id)))
    .map(row => ({ id: Number(row.id), updated_at: String(row.updated_at) }))
  bulkBusy.value = true
  bulkProblem.value = bulkNotice.value = ''
  try {
    const result = await change<{ updated: number }>(resource.value + '/bulk', 'POST', { rows, operation: bulkOperation.value })
    bulkNotice.value = `已更新 ${result.updated} 条记录`
    bulkOperation.value = ''
    await updateList()
    if (refreshId) {
      try { display(await details(refreshId)) }
      catch { problem.value = '记录已更新，重新读取后可继续编辑。' }
    }
    if (props.tab === 'characters') void refreshNuxtData('site')
  } catch (err) {
    bulkProblem.value = messageFrom(err, '批量操作未完成，请重新读取列表。')
    if ((err as {statusCode?:number}).statusCode === 409) await updateList()
  }
  finally { bulkBusy.value = false }
}

function display(row?: Row) {
  record.value = row ? { ...row } : emptyRow(props.tab, filterValues.kind)
  if (!row && record.value.kind === 'travel') {
    record.value.place = placeFilter.value
  }
  if (record.value.publish_at && record.value.visibility === 'scheduled') {
    record.value.publish_at = String(record.value.publish_at).slice(0,16)
  }
  initial.value = JSON.stringify(record.value)
  entryVersion.value++
  image.value = null
  removing.value = false
}
async function details(id: number) {
  const row = await $fetch<Row>(resource.value + '/' + id, { cache: 'no-store', retry: 0 })
  if (panels[props.tab].route === 'content' && (row.kind === 'vault') !== (props.tab === 'vault')) {
    throw new Error('Wrong section')
  }
  return row
}

async function select(row?: Row) {
  if (busy.value || bulkBusy.value || loading.value || selecting.value || !ask()) return
  selecting.value = true
  problem.value = ''
  try {
    const next = row ? await details(Number(row.id)) : undefined
    notice.value = ''
    display(next)
    if (window.innerWidth <= 800) {
      await nextTick()
      panel.value?.focus({ preventScroll: true })
      panel.value?.scrollIntoView({ block: 'start' })
    }
  } catch (err) {
    problem.value = messageFrom(err, '读取失败，当前编辑内容已保留。')
    await checkSession().catch(() => {})
  } finally { selecting.value = false }
}

async function updateList() {
  if (isSite.value) return
  selectedIds.value = []
  const ticket = ++generation
  listPending.value = true
  listError.value = ''
  const params = new URLSearchParams({ page: String(page.value), size: String(size) })
  if (props.tab === 'content' || props.tab === 'vault') {
    params.set('kind', props.tab === 'vault' ? 'vault' : 'regular')
  }
  for (const [key, value] of Object.entries(filterValues)) if (value) params.set(key, value)
  if (placeFilter.value) params.set('place', String(placeFilter.value))
  try {
    const data = await change<PageData<Row>>(resource.value + '/search?' + params, 'POST', { q: listQuery.value })
    if (ticket !== generation) return
    list.value = data.results
    count.value = data.count
    if (results.value) results.value.scrollTop = 0
  } catch (err) {
    if (ticket !== generation) return
    if ((err as {statusCode?: number}).statusCode === 404 && page.value > 1) {
      page.value = 1
      return
    }
    listError.value = messageFrom(err, '暂时无法读取列表，请重试。')
  } finally {
    if (ticket === generation) listPending.value = false
  }
}

async function load() {
  loading.value = true
  problem.value = ''
  try {
    if (isSite.value) display(await $fetch<Row>(resource.value, { cache: 'no-store' }))
    else {
      await updateList()
      const id = incoming || (props.tab === 'postcards' && list.value[0] ? Number(list.value[0].id) : 0)
      display(id && Number.isSafeInteger(id) && id > 0 ? await details(id) : undefined)
    }
  } catch (err) {
    problem.value = messageFrom(err, '读取失败，请重试或重新登录。')
    await checkSession().catch(() => {})
  } finally { loading.value = false }
}

async function save() {
  if (busy.value || bulkBusy.value || !canEdit.value) return
  busy.value = true
  problem.value = notice.value = ''
  const editing = !!record.value.id || isSite.value
  const url = resource.value + (record.value.id ? '/' + record.value.id : '')
  try {
    const result = await change<Row>(url, editing ? 'PATCH' : 'POST', formBody(props.tab, record.value, image.value, removing.value))
    display(result)
    notice.value = '已保存'
    await refreshNuxtData('site')
    if (!isSite.value) {
      if (!editing && page.value !== 1) page.value = 1
      else await updateList()
    }
  } catch (err) { problem.value = messageFrom(err, '无法保存，请检查必填项。') }
  finally { busy.value = false }
}
async function remove() {
  if (!record.value.id || busy.value || bulkBusy.value || !window.confirm('确定永久删除「' + titleOf(record.value) + '」吗？删除后无法撤销。')) return
  busy.value = true
  try {
    await change(resource.value + '/' + record.value.id, 'DELETE', { expected_version: record.value.updated_at })
    display()
    notice.value = '已删除'
    problem.value = ''
    if (list.value.length === 1 && page.value > 1) page.value--
    else await updateList()
    await refreshNuxtData('site')
  } catch (err) { problem.value = messageFrom(err) }
  finally { busy.value = false }
}
function warn(event: BeforeUnloadEvent) {
  if (dirty.value) { event.preventDefault(); event.returnValue = true }
}
function uploaded(row: Row) {
  display(row)
  void updateList()
  notice.value = '插图已添加到正文末尾'
}
function galleryUpdated(row: Row) {
  display(row)
  void updateList()
  void refreshNuxtData('site')
  notice.value = '角色图片已更新'
}
function compared(row: Row, message?: string) {
  display(row)
  void updateList()
  problem.value = ''
  notice.value = message || '已记录本次比较，只在本站保存。'
}
watch(listSearch, value => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => { listQuery.value = value.trim() }, 250)
})
watch(() => filterValues.kind, kind => { if (kind !== 'travel') placeFilter.value = null })
watch([listQuery, filterValues, placeFilter], () => { page.value = 1 }, { flush: 'sync' })
watch([page, listQuery, filterValues, placeFilter], () => { void updateList() })
onMounted(() => { window.addEventListener('beforeunload', warn); void load() })
onBeforeUnmount(() => {
  generation++
  window.removeEventListener('beforeunload', warn)
  clearTimeout(searchTimer)
})
onBeforeRouteLeave(() => ask())
onBeforeRouteUpdate(() => ask())
</script>

<template>
  <div class="owner-columns" :class="{ 'site-only': isSite }">
    <aside v-if="!isSite" class="panel record-list" aria-label="记录列表">
      <div class="list-title">
        <h2>{{ panels[tab].title }} <span class="count" aria-live="polite">{{ count }}</span></h2>
        <button v-if="tab !== 'postcards'" type="button" class="new-item" :disabled="busy || bulkBusy || loading || selecting" @click="select()">
          <FilePlus2 :size="16" />新建
        </button>
      </div>
      <fieldset class="list-tools" :disabled="loading || bulkBusy">
        <label class="search">
          <Search :size="17" /><span class="sr-only">搜索{{ panels[tab].title }}</span>
          <input v-model="listSearch" type="search" maxlength="100" autocomplete="off" :placeholder="searchHints[tab]" />
        </label>
        <div v-if="activeFilters.length" class="filter-row">
          <select v-for="filter in activeFilters" :key="filter.key" v-model="filterValues[filter.key]" :aria-label="filter.title">
            <option v-for="(label, value) in filter.items" :key="value" :value="value">{{ label }}</option>
          </select>
        </div>
      </fieldset>
      <div v-if="filtering" class="result-note">
        <NuxtLink v-if="placeFilter" class="more" :to="'/map?place=' + placeFilter">返回足迹</NuxtLink>
        <span class="muted">{{ listPending ? '正在查找…' : '找到 ' + count + ' 条' }}</span>
        <button type="button" class="more" @click="clearFilters"><ListRestart :size="16" />清除筛选</button>
      </div>
      <button v-if="bulkMode || (Object.keys(bulkActions).length && list.length)" type="button" class="more" :disabled="bulkDisabled"
              :aria-expanded="bulkMode" @click="toggleBulkMode"><CheckSquare :size="16" />{{ bulkMode ? '退出批量管理' : '批量管理' }}</button>
      <div v-if="bulkMode" class="bulk-tools">
        <label class="check"><input type="checkbox" :checked="allVisibleSelected" :disabled="bulkDisabled || !list.length" @change="toggleAllVisible" />本页全选</label>
        <span class="muted" role="status">已选 {{ selectedCount }} 条</span>
        <select v-model="bulkOperation" aria-label="批量操作" :disabled="!selectedCount || bulkDisabled">
          <option value="">选择批量操作</option>
          <option v-for="(label, key) in bulkActions" :key="key" :value="key">{{ label }}</option>
        </select>
        <button class="btn ghost" type="button" :disabled="!selectedCount || !bulkOperation || bulkDisabled || (dirty && editsSelected)" @click="bulkApply">{{ bulkBusy ? '处理中…' : '执行' }}</button>
        <p v-if="dirty && editsSelected" class="muted">请先保存当前编辑，或取消勾选这条记录。</p>
      </div>
      <p v-if="bulkProblem" class="problem" role="alert">{{ bulkProblem }}</p>
      <p v-if="bulkNotice" class="feedback" role="status">{{ bulkNotice }}</p>
      <div v-if="listError" role="alert" class="problem">
        {{ listError }} <button class="more" type="button" @click="updateList">重试</button>
      </div>
      <div v-else ref="results" class="list-results" :aria-busy="listPending">
        <p v-if="!list.length && !listPending" class="muted">
          {{ filtering ? '没有匹配的记录，试试其他关键词。' : '这里还没有记录。' }}
        </p>
        <div v-for="row in list" :key="String(row.id)" class="record-row">
          <input v-if="bulkMode" type="checkbox" :disabled="bulkDisabled" :aria-label="'选择' + titleOf(row)" :checked="selectedIds.includes(Number(row.id))" @change="toggleSelected(Number(row.id))" />
          <button type="button" class="record"
                :aria-pressed="record.id === row.id" :disabled="bulkDisabled" @click="select(row)">
          <span>{{ titleOf(row) }}</span><small>{{ summaryOf(tab,row) }}</small>
          </button>
        </div>
        <Pager v-model="page" :size="size" :total="count" />
      </div>
    </aside>
    <section ref="panel" class="panel editor" tabindex="-1" :aria-busy="selecting || busy">
      <h2>
        <ShieldCheck v-if="tab === 'vault'" :size="21" />
        {{ isSite ? '网站总览' : tab === 'postcards' ? '审核与回信' : (record.id ? '编辑' : '新建') + (tab === 'vault' ? '私密记录' : '') }}
      </h2>
      <p v-if="tab === 'vault'" class="vault-note">仅自己可见，内容和图片都不会出现在公开页面。</p>
      <p v-if="loading" class="muted" role="status">正在读取记录…</p>
      <form v-else-if="canEdit" :inert="selecting" @submit.prevent="save">
        <fieldset :disabled="busy || bulkBusy">
          <RecordFields :key="entryVersion" v-model="record" :tab="tab" :dirty="!!dirty"
                        @file="(f: File | null) => image = f" @remove-image="removing = $event" @uploaded="uploaded"
                        @gallery-updated="galleryUpdated" @saving="busy = $event" />
        </fieldset>
        <div class="actions">
          <button class="btn primary" type="submit" :disabled="busy || bulkBusy"><Save :size="16" />{{ busy ? '保存中…' : '保存' }}</button>
          <button v-if="dirty" class="btn ghost" type="button" :disabled="busy || bulkBusy" @click="display(JSON.parse(initial))"><RotateCcw :size="15" />撤销更改</button>
          <button v-if="record.id" class="btn delete" type="button" :disabled="busy || bulkBusy" @click="remove"><Trash2 :size="16" />删除</button>
        </div>
        <p v-if="notice && !dirty" role="status" class="feedback">{{ notice }}</p>
      </form>
      <div v-else-if="!problem" class="muted">选择一张明信片，在背面写回信。</div>
      <fieldset v-if="tab === 'anime' && canEdit && record.id && record.source_id" :disabled="busy || bulkBusy || selecting">
        <CollectionCompare :key="entryVersion" :entry-id="Number(record.id)" :source-id="String(record.source_id)"
                           :dirty="!!dirty" :busy="busy" @saving="busy = $event" @saved="compared" />
      </fieldset>
      <div v-if="problem" role="alert" class="problem">
        {{ problem }}
        <button v-if="!dirty" class="more" @click="load">重新读取</button>
      </div>
      <div v-if="record[pictureKey(tab)] && !removing" class="preview-bar">
        <img :src="String(record[pictureKey(tab)]) + '?v=' + entryVersion" alt="当前图片预览" />
      </div>
    </section>
    <ServerStatus v-if="isSite" />
  </div>
</template>
<style scoped>
.owner-columns { display: grid; grid-template-columns: minmax(265px,.83fr) minmax(0,2fr); gap: 22px; align-items: start; }
.site-only { grid-template-columns: minmax(0,840px); }
.record-list { padding: 18px; }
.list-title,.editor h2,.new-item { display: flex; align-items: center; gap: 10px; }
.list-title { justify-content: space-between; margin-bottom: 10px; }
.count { display: inline-block; padding: 1px 9px; background: var(--soft); border-radius: 1em; color: var(--blue-dark); font-size: 14px; }
.list-tools { display: grid; gap: 10px; }
.list-tools .search { width: 100%; border-radius: 14px; background: var(--paper); }
.filter-row,.result-note { display: flex; align-items: center; gap: 8px; }
.filter-row select { flex: 1; min-width: 0; padding-inline: 6px; font-size: 14px; background: white; }
.result-note { justify-content: space-between; }
.list-results { max-height: max(290px, 61vh); overflow: auto; margin-top: 10px; padding: 5px; }
.list-results:empty { display: none; }
.bulk-tools { display:flex; align-items:center; flex-wrap:wrap; gap:8px; margin-top:10px; padding:9px 6px; border-block:1px solid var(--edge); }
.bulk-tools .check { min-height:38px; margin:0; }
.bulk-tools select { min-height:38px; padding-block:5px; font-size:13px; flex:1; min-width:145px; }
.record-row { display:flex; align-items:center; gap:5px; }
.record-row > input { flex:none; margin-left:3px; }
.record-row .record { flex:1; min-width:0; }
.list-results :deep(.pager) { gap: 6px; font-size: 13px; }
.list-results :deep(.pager button) { padding: 7px 8px; gap: 3px; }
.editor:focus { outline: 0; }
h2 { font-size: 19px; }
.new-item { color: var(--blue); font-size: 14px; min-height: 44px; }
.record { text-align: left; display: grid; width: 100%; gap: 2px; padding: 11px 14px; border-radius: 12px; overflow-wrap: anywhere; }
.record:hover,.record[aria-pressed=true] { background: #eaf3ff; color: #204a99; }
.record span { font-size: 15px; line-height: 1.52; }
.record small { font-size: 12px; color: var(--muted); }
.editor { padding: clamp(16px,3vw,30px); }
.editor h2 { margin-bottom: 20px; }
fieldset { padding: 0; margin: 0; border: 0; min-width: 0; }
.actions { margin-block: 24px 12px; }
.delete { margin-left: auto; color: #ad3048; background: #fff2f4; }
.vault-note { color: #315c8c; margin-bottom: 22px; }
.preview-bar img { max-height: 150px; border-radius: 12px; margin-top: 18px; }
@media(max-width:800px) {
  .owner-columns { grid-template-columns: minmax(0,1fr); }
  .record-list { padding: 12px; }
  .list-results { max-height: 25dvh; min-height: 40px; }
  .list-tools .search input[type=search]:not([type=range],[type=checkbox],[type=radio]), .filter-row select { font-size: 16px; }
  .list-title { margin-bottom: 6px; padding-inline: 5px; }
  .delete { margin-left: 0; }
}
</style>
