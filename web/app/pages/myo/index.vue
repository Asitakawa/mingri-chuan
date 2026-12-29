<script setup lang="ts">
import { ArrowRight, Gamepad2, WandSparkles, Wrench } from '@lucide/vue'
import { myoRooms } from '~/utils/myo'

const groups = [
  { id: 'tools', name: '小工具', icon: Wrench, rooms: ['text', 'json', 'draw'] },
  { id: 'games', name: '小游戏', icon: Gamepad2, rooms: ['pairs', 'lights', 'partner'] }
] as const
const gameArt = { pairs: '/art/world/myo-panda.webp', lights: '/art/world/myo-expression.webp', partner: '/art/world/journal-chibi-alt.webp' } as const

useHead({ title: '妙妙屋 · 明日川' })
</script>

<template>
  <div class="wrap page myo-index">
    <div class="workshop">
      <PageHeading title="妙妙屋" tone="gold" :icon="WandSparkles" description="放学了，来河边的小屋坐坐吧。" />
      <div class="workshop-art" aria-hidden="true">
        <img class="cottage" src="/art/myo-house.svg" width="360" height="156" alt="" />
        <img class="toy" src="/art/world/myo-toy.webp" width="850" height="938" alt="" />
      </div>
    </div>
    <section v-for="group in groups" :key="group.id" :aria-labelledby="group.id" class="group">
      <div class="section-title">
        <h2 :id="group.id"><component :is="group.icon" :size="23" aria-hidden="true" />{{ group.name }}</h2>
        <i aria-hidden="true" />
      </div>
      <div class="rooms" :class="group.id">
        <NuxtLink v-for="key in group.rooms" :key="key" :to="'/myo/' + key"
                  class="room panel" :class="'tone-' + myoRooms[key].tone">
          <span class="feature-graphic" aria-hidden="true">
            <img v-if="key === 'pairs' || key === 'lights' || key === 'partner'" :src="gameArt[key]" alt="" width="60" height="60" />
            <template v-else><component :is="myoRooms[key].icon" :size="30" :stroke-width="1.8" /><i /><i /></template>
          </span>
          <div>
            <h3>{{ myoRooms[key].title }}</h3>
            <p>{{ myoRooms[key].description }}</p>
          </div>
          <ArrowRight class="arrow" :size="20" aria-hidden="true" />
        </NuxtLink>
      </div>
    </section>
  </div>
</template>

<style scoped>
.myo-index { max-width: 1080px; padding-block: clamp(22px,3vw,40px) 65px; }
.workshop { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); align-items: center; gap: 12px; margin-bottom: 30px; padding: clamp(15px,3vw,30px); border: 1px solid #e8cfab; border-radius: 27px 27px 15px 15px; background: radial-gradient(ellipse at 70% 95%,#e8efcd,transparent 65%), linear-gradient(130deg,#ffe6b7,#fff9e8); }
.page-heading { margin-bottom: 0; }
.workshop-art { display: flex; align-items: end; min-width: 0; gap: 7px; }
.cottage { width: min(69%,340px); height: auto; }
.toy { width: 27%; aspect-ratio: 1/1; height: auto; object-fit: cover; object-position: 50% 36%; border: 4px solid white; border-radius: 50%; transform: rotate(8deg); box-shadow: 0 5px 16px #7652232c; }
.games .feature-graphic img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; border: 3px solid white; }
.group + .group { margin-top: 36px; }
.section-title { margin-bottom: 15px; }
.section-title h2 { font-size: 21px; }
.rooms { display: grid; gap: 18px; grid-template-columns: repeat(3,minmax(0,1fr)); }
.games { grid-template-columns: repeat(2,minmax(0,1fr)); }
.room {
  display: grid; align-items: center; grid-template-columns: auto 1fr auto; gap: 16px;
  background: linear-gradient(120deg,color-mix(in srgb,var(--soft) 45%,white),white 65%);
  padding: 28px 22px; min-height: 142px;
}
.room h3 { font-size: 20px; line-height: 1.4; }
.room p { color: var(--copy); font-size: 14px; margin-top: 6px; text-wrap: balance; }
.arrow { color: var(--tone); transition: transform .2s var(--ease); }
.room:is(:hover,:focus-visible) {
  transform: translateY(-3px); border-color: var(--art);
  box-shadow: 0 10px 30px color-mix(in srgb,var(--art) 23%,transparent);
}
.room:is(:hover,:focus-visible) .arrow { transform: translateX(4px); }
.room:is(:hover,:focus-visible) .feature-graphic { transform: rotate(5deg); }
.room:active { transform: translateY(0); background: var(--soft); }
@media(max-width:1060px) {
  .rooms { gap: 14px; }
  .room { gap: 12px; padding: 20px 16px; }
  .room h3 { font-size: 18px; }
}
@media(min-width:721px) and (max-width:980px) {
  .tools .room { grid-template-columns: 1fr auto; row-gap: 14px; }
  .tools .room div { grid-column: 1 / -1; }
  .tools .arrow { grid-area: 1 / 2; }
}
@media(max-width:720px) {
  .rooms { grid-template-columns: 1fr; gap: 12px; }
  .room { min-height: 96px; padding: 16px; }
  .group + .group { margin-top: 24px; }
  .section-title { margin-bottom: 10px; }
  .section-title h2 { font-size: 19px; }
}
@media(max-width:460px) {
  .page-heading :deep(.page-icon) { display: none; }
  .workshop { grid-template-columns: minmax(0,1fr); }
  .workshop-art { width: 74%; justify-self: end; margin-top: -8px; }
  .feature-graphic { width: 45px; height: 45px; }
  .room p { margin-top: 4px; }
  .room { padding: 14px; }
}
</style>
