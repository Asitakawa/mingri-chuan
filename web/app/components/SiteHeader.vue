<script setup lang="ts">
import { House, LayoutGrid, Waves, Mail, Menu, X, UserRound, ChevronDown } from '@lucide/vue'
defineProps<{ site: Site }>()
const route = useRoute()
const { isOwner } = useOwner()
const open = ref(false)
const root = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()
const nav = [
  { to: '/', label: '首页', icon: House },
  { to: '/timeline', label: '动态', icon: Waves },
  { to: '/post-office', label: '留言', icon: Mail }
]
function close() {
  if (open.value) {
    open.value = false
    trigger.value?.focus()
  }
}
function outside(e: Event) {
  if (!root.value?.contains(e.target as Node)) open.value = false
}
watch(() => route.fullPath, () => { open.value = false })
onMounted(() => {
  document.addEventListener('pointerdown', outside)
  document.addEventListener('focusin', outside)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('focusin', outside)
})
</script>
<template>
  <header class="site-header">
    <div class="wrap head-inner">
      <NuxtLink to="/" class="logo" :aria-label="site.name + ' ' + site.signature + '，返回首页'">
        <img src="/art/mascot/mingri-mascot-icon-192.png" alt="" width="48" height="48" />
        <strong>{{ site.name }}</strong><span>{{ site.signature }}</span>
      </NuxtLink>
      <nav ref="root" class="head-nav" aria-label="主要导航" @keydown.esc="close">
        <NuxtLink v-for="item in nav" :key="item.to" class="nav-item" :to="item.to">
          <component :is="item.icon" :size="17" aria-hidden="true" />{{ item.label }}
        </NuxtLink>
        <button ref="trigger" class="nav-item menu-toggle" type="button" aria-label="总入口" :aria-expanded="open"
                aria-controls="entry-menu" @click="open = !open">
          <LayoutGrid class="desktop-icon" :size="17" /><span>总入口</span><ChevronDown class="desktop-icon" :size="14" />
          <component :is="open ? X : Menu" class="mobile-icon" :size="22" />
        </button>
        <div v-show="open" id="entry-menu" class="entry-menu panel">
          <NuxtLink class="menu-overview" to="/#routes" @click="open = false"><LayoutGrid :size="17" />网站总入口</NuxtLink>
          <NuxtLink v-for="item in sections" :key="item.to" :to="item.to" :class="'tone-' + item.tone" @click="open = false">
            <component :is="item.icon" :size="18" />{{ item.title }}
          </NuxtLink>
          <NuxtLink to="/timeline" @click="open = false"><Waves :size="18" />综合动态</NuxtLink>
          <NuxtLink to="/private" @click="open = false"><UserRound :size="18" />站长入口</NuxtLink>
        </div>
      </nav>
      <div class="header-end">
        <AudioDock />
        <NuxtLink class="owner-link" to="/private" :aria-label="isOwner ? '站长工作台' : '站长入口'">
          <UserRound :size="17" /><span>{{ isOwner ? '工作台' : '站长入口' }}</span>
        </NuxtLink>
      </div>
    </div>
  </header>
</template>
