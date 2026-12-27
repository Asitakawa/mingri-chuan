<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { myoRooms, type MyoRoom } from '~/utils/myo'

const props = defineProps<{ room: MyoRoom; game?: boolean }>()
const info = myoRooms[props.room]
useHead({ title: info.title + ' · 妙妙屋 · 明日川', meta: [{ name: 'description', content: info.description }] })
</script>
<template>
  <div class="wrap page room-page" :class="['tone-' + info.tone, { game }]">
    <NuxtLink class="more" to="/myo"><ArrowLeft :size="17" aria-hidden="true" />返回妙妙屋</NuxtLink>
    <PageHeading v-bind="info" />
    <div class="panel room-body"><slot /></div>
  </div>
</template>
<style scoped>
.room-page { max-width: 1080px; padding-block: clamp(10px,2.2vw,28px) 60px; }
.more { margin-bottom: 12px; }
.page-heading { margin-bottom: clamp(20px,3vw,32px); }
.room-body { padding: clamp(16px,2.5vw,30px); }
.game { max-width: 680px; }
.game .room-body { background: linear-gradient(to bottom, color-mix(in srgb,var(--soft) 44%,white),white 48%); }
@media(max-width:480px) { .more { margin-bottom: 6px; } }
</style>
