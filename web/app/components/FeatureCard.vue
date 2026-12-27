<script setup lang="ts">
import type { Component } from 'vue'
import { ArrowUpRight } from '@lucide/vue'
defineProps<{ title: string; description: string; icon: Component; to: string; tone: string; index: number }>()
</script>
<template>
  <NuxtLink class="feature-card" :class="'tone-' + tone" :to="to">
    <span class="feature-graphic" aria-hidden="true">
      <component :is="icon" :size="32" :stroke-width="1.7" /><i /><i />
    </span>
    <span class="feature-text"><strong>{{ title }}</strong><span>{{ description }}</span></span>
    <ArrowUpRight class="card-arrow" :size="17" aria-hidden="true" />
  </NuxtLink>
</template>
