<script setup lang="ts">
import { Map as MapIcon, MapPin, ChevronRight, Compass, BookOpenText, Stamp, PencilLine, PenLine, ArrowLeft } from '@lucide/vue'
const route = useRoute()
const { isOwner } = useOwner()
const { data, error, refresh } = await useFetch<PageData<Place>>('/api/places', { retry:0 })
const roots = computed(() => data.value?.results ?? [])
const paths = computed(() => {
  const index = new Map<number, Place[]>()
  function add(nodes: Place[], parent: Place[]) {
    for (const node of nodes) {
      const trail = [...parent, node]
      index.set(node.id, trail)
      add(node.children, trail)
    }
  }
  add(roots.value, [])
  return index
})
const path = computed(() => paths.value.get(Number(route.query.place)) ?? [])
const selected = computed(() => path.value.at(-1))
const children = computed(() => selected.value?.children ?? roots.value)
const missing = computed(() => route.query.place !== undefined && !selected.value)
const stamps = computed(() => Array.from(paths.value.values())
  .filter(trail => !selected.value || trail.slice(0, -1).includes(selected.value))
  .map(trail => trail.at(-1)!)
  .filter(node => node.stamp && node.visited_at)
  .sort((a,b) => b.visited_at!.localeCompare(a.visited_at!)))
const expanded = ref(false)
watch(selected, () => { expanded.value = false })
function placeLink(id?: number) { return id ? '/map?place=' + id : '/map' }
function visit(id: number) { return navigateTo(placeLink(id)) }
const page = computed({
  get: () => {
    const n = Number(route.query.page)
    return Number.isSafeInteger(n) && n > 0 ? n : 1
  },
  set: (n: number) => { void navigateTo({ path:'/map', query:{ place:selected.value?.id, page:n === 1 ? undefined : n }, hash:'#stories' }) }
})
const size = 5
const query = computed(() => ({ kind:'travel', place:selected.value?.id || '', size, page:page.value }))
const { data: stories, error: storyError, status, refresh: refreshStories } = await useFetch<PageData<Story>>('/api/content', { query, retry:0 })
useHead(() => ({ title: (selected.value ? selected.value.name + ' · ' : '') + '足迹地图 · 明日川' }))
</script>
<template>
  <div class="wrap page compact-page">
    <PageHeading title="足迹地图" :icon="MapIcon" description="点开图钉或地名，看看那天留下的故事。" tone="mint" action="/private?tab=places" />
    <EmptyState v-if="error" title="读取失败" failed @retry="refresh()" />
    <div v-else-if="missing" class="selected panel">
      <div><h2>找不到这处足迹</h2><NuxtLink class="more" to="/map"><ArrowLeft :size="17" />回到全部足迹</NuxtLink></div>
    </div>
    <template v-else>
      <nav v-if="roots.length" class="breadcrumb" aria-label="地点层级">
        <NuxtLink to="/map"><Compass :size="18" />全部足迹</NuxtLink>
        <template v-for="node in path" :key="node.id">
          <ChevronRight :size="15" /><NuxtLink :to="placeLink(node.id)">{{ node.name }}</NuxtLink>
        </template>
      </nav>
      <section v-if="selected" class="selected panel">
        <div>
          <div class="meta"><span>{{ levels[selected.level] }}</span><time v-if="selected.visited_at">{{ day(selected.visited_at) }}</time></div>
          <h2>{{ selected.name }}</h2>
          <p v-if="selected.note">{{ selected.note }}</p>
          <div class="actions">
            <NuxtLink class="more" :to="placeLink(path.at(-2)?.id)"><ArrowLeft :size="17" />回到上一级</NuxtLink>
            <template v-if="isOwner">
              <NuxtLink class="more" :to="'/private?tab=places&id=' + selected.id"><PencilLine :size="17" />编辑地点</NuxtLink>
              <NuxtLink class="btn primary" :to="'/private?tab=content&kind=travel&place=' + selected.id"><PenLine :size="17" />在此写游记</NuxtLink>
            </template>
          </div>
        </div>
        <TravelStamp v-if="selected.stamp" :stamp="selected.stamp" :date="selected.visited_at" :name="selected.name" />
      </section>
      <PlacePinboard v-if="children.length || !selected" :points="children" @select="visit">
        <div v-if="!children.length" class="little-note">
          <MapPin :size="26" /><strong>还没有公开的足迹</strong>
        </div>
      </PlacePinboard>
      <div v-if="children.length" class="places">
        <NuxtLink v-for="node in children" :key="node.id" class="panel" :to="placeLink(node.id)">
          <MapPin :size="20" />
          <span><strong>{{ node.name }}</strong><small>{{ levels[node.level] }} {{ day(node.visited_at) }}</small></span>
          <ChevronRight :size="17" />
        </NuxtLink>
      </div>
      <section v-if="stamps.length" class="album">
        <h2><Stamp :size="22" />纪念邮戳 <small>{{ stamps.length }} 枚</small></h2>
        <div class="stamps panel">
          <NuxtLink v-for="node in expanded ? stamps : stamps.slice(0,6)" :key="node.id" :to="placeLink(node.id)">
            <TravelStamp :stamp="node.stamp" :date="node.visited_at" :name="node.name" />
          </NuxtLink>
        </div>
        <button v-if="stamps.length > 6" class="more" :aria-expanded="expanded" @click="expanded = !expanded">{{ expanded ? '收起邮戳' : '展开全部邮戳' }}</button>
      </section>
      <section v-if="storyError || stories?.count || status === 'pending'" id="stories" class="travel-stories" :aria-busy="status === 'pending'">
        <h2><BookOpenText :size="22" />旅行记录 <small v-if="selected && children.length">含下级地点</small></h2>
        <p v-if="status === 'pending'" role="status" class="muted">正在翻阅游记…</p>
        <NuxtLink v-else-if="storyError?.statusCode === 404" class="more" :to="placeLink(selected?.id)">这一页已不存在，回到第一页</NuxtLink>
        <EmptyState v-else-if="storyError" title="暂时无法读取旅行记录" failed @retry="refreshStories()" />
        <template v-else-if="stories">
          <StoryList :items="stories.results" nested />
          <Pager v-model="page" :total="stories.count" :size="size" />
        </template>
      </section>
    </template>
  </div>
</template>
<style scoped>
.breadcrumb,.breadcrumb a,.places a,.little-note,.travel-stories h2,.album h2 { display:flex; align-items:center; gap:9px; }
.breadcrumb { flex-wrap:wrap; color:var(--muted); margin-bottom:18px; }
.breadcrumb a { min-height:44px; color:#235eb1; overflow-wrap:anywhere; }
.breadcrumb a:hover { text-decoration:underline; }
.selected { display:flex; align-items:center; justify-content:space-between; gap:14px; padding:20px 24px; margin-block:18px 31px; background:linear-gradient(110deg,#fff,#fffcf4); }
.selected > div { min-width:0; overflow-wrap:anywhere; }
.selected h2 { margin:4px 0; }
.selected p { color:var(--copy); white-space:pre-wrap; }
.selected .actions { margin-top:10px; }
.little-note { position:absolute; left:50%; top:50%; transform:translate(-50%,-50%) rotate(-3deg); padding:17px 24px; font-family:'STKaiti','KaiTi',serif; font-size:clamp(16px,2.3vw,23px); border-radius:5px; width:max-content; color:#305980; background:#fffdf0ef; box-shadow:var(--floating); }
.little-note::before { position:absolute; top:-10px; left:34%; width:32%; height:18px; background:#f9ca88ac; transform:rotate(-3deg); content:''; }
.places { margin-top:34px; display:grid; grid-template-columns:repeat(auto-fill,minmax(min(225px,100%),1fr)); gap:16px; }
.places a { padding:16px; color:var(--blue-dark); }
.places a:hover { border-color:var(--sky); }
.places span { display:grid; gap:3px; flex:1; overflow-wrap:anywhere; }
.places strong { color:var(--ink); }
small { color:var(--muted); font-size:14px; font-weight:400; }
.travel-stories,.album { margin-top:35px; scroll-margin-top:100px; }
.travel-stories h2,.album h2 { margin-bottom:18px; }
.stamps { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(145px,100%),1fr)); padding:14px; gap:12px; background:#fffdf7 radial-gradient(#eddcc6 1px, transparent 1px) 0 0 / 15px 15px; }
.stamps a { display:grid; place-items:center; transition:transform .2s; }
.stamps a:nth-child(even) { transform:rotate(9deg); }
.stamps a:hover,.stamps a:focus-visible { transform:scale(1.05); }
@media(max-width:600px) {
  .selected { flex-direction:column; align-items:flex-start; }
  .selected .postmark { align-self:center; }
  .stamps { grid-template-columns:repeat(2,minmax(0,1fr)); gap:5px; padding:10px; }
}
</style>
