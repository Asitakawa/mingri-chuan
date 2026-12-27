<script setup lang="ts">
import { ArrowUpRight, Pin } from '@lucide/vue'
defineProps<{ items: Story[]; journal?: boolean; nested?: boolean }>()
</script>
<template>
  <div :class="journal ? 'journal-grid' : 'story-list'">
    <NuxtLink v-for="item in items" :key="item.id" :to="articleLink(item)" class="story panel">
      <img v-if="item.cover" :src="item.cover" alt="" class="story-cover" loading="lazy" />
      <div class="story-info">
        <div class="meta">
          <Pin v-if="item.is_featured" :size="15" aria-label="推荐" />
          <span>{{ kindNames[item.kind] }}</span>
          <span v-if="item.category">{{ item.category }}</span>
          <time :datetime="item.publish_at || item.created_at">{{ day(item.publish_at || item.created_at) }}</time>
          <span v-if="item.place" class="place-label">{{ item.place.name }}</span>
        </div>
        <component :is="nested ? 'h3' : 'h2'" class="story-title">{{ item.title }}</component><p v-if="item.summary">{{ item.summary }}</p>
      </div>
      <ArrowUpRight :size="20" class="story-arrow" aria-hidden="true" />
    </NuxtLink>
  </div>
</template>
