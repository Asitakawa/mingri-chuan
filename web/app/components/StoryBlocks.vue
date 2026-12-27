<script setup lang="ts">
defineProps<Pick<Article, 'blocks'>>()
</script>
<template>
  <!-- Only sanitized output from core.render reaches this template. -->
  <template v-for="(block,index) in blocks" :key="index">
    <div v-if="block.html" v-html="block.html" />
    <img v-else-if="block.image" :src="block.image" :alt="block.alt || ''" loading="lazy" />
  </template>
</template>
