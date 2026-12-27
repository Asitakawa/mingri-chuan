<script setup lang="ts">
import { AudioLines, Pause, Play, VolumeX, Volume2, Wind, X } from '@lucide/vue'
import { riverAudio } from '~/lib/riverAudio'
const labels = ['河岸晚风', '放学后', '晴空汽水']
const track = ref(0)
const ambient = ref(true)
const volume = ref(.32)
const playing = ref(false)
const muted = ref(false)
const autoAmbient = ref(true)
const show = ref(false)
const busy = ref(false)
const issue = ref('')
const area = ref<HTMLElement>()
const trigger = ref<HTMLButtonElement>()
const route = useRoute()
let player: ReturnType<typeof riverAudio> | undefined
let activated = false
function apply() {
  player?.set(muted.value ? 0 : volume.value, track.value === 0 || ambient.value, track.value - 1)
  try {
    localStorage.setItem('river-sound-v1', JSON.stringify({
      volume: volume.value, ambient: ambient.value, track: track.value, muted: muted.value, autoAmbient: autoAmbient.value
    }))
  } catch { /* Sound still works when browser storage is disabled. */ }
}
async function toggle() {
  if (busy.value) return
  activated = true
  issue.value = ''
  busy.value = true
  try {
    player ||= riverAudio()
    if (playing.value) {
      await player.pause()
      playing.value = false
      autoAmbient.value = false
    } else {
      apply()
      await player.resume()
      playing.value = true
      if (!track.value) autoAmbient.value = true
    }
  } catch {
    issue.value = '暂时无法播放声音，请检查浏览器的声音权限。'
  } finally {
    busy.value = false
  }
}
async function startAmbient(event: Event) {
  if (!event.isTrusted || activated || !autoAmbient.value || track.value !== 0 || muted.value || !volume.value
      || area.value?.contains(event.target as Node)) return
  if (event instanceof KeyboardEvent && (event.repeat || event.ctrlKey || event.metaKey || event.altKey ||
      ['Tab', 'Escape', 'Shift', 'Control', 'Meta', 'Alt'].includes(event.key))) return
  activated = true
  busy.value = true
  try {
    player ||= riverAudio()
    apply()
    await player.resume()
    playing.value = true
  } catch { /* The explicit play button remains available when a browser denies playback. */ }
  finally { busy.value = false }
}
watch([volume, ambient, track, muted, autoAmbient], apply)
watch(() => route.fullPath, () => { show.value = false })
function outside(e: Event) {
  if (!area.value?.contains(e.target as Node)) show.value = false
}
function close() {
  show.value = false
  trigger.value?.focus()
}
onMounted(() => {
  document.addEventListener('pointerdown', outside)
  document.addEventListener('focusin', outside)
  document.addEventListener('click', startAmbient)
  document.addEventListener('keydown', startAmbient)
  try {
    const saved = JSON.parse(localStorage.getItem('river-sound-v1') || '{}')
    if (typeof saved.volume === 'number' && saved.volume >= 0 && saved.volume <= 1) volume.value = saved.volume
    if (typeof saved.ambient === 'boolean') ambient.value = saved.ambient
    if (typeof saved.muted === 'boolean') muted.value = saved.muted
    if (typeof saved.autoAmbient === 'boolean') autoAmbient.value = saved.autoAmbient
    if (Number.isInteger(saved.track) && labels[saved.track]) track.value = saved.track
  } catch { /* Keep defaults when old preferences cannot be parsed. */ }
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('focusin', outside)
  document.removeEventListener('click', startAmbient)
  document.removeEventListener('keydown', startAmbient)
  void player?.close()
})
</script>
<template>
  <div ref="area" class="sound-area" @keydown.esc="close">
    <button ref="trigger" class="sound-toggle" type="button" :aria-expanded="show" aria-controls="audio-panel"
            aria-label="声音设置" :class="{ playing: playing && !muted }" @click="show = !show">
      <AudioLines v-if="playing && !muted" :size="20" /><VolumeX v-else :size="19" />
      <span>{{ playing && !muted ? labels[track] : '声音' }}</span>
    </button>
    <section v-show="show" id="audio-panel" class="panel" aria-label="河畔播放器">
      <div class="sound-title">
        <strong>河畔播放器</strong>
        <button class="mini" aria-label="关闭声音设置" @click="close"><X :size="17" /></button>
      </div>
      <div class="tracks">
        <button v-for="(label, i) in labels" :key="label" :aria-pressed="track === i" @click="track = i">{{ label }}</button>
      </div>
      <div class="sound-controls">
        <button type="button" class="btn primary" :aria-label="playing ? '暂停' : '播放'" :disabled="busy" @click="toggle">
          <component :is="playing ? Pause : Play" :size="18" />
        </button>
        <button class="mini" :aria-label="muted ? '取消静音' : '静音'" @click="muted = !muted">
          <component :is="muted || !volume ? VolumeX : Volume2" :size="18" />
        </button>
        <input v-model.number="volume" type="range" min="0" max="1" step="0.01" aria-label="音量" @input="muted = false" />
        <span class="muted">{{ Math.round(volume * 100) }}%</span>
      </div>
      <label v-if="track" class="check"><input v-model="ambient" type="checkbox" /><Wind :size="17" />同时播放河岸晚风</label>
      <label v-else class="check"><input v-model="autoAmbient" type="checkbox" />首次点按时播放河岸晚风</label>
      <p v-if="issue" role="alert" class="problem">{{ issue }}</p>
    </section>
  </div>
</template>
<style scoped>
.sound-area { position: relative; }
.sound-toggle,.sound-title,.sound-controls,.tracks,.mini { display: flex; align-items: center; }
.sound-toggle { gap: 7px; font-size: 14px; font-weight: 600; color: var(--copy); min-height: 44px; padding: 0 9px; justify-content: center; border-radius: 30px; }
.sound-toggle:hover,.sound-toggle.playing,.mini:hover { background: #edf5ff; color: var(--blue); }
#audio-panel { position: absolute; top: calc(100% + 10px); right: -60px; width: min(334px,92vw); padding: 13px 18px 18px; box-shadow: var(--floating); }
.sound-title { justify-content: space-between; }
.mini { width: 40px; height: 40px; border-radius: 50%; justify-content: center; }
.tracks { background: var(--paper); border-radius: 13px; margin: 8px 0 17px; padding: 4px; }
.tracks button { flex: 1; border-radius: 11px; min-height: 40px; font-size: 14px; }
.tracks button[aria-pressed=true] { color: var(--blue-dark); background: white; box-shadow: var(--shadow); font-weight: bold; }
.sound-controls { gap: 7px; }
.sound-controls .primary { width: 44px; padding: 0; }
.sound-controls input { flex: 1; min-width: 55px; width: 100px; }
.sound-controls span { width: 39px; text-align: right; }
.check { margin-top: 8px; }
@media(max-width:900px) {
  .sound-toggle span { display: none; }
  .sound-toggle { width: 44px; }
  #audio-panel { right: -100px; }
}
</style>
