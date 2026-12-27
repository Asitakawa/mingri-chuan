<script setup lang="ts">
const props = defineProps<{ name: string; date?: string | null; stamp: string }>()
const caption = computed(() => stampNames[props.stamp as keyof typeof stampNames])
</script>

<template>
  <span class="postmark" :class="stamp" :title="name">
    <svg viewBox="0 0 160 160" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <circle cx="80" cy="80" r="76" stroke-width="2.5" />
      <circle cx="80" cy="80" r="71" stroke-width="1.5" stroke-dasharray="1 4" />
      <path d="M18 85Q81 82 142 85M26 112Q82 110 134 112" stroke-width="1.6"/>
      <g stroke-width="2.2">
        <path d="m41 49 2-5 2 5 5 1-5 2-2 5-2-5-5-2zM104 39q3-4 7 0 3-6 8-5"/>
        <circle cx="87" cy="50" r="8" fill="currentColor" opacity=".22" />
        <g v-if="stamp === 'river'">
          <path d="M23 70q14-15 25-10t19 6m30-1q13-12 21-9l16 9M26 73h37q22 0 6-3t16-5h44M82 78q27-3 9-6-11-2 2-3h31M51 78h-8" />
          <path d="M62 60v-9l10-8 9 8v8H62m-4-9 14-11 12 11M68 58v-6h5v6"/>
        </g>
        <g v-else-if="stamp === 'mountain'">
          <path d="m24 74 23-15 6 3 18-24 29 33m-41-17 8 3 5-6 7 5 5-2m6 5 12-12 32 27M33 77h92"/>
          <path d="M45 71h10l-5-10zM105 73h12l-6-14zM49 75v-4m62 6v-4"/>
        </g>
        <g v-else-if="stamp === 'coast'">
          <path d="M25 70q7 5 14 0t14 0 14 0 14 0 14 0 14 0 14 0 12 0M42 77q7 5 14 0t14 0 14 0 14 0 14 0"/>
          <path d="M50 61h51l-7 7H59zm24-3V36L54 57zm6 0h17L80 41zm-6-22 12 2-12 3"/>
        </g>
        <g v-else>
          <path d="m30 62 14-8 13 9v10H33V62m25 11V48l10-8 9 8v25m3 0V59l17-8 15 8v14M101 51V41h6v14m8 3 15 7v8H28M64 56h5m-5 6h5m-5 6h5m21 5V62h9v11m-59-9h6v5h-6z"/>
        </g>
      </g>
    </svg>
    <small>{{ caption }}</small>
    <strong>{{ name }}</strong>
    <time :datetime="date || undefined">{{ day(date) || '到访日期' }}</time>
  </span>
</template>
<style scoped>
.postmark { position:relative; display:block; flex:none; width:min(158px,100%); aspect-ratio:1; transform:rotate(-5deg); color:#1d6198; text-align:center; font-family:'STKaiti','KaiTi',serif; line-height:1.2; container-type:inline-size; }
.city { color:#994231; }
.mountain { color:#226459; }
.coast { color:#3c5098; }
svg { width:100%; height:100%; display:block; }
small,strong,time { position:absolute; left:50%; transform:translate(-50%,-50%); }
small { top:17%; font-size:9cqw; letter-spacing:.22em; padding-left:.22em; }
strong { top:61%; max-width:73%; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:12cqw; }
time { top:78%; font:600 8.3cqw/1.2 ui-monospace,monospace; }
</style>
