<script setup lang="ts">
const emit = defineEmits<{ complete: [] }>()
const { data } = useNuxtData<SiteInfo>('site')
const site = computed(() => data.value?.site || defaultSite)
let timer: ReturnType<typeof setTimeout>
let fallback: ReturnType<typeof setTimeout>
const fading = ref(false)
function enter() {
  if (fading.value) return
  fading.value = true
  window.removeEventListener('keydown', enter)
  window.removeEventListener('pointerdown', enter)
  timer = setTimeout(() => emit('complete'), 280)
}
onMounted(() => {
  // The head script may already have received a skip gesture before hydration.
  if (document.documentElement.dataset.entered === 'yes' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    emit('complete')
    return
  }
  window.addEventListener('river:entered', enter, { once: true })
  window.addEventListener('keydown', enter, { once: true })
  window.addEventListener('pointerdown', enter, { once: true })
  fallback = setTimeout(enter, 3800)
})
onBeforeUnmount(() => {
  clearTimeout(timer)
  clearTimeout(fallback)
  window.removeEventListener('river:entered', enter)
  window.removeEventListener('keydown', enter)
  window.removeEventListener('pointerdown', enter)
})
</script>
<template>
  <div class="intro-splash" :class="{ fading }" role="dialog" aria-label="明日川开场动画" aria-modal="true" @click="enter">
    <div class="sun-glow" aria-hidden="true" />
    <div class="intro-title">
      <img class="intro-mascot" src="/art/mascot/mingri-mascot-icon-512.png" alt="" width="96" height="96" />
      <span>{{ site.signature }}</span>
      <strong>{{ site.name }}</strong>
      <p>{{ site.subtitle }}</p>
      <div class="intro-track" aria-hidden="true"><i /></div>
    </div>
    <button type="button" class="skip-intro" @click="enter">按任意键或轻触跳过</button>
  </div>
</template>
<style>
html:has(.intro-splash:not(.fading)):not([data-entered]) { overflow: hidden; }
.intro-splash {
  position: fixed; z-index: 45; inset: 0; display: grid; place-items: center; overflow: hidden;
  background: linear-gradient(175deg,#e7f5ffeb 6%,#fff1e4db 51%,#ffd5b173 80%), url('/art/world/river-evening.webp') center 50% / cover;
  transition: opacity .28s; animation: fallback-out .28s 3.8s forwards;
}
.fading, [data-entered] .intro-splash { opacity: 0; pointer-events: none; }
.sun-glow { position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 46%,#fffef4ea 1%,#fff5df9c 35%,transparent 71%); animation: dawn-light 3.8s ease-out both; }
.intro-title { position: relative; color: #184885; display: grid; justify-items: center; gap: 7px; animation: arrive .9s var(--ease) both; text-align: center; }
.intro-mascot { width: clamp(62px, 10vw, 96px); height: clamp(62px, 10vw, 96px); object-fit: contain; filter: drop-shadow(0 9px 13px #244b7628); animation: mascot-float 3.8s ease-in-out both; }
.intro-title > span { font: 600 45px/1.15 var(--hand); transform: rotate(-6deg); color: #265fa9; }
.intro-title strong { font: 600 clamp(65px,12vw,130px)/1.23 'STXingkai','KaiTi','Noto Serif SC',serif; letter-spacing: .06em; }
.intro-title p { font-size: clamp(15px,2.5vw,22px); color: #1c3a5e; font-weight: 600; letter-spacing: .04em; }
.intro-track { margin-top: 30px; height: 3px; width: 168px; border-radius: 3px; background: #ffffffb0; }
.intro-track i { display: block; background: #3275d1; height: 100%; transform-origin: left; animation: fill-track 3.7s linear both; }
.skip-intro { position: absolute; bottom: 9%; color: white; border: 1px solid #ffffffbc; border-radius: 30px; min-height: 46px; padding: 8px 22px; background: #20487dd9; letter-spacing: .05em; font-size: 14px; }
@keyframes fill-track { from { transform: scaleX(.01) } to { transform: scaleX(1) } }
@keyframes dawn-light { from { transform: translateY(16%); opacity: .64 } to { transform: translateY(0); opacity: 1 } }
@keyframes arrive { from { transform: translateY(18px); opacity: 0 } to { transform: translateY(0); opacity: 1 } }
@keyframes mascot-float { from { transform: translateY(12px) scale(.9); opacity: 0 } 24% { opacity: 1 } to { transform: translateY(0) scale(1); opacity: 1 } }
@keyframes fallback-out { to { opacity: 0; visibility: hidden; pointer-events: none; } }
@media(max-width:760px) {
  .intro-splash { background-image: linear-gradient(175deg,#e7f5ffeb 6%,#fff1e4db 51%,#ffd5b173 80%), url('/art/world/river-evening-mobile.webp'); }
}
@media(prefers-reduced-motion:reduce) { .intro-splash { display: none; } }
</style>
