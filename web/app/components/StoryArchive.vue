<script setup lang="ts">
import { Camera, BookOpenText, Waves, Search } from '@lucide/vue'
const props = defineProps<{ section: 'blog' | 'journal' | 'timeline' }>()
const config = {
  blog: { title: '个人博客', desc: '长一点的感想，喜欢的作品，还有值得反复翻看的笔记。', icon: BookOpenText, tone: 'blue' },
  journal: { title: '生活手记', desc: '一张照片，一段今天想留下的话。', icon: Camera, tone: 'peach' },
  timeline: { title: '综合动态', desc: '手记、博客、追番感想和旅行记录，按发布时间排列。', icon: Waves, tone: 'sky' }
}[props.section]
const page = ref(1)
const kind = ref('')
const keyword = ref('')
const query = ref('')
const size = 10
const filters = { '': '全部', journal: '手记', blog: '博客', anime: '追番', travel: '旅行' }
let searchDebounce: ReturnType<typeof setTimeout>
watch(keyword, value => {
  clearTimeout(searchDebounce)
  searchDebounce = setTimeout(() => { page.value = 1; query.value = value.trim() }, 220)
})
onBeforeUnmount(() => clearTimeout(searchDebounce))
const { data, error, status, refresh } = await useFetch<PageData<Story>>('/api/' + props.section, {
  query: { q: query, kind, page, size }, retry: 0
})
useHead({ title: config.title + ' · 明日川' })
</script>

<template>
  <div class="wrap page compact-page archive" :class="'archive-' + section">
    <div class="archive-heading">
      <PageHeading :title="config.title" :tone="config.tone" :icon="config.icon" :description="config.desc"
                   :action="'/private?tab=content&kind=' + (section === 'journal' ? 'journal' : 'blog')" />
      <div v-if="section === 'journal'" class="journal-stickers" aria-hidden="true">
        <img src="/art/world/journal-chibi.webp" alt="" width="1205" height="1415" />
        <img src="/art/world/journal-chibi-alt.webp" alt="" width="1125" height="1158" />
      </div>
      <img v-else-if="section === 'blog'" class="blog-portrait" src="/art/world/blog-character.webp" alt="" width="824" height="1200" />
    </div>
    <div class="toolbar">
      <div v-if="section === 'timeline'" class="chips">
        <button v-for="(label, id) in filters" :key="id" :aria-pressed="kind === id" @click="kind = id; page = 1">{{ label }}</button>
      </div>
      <label class="search">
        <Search :size="18" /><input v-model="keyword" type="search" :aria-label="'搜索' + config.title" maxlength="100" placeholder="搜索标题、摘要或标签" />
      </label>
      <span v-if="data" class="muted">共 {{ data.count }} 条</span>
    </div>
    <div :aria-busy="status === 'pending'">
      <StoryList v-if="data?.results.length" :items="data.results" :journal="section === 'journal'" />
      <EmptyState v-else :failed="!!error" :title="query || kind ? '没有找到匹配的记录' : '还没有公开记录'"
                  :note="query || kind ? '换个关键词，或者清除筛选。' : '下一条公开记录会出现在这里。'" @retry="refresh()">
        <button v-if="query || kind" class="btn ghost" @click="keyword = ''; kind = ''; page = 1">清除筛选</button>
      </EmptyState>
      <Pager v-if="data" v-model="page" :size="size" :total="data.count" />
    </div>
  </div>
</template>
<style scoped>
.archive-heading { display: flex; align-items: center; gap: clamp(14px, 4vw, 38px); justify-content: space-between; }
.archive-journal .archive-heading {
  position: relative; isolation: isolate; min-height: 230px; padding: 24px clamp(18px,4vw,46px); border: 1px solid #e8c9aa; border-radius: 8px 24px 20px 8px;
  background: repeating-linear-gradient(0deg,transparent 0 27px,#ebcfb64d 27px 28px), linear-gradient(105deg,#fff0dd,#fffaf2 66%); box-shadow: 0 8px 24px #8d532717;
}
.archive-journal .archive-heading::before { content: ''; position: absolute; z-index: -1; inset: 0 auto 0 13px; border-left: 1px solid #eeb1a1; }
.archive-journal .page-heading, .archive-blog .page-heading { margin-bottom: 0; min-width: 0; flex: 1; }
.archive-journal :deep(h1) { color: #633c35; font-family: 'STKaiti', KaiTi, 'Noto Serif SC', serif; font-size: clamp(30px, 5vw, 50px); }
.journal-stickers { display: flex; align-items: center; isolation: isolate; flex: 0 0 min(40%, 286px); justify-content: center; }
.journal-stickers img { width: 53%; height: auto; background: white; border: 5px solid #fff; border-radius: 12px; box-shadow: 0 6px 14px #75512f27; transform: rotate(-7deg); }
.journal-stickers img + img { transform: rotate(10deg); margin-left: -8%; margin-top: 10%; }
.archive-journal :deep(.story) { border-radius: 9px 17px 9px 17px; background: #fffbf3; border-color: #eedbc9; }
.archive-blog { max-width: 895px; }
.archive-blog .archive-heading { padding: 12px clamp(4px,2vw,20px) 24px; min-height: 220px; border-bottom: 1px solid #cbd5e4; }
.archive-blog :deep(h1) { color: #223653; font-family: 'Noto Serif SC', 'Songti SC', SimSun, serif; font-size: clamp(30px, 5vw, 51px); }
.archive-blog :deep(.page-icon) { display: none; }
.blog-portrait { flex: 0 0 auto; width: clamp(87px, 18vw, 155px); height: clamp(109px, 24vw, 182px); object-fit: cover; object-position: center 15%; border: 1px solid #c7d4e8; padding: 4px; background: white; }
.archive-blog :deep(.story) { border: 0; border-bottom: 1px solid #dbe3ee; box-shadow: none; background: transparent; border-radius: 0; }
.archive-blog :deep(.story-title) { font-family: 'Noto Serif SC', 'Songti SC', SimSun, serif; }
.archive-timeline :deep(.story-list) { border-left: 2px solid #c3dcf3; padding-left: clamp(8px, 2vw, 22px); }
@media (max-width: 620px) {
  .archive-journal .archive-heading { min-height: 155px; padding-inline: 20px 12px; }
  .archive-journal :deep(.page-icon) { display: none; }
  .archive-blog .archive-heading { min-height: 150px; }
}
</style>
