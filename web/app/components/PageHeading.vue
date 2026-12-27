<script setup lang="ts">
import type { Component } from 'vue'
defineProps<{ title: string; description?: string; tone?: string; icon: Component; action?: string }>()
const { isOwner } = useOwner()
</script>
<template>
  <div class="page-heading" :class="'tone-' + (tone || 'blue')">
    <div class="page-icon"><component :is="icon" :size="30" :stroke-width="1.75" /></div>
    <div><h1>{{ title }}</h1><p v-if="description">{{ description }}</p></div>
    <NuxtLink v-if="isOwner && action" class="btn ghost" :to="action">站长编辑</NuxtLink>
    <slot />
  </div>
</template>
