<script setup lang="ts">
import { MapPin } from '@lucide/vue'
const props = defineProps<{ points: Pick<Place,'id'|'name'|'x'|'y'>[]; editable?: boolean }>()
const emit = defineEmits<{ select: [id:number]; locate:[x:number,y:number] }>()
const frame = ref<HTMLElement>()
function locate(event: MouseEvent) {
  if (!props.editable || !frame.value) return
  const rect = frame.value.getBoundingClientRect()
  const percent = (position:number,extent:number) => Math.max(0,Math.min(100,Math.round(position / extent * 1000) / 10))
  emit('locate',percent(event.clientX-rect.left,rect.width),percent(event.clientY-rect.top,rect.height))
}
</script>
<template>
  <div ref="frame" class="pinboard" :class="{ editable }" @click="locate">
    <div v-for="point in points" :key="point.id" class="pin" :style="{ left: point.x + '%', top: point.y + '%' }">
      <button v-if="!editable" class="pin-button" type="button" :aria-label="'查看' + point.name" @click.stop="emit('select',point.id)">
        <MapPin :size="30" fill="#fff" :stroke-width="2.4" />
        <span :style="{ transform: 'translateX(' + (point.x > 75 ? '-98%' : point.x < 25 ? '0%' : '-50%') + ')' }">{{ point.name }}</span>
      </button>
      <MapPin v-else class="cursor-pin" :size="28" fill="#fff" />
    </div>
    <slot />
  </div>
</template>
<style scoped>
.pinboard { position: relative; width: 100%; aspect-ratio: 1040/510; margin: 17px 0; background: #eaf4f9 url('/art/sketch.svg') center / 100% 100% no-repeat; border: 6px solid white; border-radius: 24px; box-shadow: var(--shadow), 0 0 0 1px var(--edge); }
.editable { cursor: crosshair; border-width: 4px; }
.pin { position: absolute; width: 0; height: 0; color: #1557b2; }
.pin-button { position: absolute; top: -38px; left: -22px; display: grid; place-items: center; width: 44px; height: 44px; }
.pin-button svg,.cursor-pin { filter: drop-shadow(1px 3px 2px #25477942); }
.pin-button:hover,.pin-button:focus-visible { z-index: 3; color: #9f4226; }
.pin-button span { position: absolute; top: 41px; left: 50%; background: white; color: var(--ink); padding: 4px 11px; border-radius: 12px; line-height: 1.4; font-weight: 600; font-size: 14px; box-shadow: 0 3px 7px #153f7520; max-width: 135px; width: max-content; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cursor-pin { transform: translate(-50%,-97%); pointer-events: none; }
@media(max-width:650px) { .pin-button span { display: none; } .pinboard { border-width: 3px; } }
</style>
