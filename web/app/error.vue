<script setup lang="ts">
import type { NuxtError } from '#app'
const props = defineProps<{ error: NuxtError }>()
const missing = computed(() => props.error.statusCode === 404)
useHead({ title: '明日川 · 稍作停留' })
</script>
<template>
  <main class="wrap page empty-state">
    <img src="/art/mascot/mingri-mascot-icon-192.png" alt="" width="94" height="94" />
    <h1>{{ missing ? '这里还没有公开的内容' : '暂时没能打开这一页' }}</h1>
    <p>{{ missing ? '请检查链接，或去首页看看其他记录。' : '可以稍等一会儿再试。' }}</p>
    <button class="btn primary" @click="clearError({ redirect: '/' })">返回明日川</button>
  </main>
</template>
