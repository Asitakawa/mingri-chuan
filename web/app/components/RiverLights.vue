<script setup lang="ts">
import { Lightbulb, RotateCcw, Sparkles } from '@lucide/vue'
const edge = 4
const grid = ref<boolean[]>([])
const initial = ref<boolean[]>([])
const steps = ref(0)
const solved = computed(() => grid.value.length > 0 && grid.value.every(Boolean))
const mode = ref(0)
function flip(board: boolean[], at: number) {
  for (const diff of [0, -edge, edge, -1, 1]) {
    const neighbor = at + diff
    if (neighbor < 0 || neighbor >= edge*edge) continue
    if (Math.abs(diff) === 1 && Math.floor(at/edge) !== Math.floor(neighbor/edge)) continue
    board[neighbor] = !board[neighbor]
  }
}
function deal() {
  const board = Array<boolean>(edge*edge).fill(true)
  const choices = board.map((_,idx)=>idx)
  for (let i=0; i<(mode.value ? 6 : 3); i++) {
    const pick = choices.splice(Math.floor(Math.random()*choices.length),1)[0]!
    flip(board,pick)
  }
  if (board.every(Boolean)) flip(board,0)
  initial.value = board
  retry()
}
function retry() {
  grid.value = [...initial.value]
  steps.value = 0
}
function click(at:number) {
  if (!solved.value) { flip(grid.value,at); steps.value++ }
}
onMounted(deal)
</script>
<template>
  <div class="lights">
    <p>点一盏灯，它和上下左右的灯都会切换。</p>
    <div class="chips">
      <button :aria-pressed="mode === 0" @click="mode = 0;deal()">轻松</button>
      <button :aria-pressed="mode === 1" @click="mode = 1;deal()">挑战</button>
    </div>
    <div class="windows">
      <button v-for="(lit,idx) in grid" :key="idx" type="button" :aria-pressed="lit" :aria-label="'窗灯 ' + (idx+1)"
              :disabled="solved" @click="click(idx)">
        <Lightbulb :size="24" :fill="lit ? '#ffed96' : 'none'" />
      </button>
    </div>
    <p role="status">{{ solved ? '河岸的灯全亮了！' : '已点亮 ' + grid.filter(Boolean).length + ' / 16 盏' }} · {{ steps }} 步</p>
    <div class="actions">
      <button class="btn ghost" @click="retry"><RotateCcw :size="16" />重试</button>
      <button class="btn primary" @click="deal"><Sparkles :size="16" />换一题</button>
    </div>
  </div>
</template>
<style scoped>
.lights { text-align:center; }
p { margin: 0 0 12px; color: var(--copy); font-size: 14px; }
.actions,.chips { justify-content:center; }
.chips { gap: 8px; }
.chips button { min-height: 44px; }
.windows { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 9px; margin: 15px auto; max-width: 284px; min-height: 242px; }
.windows button { aspect-ratio: 1; display:grid; place-items: center; border-radius: 45% 45% 15px 15px; background:#e6eff8; color:#5a7a9a; border:2px solid #d2e3f2; }
.windows button[aria-pressed=true] { background:#fff0c1; color:#a86216; border-color:#ffcb79; box-shadow:0 2px 14px #ffd48770; opacity:1; }
</style>
