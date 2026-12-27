<script setup lang="ts">
import { Sun, Cloud, Flower2, Leaf, Shell, Umbrella, Waves, RefreshCcw } from '@lucide/vue'
const motifs = [
  { name: '阳光', icon: Sun, color: '#ba6a09' },
  { name: '云朵', icon: Cloud, color: '#466dbc' },
  { name: '花朵', icon: Flower2, color: '#ac436a' },
  { name: '叶子', icon: Leaf, color: '#238269' },
  { name: '贝壳', icon: Shell, color: '#864abc' },
  { name: '雨伞', icon: Umbrella, color: '#ae4832' }
]
const deck = ref<number[]>([])
const opened = ref<number[]>([])
const matched = ref<number[]>([])
const rounds = ref(0)
const resolving = ref(false)
const best = ref(0)
const instructions = '每次翻两张，相同的图案就能配成一对。'
const result = ref(instructions)
let timeout: ReturnType<typeof setTimeout>
function reset() {
  clearTimeout(timeout)
  const order = Array.from({ length:12 },(_, i) => i % 6)
  for (let i = order.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random()*(i+1))
    const item = order[i]!
    order[i] = order[j]!
    order[j] = item
  }
  deck.value = order
  opened.value = []
  matched.value = []
  rounds.value = 0
  resolving.value = false
  result.value = instructions
}
onMounted(() => {
  try { best.value = Number(localStorage.getItem('river-pairs-best') || 0) } catch {}
  reset()
})
onBeforeUnmount(() => clearTimeout(timeout))
const faceUp = (index: number) => opened.value.includes(index) || matched.value.includes(index)
function turn(index: number) {
  if (resolving.value || faceUp(index)) return
  opened.value.push(index)
  if (opened.value.length === 1) {
    result.value = '翻到' + motifs[deck.value[index]!]!.name + '，再选一张。'
    return
  }
  rounds.value++
  const first = opened.value[0]!
  if (deck.value[first] === deck.value[index]) {
    matched.value.push(...opened.value)
    opened.value = []
    result.value = '找到一对！还差 ' + (6 - matched.value.length / 2) + ' 对。'
    if (matched.value.length === 12) {
      result.value = '全部找到了，用了 ' + rounds.value + ' 步！'
      if (!best.value || best.value > rounds.value) {
        best.value = rounds.value
        try { localStorage.setItem('river-pairs-best',String(best.value)) } catch {}
      }
    }
  } else {
    resolving.value = true
    result.value = '两张图案不同，再试试。'
    timeout = setTimeout(() => { opened.value = []; resolving.value = false }, 790)
  }
}
</script>
<template>
  <div class="play">
    <div class="play-meta"><span>已找到 {{ matched.length/2 }} / 6 对</span><span>{{ rounds }} 步</span><span v-if="best">最佳 {{ best }} 步</span></div>
    <div class="pairs">
      <button v-for="(id,index) in deck" :key="index" type="button" :class="{ open:faceUp(index), found:matched.includes(index) }"
              :aria-label="'卡片 ' + (index+1) + (faceUp(index) ? '，' + motifs[id]!.name : '，未翻开')"
              :aria-pressed="faceUp(index)" :aria-disabled="faceUp(index) || resolving" @click="turn(index)">
        <component v-if="faceUp(index)" :is="motifs[id]!.icon" :color="motifs[id]!.color" :size="30" />
        <Waves v-else :size="24" />
      </button>
    </div>
    <p role="status">{{ result }}</p>
    <button type="button" class="btn ghost" @click="reset"><RefreshCcw :size="16" />重新洗牌</button>
  </div>
</template>
<style scoped>
.play { text-align: center; }
.play-meta { display: flex; justify-content: center; flex-wrap: wrap; gap: 4px 16px; color: var(--copy); font-size: 14px; margin-bottom: 20px; }
.pairs { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 10px; min-height: min(278px,52vw); max-width: 365px; margin-inline: auto; }
.pairs button { border: 2px solid white; border-radius: 16px; aspect-ratio: 1; background: repeating-linear-gradient(130deg,#457bd2,#457bd2 5px,#4d85dc 5px,#4d85dc 9px); box-shadow: 0 2px 5px #3669a727; color: white; display: grid; place-items: center; }
.pairs button:hover { transform: translateY(-2px); }
.pairs .open { background: white; border-color: #a1c4fd; }
.pairs .found { background: #f2fff7; border-color: #a8dec1; }
p { font-size: 14px; color: var(--copy); margin: 19px 0 13px; }
</style>
