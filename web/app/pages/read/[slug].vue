<script setup lang="ts">
import { ArrowLeft, PencilLine, Link2, MapPin } from '@lucide/vue'
const route = useRoute()
const { isOwner } = useOwner()
const { data, error } = await useFetch<Article>('/api/content/' + encodeURIComponent(String(route.params.slug)), { retry: 0 })
if (!data.value || error.value) throw createError({ statusCode: error.value?.statusCode === 404 ? 404 : 503 })
const back = computed(() => data.value?.kind === 'blog' ? '/blog' : data.value?.kind === 'journal' ? '/journal' : '/timeline')
useHead(() => ({ title: data.value?.title + ' · 明日川' }))
</script>
<template>
  <article v-if="data" class="wrap page story-reader">
    <div class="toolbar">
      <NuxtLink :to="back" class="more"><ArrowLeft :size="17" />{{ back === '/timeline' ? '综合动态' : kindNames[data.kind] }}</NuxtLink>
      <NuxtLink v-if="isOwner" class="btn ghost" :to="'/private?tab=content&id=' + data.id"><PencilLine :size="16" />编辑</NuxtLink>
    </div>
    <h1>{{ data.title }}</h1>
    <div class="meta"><time>{{ day(data.publish_at || data.created_at) }}</time><span v-if="data.category">{{ data.category }}</span><span v-if="data.tags">{{ data.tags }}</span></div>
    <NuxtLink v-if="data.place" class="more" :to="'/map?place=' + data.place.id"><MapPin :size="17" />{{ data.place.name }} · 在足迹地图查看</NuxtLink>
    <div class="prose">
      <img v-if="data.cover && data.kind === 'journal'" :src="data.cover" :alt="data.title" />
      <p v-if="!data.blocks.length && data.summary">{{ data.summary }}</p>
      <StoryBlocks :blocks="data.blocks" />
    </div>
    <a v-if="data.external_source" class="more" :href="data.external_source" target="_blank" rel="noopener noreferrer"><Link2 :size="18" />原文链接</a>
    <NuxtLink v-if="data.title === '2026年7月追番表'" class="btn primary" to="/anime?season=2026-07">查看本季番剧库</NuxtLink>
  </article>
</template>
