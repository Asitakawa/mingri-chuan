<script setup lang="ts">
const route = useRoute()
const { checkSession } = useOwner()
const { data } = await useFetch<SiteInfo>('/api/site', { key: 'site', timeout: 4500, retry: 0 })
const site = computed(() => data.value?.site || defaultSite)
const welcome = ref(route.path === '/')
const theme = computed(() => route.path.split('/')[1] || 'home')
onMounted(() => {
  document.documentElement.dataset.interactive = 'yes'
  if (route.path !== '/private') checkSession().catch(() => {})
})
watch(() => route.path, () => { welcome.value = false })
</script>
<template>
  <div class="site-shell" :class="'theme-' + theme">
    <NuxtRouteAnnouncer />
    <IntroSplash v-if="welcome" @complete="welcome = false" />
    <a href="#main" class="skip-link">跳到正文</a>
    <SiteHeader :site="site" />
    <NuxtLoadingIndicator color="#2563eb" :height="3" />
    <main id="main" tabindex="-1"><NuxtPage /></main>
    <footer class="site-footer">
      <div class="wrap">
        <NuxtLink to="/" class="foot-logo"><img src="/art/mascot/mingri-mascot-icon-192.png" alt="" width="36" height="36" />{{ site.name }}</NuxtLink>
        <span>{{ site.subtitle }}</span><span>© {{ new Date().getFullYear() }} {{ site.signature }}</span>
      </div>
    </footer>
  </div>
</template>
