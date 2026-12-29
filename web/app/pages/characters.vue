<script setup lang="ts">
import { Heart, ExternalLink, Sparkles, PencilLine, Search, MailOpen } from '@lucide/vue'
const page = ref(1)
const size = 18
const { isOwner } = useOwner()
const query = ref('')
const keyword = ref('')
let searchTimer: ReturnType<typeof setTimeout>
watch(query, value => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => { page.value = 1; keyword.value = value.trim() }, 220)
})
onBeforeUnmount(() => clearTimeout(searchTimer))
const { data, error, refresh, status } = await useFetch<PageData<Character> & { has_public:boolean }>('/api/characters', {
  query:{page,size,q:keyword},retry:0
})
const chosen = ref<number>()
const saying = ref(false)
const keepsakeOpen = ref(false)
const house: Character = {
  id: -1, name: '明日川', work: '明日川的原创形象', avatar: '/art/mascot/mingri-mascot-full.webp',
  greeting: '欢迎来明日川，今天过得怎么样？', personal_note:'在河边等一封新的明信片。',
  source_url:'', source_key:'', source_summary:'', is_home_guide:false, is_favorite:false, is_public:true,
  keepsake:'如果今天有件想记住的小事，可以写在明信片上。'
}
const guest: Character = {
  ...house, id:0, name:'小栗帽', work:'赛马娘 Pretty Derby', avatar:'/art/world/blog-character.webp',
  greeting:'一起去河边走走吗？', personal_note:'', keepsake:'', source_url:'https://zh.moegirl.org.cn/%E5%B0%8F%E6%A0%97%E5%B8%BD'
}
const shown = computed(() => {
  if (!data.value || error.value) return []
  const extras = data.value.has_public ? [house] : [guest, house]
  const matches = extras.filter(c => (c.name + ' ' + c.work).toLowerCase().includes(keyword.value.toLowerCase()))
  return [...data.value.results, ...(page.value === 1 ? matches : [])]
})
const current = computed(() => shown.value.find(c => c.id === chosen.value) || shown.value[0])
function select(id: number) { saying.value = false; keepsakeOpen.value = false; chosen.value = id }
watch([page,query], () => { saying.value = false; keepsakeOpen.value = false; chosen.value = undefined })
watch(saying, open => { if (!open) keepsakeOpen.value = false })
useHead({title:'角色收藏馆 · 明日川'})
</script>
<template>
  <div class="wrap page compact-page">
    <div class="gallery-masthead">
      <PageHeading title="角色收藏馆" :icon="Heart" description="选一张角色卡，读读简介，和喜欢的角色打声招呼。" tone="rose" action="/private?tab=characters" />
      <div class="gallery-portraits" aria-hidden="true">
        <img src="/art/mascot/mingri-mascot-full.webp" alt="" width="1024" height="1536" />
        <img src="/art/mascot/mingri-mascot-sunset.webp" alt="" width="1024" height="1536" />
      </div>
    </div>
    <div class="toolbar">
      <label class="search"><Search :size="16" /><input v-model="query" type="search" maxlength="100" aria-label="搜索角色或作品" placeholder="搜索所有角色或作品" /></label>
      <div class="picks">
        <button v-for="c in shown" :key="c.id" :aria-pressed="c.id === current?.id" @click="select(c.id)">
          <img :src="c.avatar || '/art/mascot/mingri-mascot-icon-192.png'" alt="" />{{ c.name }}
        </button>
      </div>
    </div>
    <p v-if="status === 'pending' && !current" role="status" class="muted">正在查找角色…</p>
    <article v-else-if="current && !error" class="profile panel">
      <div class="portrait" :class="{ fixed:current.id === -1 }">
        <img :src="current.avatar || '/art/mascot/mingri-mascot-icon-192.png'" :alt="current.name" />
        <p v-if="saying" class="bubble" role="status">{{ current.greeting || '很高兴见到你。' }}</p>
      </div>
      <div class="details">
        <p class="overline">{{ current.work }}</p>
        <h2>{{ current.name }}<Heart v-if="current.is_favorite" :size="21" fill="#f8bbcf" color="#ad4262" aria-label="特别喜欢" /></h2>
        <p v-if="current.is_home_guide" class="overline">首页看板角色</p>
        <p v-if="current.source_summary" class="bio">{{ current.source_summary }}</p>
        <blockquote v-if="current.personal_note">{{ current.personal_note }}</blockquote>
        <a v-if="current.source_url" :href="current.source_url" class="more" target="_blank" rel="noreferrer noopener">
          {{ current.source_url.includes('zh.moegirl.org.cn/') ? '萌娘百科' : '资料来源' }}
          <span v-if="current.source_key?.startsWith('moegirl:')">· 修订 {{ current.source_key.split(':')[2] }}</span>
          <ExternalLink :size="14" />
        </a>
        <div class="actions">
          <button class="btn primary" :aria-pressed="saying" @click="saying = !saying"><Sparkles :size="17" />{{ saying ? '收起问候' : '打个招呼' }}</button>
          <button v-if="saying && current.keepsake" type="button" class="btn ghost" :aria-expanded="keepsakeOpen"
                  @click="keepsakeOpen = !keepsakeOpen"><MailOpen :size="17" />{{ keepsakeOpen ? '收起小纸条' : '打开小纸条' }}</button>
          <NuxtLink v-if="isOwner && current.id > 0" class="btn ghost" :to="'/private?tab=characters&id=' + current.id"><PencilLine :size="15" />编辑角色</NuxtLink>
        </div>
        <div v-if="saying && keepsakeOpen && current.keepsake" class="keepsake">
          <p role="status">{{ current.keepsake }}</p>
          <NuxtLink v-if="current.id === -1" to="/post-office" class="more">去明信片墙</NuxtLink>
        </div>
      </div>
    </article>
    <EmptyState v-else title="没有找到对应的角色" :failed="!!error" @retry="refresh()">
      <button v-if="query" class="btn ghost" @click="query = ''">清除搜索</button>
    </EmptyState>
    <Pager v-if="data" v-model="page" :size="size" :total="data.count" />
  </div>
</template>
<style scoped>
.gallery-masthead { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, .64fr); align-items: center; gap: 14px; padding: 16px clamp(16px, 3vw, 30px); background: #fff6f9; border: 1px solid #edcfdd; border-radius: 23px; }
.gallery-masthead .page-heading { margin: 0; }
.gallery-portraits { display: grid; grid-template-columns: 1fr 1.1fr; align-items: center; gap: 10px; }
.gallery-portraits img { width: 100%; height: clamp(90px, 15vw, 173px); object-fit: cover; object-position: 50% 22%; border: 4px solid #fff; box-shadow: 0 7px 13px #93597631; border-radius: 12px; transform: rotate(-4deg); }
.gallery-portraits img + img { height: clamp(82px, 12vw, 144px); object-position: 53% 48%; transform: rotate(5deg); }
@media(max-width:620px) {
  .gallery-masthead { grid-template-columns: minmax(0,1fr); }
  .gallery-portraits { width: min(100%, 240px); justify-self: end; }
  .gallery-portraits img { height: 110px; }
}
.picks,.picks button,.details h2 { display: flex; align-items: center; gap: 9px; }
.picks { flex-wrap: wrap; max-width: 100%; }
.picks button { max-width: 100%; overflow-wrap: anywhere; }
.picks button { border: 1px solid var(--edge); border-radius: 25px; min-height: 44px; padding: 4px 15px 4px 6px; background: #fff; font-size: 14px; }
.picks img { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; object-position: center 15%; }
.picks button[aria-pressed=true] { border-color: #76a8f9; background: #edf4ff; color: #204f9c; }
.profile { display: grid; grid-template-columns: .9fr 1.1fr; overflow: hidden; }
.portrait { position: relative; display: grid; place-items: center; background: linear-gradient(140deg,#cde8ff,#f9f5fa 50%,#ffe0cd); min-height: 380px; }
.portrait>img { width: 100%; height: 100%; max-height: 530px; object-fit: contain; }
.fixed>img { width: 52%; }
.details { align-self: center; padding: clamp(25px,4vw,50px); min-width: 0; }
.details h2 { font-size: clamp(27px,4vw,43px); margin-block: 6px 10px; }
.overline { color: #436994; font-size: 15px; }
.bio,blockquote { white-space: pre-wrap; color: var(--copy); margin: 18px 0; line-height: 1.85; overflow-wrap: anywhere; }
blockquote { border-left: 3px solid #feae8a; padding: 1px 0 1px 15px; }
.actions { margin-top: 28px; }
.bubble { position: absolute; bottom: 5%; left: 8%; right: 8%; background: #fffffff2; padding: 15px 20px; border-radius: 4px 16px 16px; box-shadow: var(--floating); font-size: 15px; }
.keepsake { margin-top:17px; padding:14px 18px; border:1px solid #f0dec6; border-radius:5px 15px 15px 15px; background:#fff9ea; color:#63492d; overflow-wrap:anywhere; white-space:pre-wrap; }
@media(max-width:690px) {
  .profile { grid-template-columns: minmax(0,1fr); }
  .portrait { min-height: 290px; }
  .portrait>img { max-height: 345px; }
}
</style>
