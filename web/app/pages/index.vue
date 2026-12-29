<script setup lang="ts">
import { ArrowRight, ChevronDown, LayoutGrid, Waves, Send } from '@lucide/vue'
const { data: config } = useNuxtData<SiteInfo>('site')
const site = computed(() => config.value?.site || defaultSite)
const guide = computed(() => config.value?.guide)
const { data, error, refresh } = await useFetch<PageData<Story>>('/api/timeline', { query: { size: 4 }, retry: 0, timeout: 6000 })
const greeting = ref(false)
const panorama = ref<HTMLElement>()
const animate = ref(false)
let observer: IntersectionObserver | undefined
onMounted(() => {
  if (!panorama.value || !('IntersectionObserver' in window)) return
  observer = new IntersectionObserver(([entry]) => { animate.value = !!entry?.isIntersecting }, { threshold: .1 })
  observer.observe(panorama.value)
})
onBeforeUnmount(() => observer?.disconnect())
useHead(() => ({ title: site.value.name + ' · ' + site.value.signature }))
</script>

<template>
  <div class="home-page">
    <section ref="panorama" class="panorama" aria-labelledby="home-title">
      <div class="water-reflections" :class="{ 'in-view': animate }" aria-hidden="true"><i /><i /></div>
      <div class="wrap panorama-inner">
        <div class="welcome-copy">
          <div class="paper-plane" aria-hidden="true">
            <svg viewBox="0 0 164 47" fill="none">
              <path d="M3 37C55 58 84 4 59 8S48 64 137 16" stroke="currentColor" stroke-width="1.6" stroke-dasharray="4 5" stroke-linecap="round" />
              <path d="M124 9L161 2L144 30L139 17L124 9Z" fill="white" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round" />
              <path d="M139 17L161 2L134 22L134 14" fill="#b1d6ff" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
            </svg>
          </div>
          <h1 id="home-title">{{ site.name }} <span>{{ site.signature }}</span></h1>
          <p class="subtitle">{{ site.subtitle }}</p>
          <p class="site-intro">{{ site.intro }}</p>
          <div class="actions">
            <a class="btn primary" href="#routes"><LayoutGrid :size="18" />探索明日川<ChevronDown :size="15" /></a>
            <NuxtLink class="btn glass" to="/timeline">最近动态<ArrowRight :size="17" /></NuxtLink>
          </div>
        </div>
        <div class="welcome-art" :class="{ 'with-guide': guide?.guide }">
            <img v-if="!guide?.guide" class="home-world-art" src="/art/mascot/mingri-mascot-riverside.webp" alt="" width="1024" height="1536" />
          <button class="welcome-guide" type="button" :aria-label="guide?.name ? '和' + guide.name + '打个招呼' : '打个招呼'"
                  :aria-expanded="greeting" @click="greeting = !greeting" @keydown.esc="greeting = false">
            <img :key="guide?.guide || 'mascot'" :src="guide?.guide || '/art/mascot/mingri-mascot-full.webp'" alt=""
                 @error.once="($event.currentTarget as HTMLImageElement).src = '/art/mascot/mingri-mascot-full.webp'" />
            <span v-if="!guide?.guide">打个招呼</span>
          </button>
          <span v-if="greeting" class="welcome-quote" role="status">{{ guide?.greeting || '下午好！一起去河边走走吗？' }}</span>
        </div>
      </div>
      <svg class="shore" aria-hidden="true" viewBox="0 0 1440 80" preserveAspectRatio="none">
        <path fill="#fff" opacity=".49" d="M0 27Q190 66 390 38T800 38T1190 27T1440 37V80H0Z"/>
        <path fill="var(--paper)" d="M0 38Q230 75 471 47T913 48T1440 26V80H0Z"/>
      </svg>
    </section>
    <section id="routes" class="wrap home-section" aria-labelledby="routes-title">
      <div class="section-title">
        <h2 id="routes-title"><LayoutGrid :size="23" />网站总入口</h2>
        <i />
      </div>
      <div class="feature-grid">
        <FeatureCard v-for="(feature, index) in sections" :key="feature.to" v-bind="feature" :index="index" />
      </div>
    </section>
    <section class="wrap home-section latest" aria-labelledby="latest-title">
      <div class="section-title">
        <h2 id="latest-title"><Waves :size="25" />最近动态</h2>
        <i />
        <NuxtLink class="more" to="/timeline">查看全部<ArrowRight :size="16" /></NuxtLink>
      </div>
      <StoryList v-if="data?.results.length" :items="data.results" nested />
      <EmptyState v-else title="河面还很安静" :failed="!!error" @retry="refresh()" />
      <NuxtLink class="mail-prompt" to="/post-office">
        <Send :size="22" />路过这里，想留句话吗？<strong>写一张明信片<ArrowRight :size="17" /></strong>
      </NuxtLink>
    </section>
  </div>
</template>
