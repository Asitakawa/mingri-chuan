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
  <div class="wrap page compact-page">
    <PageHeading :title="config.title" :tone="config.tone" :icon="config.icon" :description="config.desc"
                 :action="'/private?tab=content&kind=' + (section === 'journal' ? 'journal' : 'blog')" />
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
