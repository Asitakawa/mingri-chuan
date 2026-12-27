<script setup lang="ts">
import { Link2, ExternalLink, LockKeyhole, Search, PencilLine } from '@lucide/vue'
const { isOwner, change } = useOwner()
const privateView = ref(false)
const size = 24
const publicPage = ref(1)
const publicTerm = ref('')
const publicSearch = ref('')
const { data, error, refresh, status } = await useFetch<PageData<Bookmark>>('/api/bookmarks', {
  query:{page:publicPage,size,q:publicTerm}, retry:0
})
const privatePage = ref(1)
const privateSearch = ref('')
const privateTerm = ref('')
const personal = shallowRef<PageData<Bookmark>>()
const busy = ref(false)
const problem = ref('')
let ticket = 0
let searchTimer: ReturnType<typeof setTimeout>
const search = computed({
  get:() => privateView.value ? privateSearch.value : publicSearch.value,
  set:(value:string) => {
    clearTimeout(searchTimer)
    if (privateView.value) {
      privateSearch.value = value
      searchTimer = setTimeout(() => { privateTerm.value = value.trim(); privatePage.value = 1 }, 220)
    } else {
      publicSearch.value = value
      searchTimer = setTimeout(() => { publicTerm.value = value.trim(); publicPage.value = 1 }, 220)
    }
  }
})
const current = computed(() => privateView.value ? personal.value : data.value)
const loading = computed(() => privateView.value ? busy.value : status.value === 'pending')
const entries = computed(() => current.value?.results || [])
const categories = computed(() => [...new Set(entries.value.map(i => i.group || '常用'))])
async function fetchPersonal() {
  if (!privateView.value || !isOwner.value || document.hidden) return
  const request = ++ticket
  busy.value = true
  problem.value = ''
  try {
    const results = await change<PageData<Bookmark>>('/api/owner/bookmarks/navigation?page=' + privatePage.value + '&size=' + size, 'POST', { q:privateTerm.value })
    if (request === ticket && isOwner.value && privateView.value && !document.hidden) personal.value = results
  } catch (err) {
    if (request !== ticket) return
    personal.value = undefined
    if ((err as { statusCode?: number }).statusCode === 404 && privatePage.value > 1) privatePage.value = 1
    else problem.value = messageFrom(err)
  } finally { if (request === ticket) busy.value = false }
}
function toggle() {
  if (privateView.value) { conceal(); return }
  clearTimeout(searchTimer)
  publicSearch.value = publicTerm.value
  if (isOwner.value) privateView.value = true
}
function conceal() {
  if (!privateView.value) return
  clearTimeout(searchTimer)
  ++ticket
  privateView.value = false
  busy.value = false
  personal.value = undefined
  privateTerm.value = privateSearch.value = problem.value = ''
  privatePage.value = 1
}
function hidden() { if (document.hidden) conceal() }
watch([privateView, privatePage, privateTerm], () => { if (privateView.value) void fetchPersonal() })
watch(isOwner, value => { if (!value) conceal() })
onMounted(() => {
  document.addEventListener('visibilitychange', hidden)
  window.addEventListener('pagehide', conceal)
})
onBeforeUnmount(() => {
  conceal()
  clearTimeout(searchTimer)
  document.removeEventListener('visibilitychange', hidden)
  window.removeEventListener('pagehide', conceal)
})
useHead({ title: '友链与导航 · 明日川' })
</script>
<template>
  <div class="wrap page compact-page">
    <PageHeading title="友链与导航" :icon="Link2" description="朋友的小站，也许能在这里读到另一种日常。" tone="green" action="/private?tab=bookmarks" />
    <div v-if="isOwner || data?.count || publicSearch || publicTerm" class="toolbar">
      <label class="search"><Search :size="17" /><input :key="String(privateView)" v-model="search" type="search" maxlength="100" autocomplete="off"
        :aria-label="privateView ? '搜索私人导航' : '搜索所有友链'" :placeholder="privateView ? '搜索私人导航' : '搜索友链、分组或网址'" /></label>
      <button v-if="isOwner" class="btn ghost" type="button" :aria-pressed="privateView" @click="toggle"><LockKeyhole :size="16" />{{ privateView ? '收起私人导航' : '私人导航' }}</button>
    </div>
    <p v-if="privateView" class="muted">仅自己可见。切换到其他标签页后自动收起。</p>
    <p v-if="loading" role="status" class="muted">正在查找链接…</p>
    <p v-else-if="privateView && problem" role="alert" class="problem">{{ problem }} <button class="more" @click="fetchPersonal">重试</button></p>
    <EmptyState v-else-if="!privateView && error" title="暂时无法读取友链" failed @retry="refresh()" />
    <template v-else-if="entries.length">
      <p v-if="search" class="muted" role="status">找到 {{ current?.count }} 条链接</p>
      <section v-for="group in categories" :key="group" class="link-group">
        <h2>{{ group }}</h2>
        <div class="links-grid">
          <div v-for="item in entries.filter(x => (x.group || '常用') === group)" :key="item.id" class="panel">
            <a :href="item.url" target="_blank" rel="noopener noreferrer">
              <strong>{{ item.title }} <ExternalLink :size="16" /></strong>
              <p>{{ item.description || item.url }}</p>
            </a>
            <NuxtLink v-if="isOwner" class="more edit" :to="'/private?tab=bookmarks&id=' + item.id" :aria-label="'编辑' + item.title"><PencilLine :size="15" />编辑</NuxtLink>
          </div>
        </div>
      </section>
      <Pager v-if="privateView && personal" v-model="privatePage" :total="personal.count" :size="size" />
      <Pager v-else-if="data" v-model="publicPage" :total="data.count" :size="size" />
    </template>
    <EmptyState v-else :title="search ? '没有匹配的链接' : privateView ? '还没有私人链接' : '还没有公开的友链'">
      <button v-if="search" class="more" @click="search = ''">清除搜索</button>
      <NuxtLink v-else-if="!privateView" class="more" to="/post-office">给我寄一张明信片</NuxtLink>
    </EmptyState>
  </div>
</template>
<style scoped>
.link-group { margin-top:32px; overflow-wrap:anywhere; }
.links-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(268px,100%),1fr)); gap:18px; margin-top:18px; }
.links-grid .panel { display:flex; flex-direction:column; align-items:flex-start; min-width:0; }
.links-grid .panel > a:first-child { display:block; flex:1; width:100%; padding:23px; }
.links-grid .panel:hover { border-color:var(--sky); transform:translateY(-3px); }
.links-grid strong { display:flex; gap:9px; justify-content:space-between; align-items:center; font-size:18px; color:#20539b; }
.links-grid p { font-size:14px; color:var(--copy); margin-top:10px; }
.edit { margin:-14px 0 8px 23px; }
</style>
