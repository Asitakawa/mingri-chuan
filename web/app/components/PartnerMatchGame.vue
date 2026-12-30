<script setup lang="ts">
import { Check, ChevronRight, RotateCcw, ShieldCheck, Sparkles } from '@lucide/vue'

type Trait = 'game' | 'anime' | 'tech' | 'life' | 'humor' | 'talkative' | 'steady' | 'long_form' | 'media' | 'social'
type Choice = { label: string; scores: Partial<Record<Trait, number>> }
type Question = { title: string; hint: string; choices: Choice[] }
type Mode = 'simple' | 'full'
type Profile = { id: string; displayName: string; nickname: string; traits: Record<Trait, number>; styles?: string[]; tagline: string; callout?: string; manual?: boolean }
type PartnerData = { version: number; privacy: string; sourceGroup: string; sourceMessages: number; participantsIncluded: number; profiles: Profile[] }
type Axis = { key: Trait; label: string }

const axes: Axis[] = [
  { key: 'life', label: '日常照顾' }, { key: 'game', label: '游戏搭子' }, { key: 'anime', label: '二次元同频' },
  { key: 'humor', label: '接梗能力' }, { key: 'steady', label: '稳定陪伴' }, { key: 'social', label: '聊天互动' }
]
const q = (title: string, hint: string, choices: Choice[]): Question => ({ title, hint, choices })
const simpleQuestions: Question[] = [
  q('群里有人说“我饿了”，你希望 TA 怎么接？', '日常第一题', [
    { label: '直接问想吃什么，帮你一起点', scores: { life: 2, social: 1 } }, { label: '发一个“吃我”梗，先把气氛整起来', scores: { humor: 2, social: 1 } }, { label: '说“来开黑，赢了就有饭吃”', scores: { game: 2, humor: 1 } }, { label: '分享附近店铺或自己的私藏菜单', scores: { life: 2, steady: 1 } }
  ]),
  q('你熬夜打游戏后，最想看到哪条消息？', '陪伴方式', [
    { label: '“还活着吗，水和药放门口了”', scores: { life: 2, steady: 1 } }, { label: '“最后一把，输了我给你表演节目”', scores: { game: 2, humor: 1 } }, { label: '发来一个新番角色，问你看没看', scores: { anime: 2, social: 1 } }, { label: '认真说晚安，约好明天接着聊', scores: { steady: 2, social: 1 } }
  ]),
  q('群里突然有人发了一张很怪的图，你会？', '群聊现场感', [
    { label: '立刻接一句更怪的', scores: { humor: 2, talkative: 1 } }, { label: '问出处，顺便考据原作', scores: { anime: 2, tech: 1 } }, { label: '把它和频道瑟图一起搬来，留着下次反击', scores: { humor: 2, media: 1 } }, { label: '看完笑一下，再问发图的人今天怎么样', scores: { social: 2, life: 1 } }
  ]),
  q('周末约人，你更想收到哪种邀约？', '把群聊变成现实活动', [
    { label: '晚上一起排位，输的人发红包表情包', scores: { game: 2, humor: 1 } }, { label: '一起看番，看到名场面就暂停吐槽', scores: { anime: 2, social: 1 } }, { label: '找个地方吃饭、散步、随便逛逛', scores: { life: 2, steady: 1 } }, { label: '一起折腾电脑、服务器或小项目', scores: { tech: 2, long_form: 1 } }
  ]),
  q('你发“绷不住了”，你希望对方怎么回？', '接梗温度测试', [
    { label: '“那就别绷了，笑出来”', scores: { humor: 2, social: 1 } }, { label: '发一个精准表情，什么都不用解释', scores: { media: 2, humor: 1 } }, { label: '问清楚发生了什么，陪你把事情捋完', scores: { life: 1, long_form: 2 } }, { label: '讲一个自己的离谱经历把你逗回来', scores: { humor: 2, talkative: 1 } }
  ]),
  q('如果一起玩游戏，你最在意队友哪点？', '游戏搭子筛选', [
    { label: '输了不甩锅，下一把继续', scores: { game: 2, steady: 1 } }, { label: '会研究版本和配装，关键时刻靠谱', scores: { game: 1, tech: 2 } }, { label: '哪怕输也能把语音聊得很热闹', scores: { humor: 2, social: 1 } }, { label: '记得提醒大家喝水和休息', scores: { life: 2, steady: 1 } }
  ]),
  q('你提到最近喜欢的角色，对方最好？', '二次元话题', [
    { label: '认真听你讲设定，还会追问细节', scores: { anime: 2, long_form: 1 } }, { label: '立刻找同人图和表情包来玩', scores: { anime: 1, media: 2 } }, { label: '虽然不懂，但愿意陪你聊', scores: { social: 2, steady: 1 } }, { label: '直接说出一个更离谱的角色来对线', scores: { anime: 1, humor: 2 } }
  ]),
  q('群里有人消失几天后突然出现，你会希望对方？', '长期相处', [
    { label: '一句“回来了就好”，不追问', scores: { steady: 2, life: 1 } }, { label: '先发个梗，把人拉回群聊', scores: { humor: 2, social: 1 } }, { label: '问问最近是不是遇到什么事', scores: { life: 2, social: 1 } }, { label: '丢一个游戏房间号，等你上线', scores: { game: 2, steady: 1 } }
  ]),
  q('你更喜欢哪种聊天节奏？', '最后两题开始收敛', [
    { label: '短句连发，想到什么就发什么', scores: { talkative: 2, humor: 1 } }, { label: '偶尔一长段，把事情讲得明明白白', scores: { long_form: 2, tech: 1 } }, { label: '图片、语音、视频，像在现场', scores: { media: 2, social: 1 } }, { label: '不用天天聊，但每次都能自然接上', scores: { steady: 2, social: 1 } }
  ]),
  q('如果对方成为你的老婆/老公，你最希望得到什么？', '简单测试完成', [
    { label: '一起吃饭、散步，把普通日子过舒服', scores: { life: 2, steady: 1 } }, { label: '一起玩、一起看番，永远有新话题', scores: { game: 1, anime: 2 } }, { label: '每天都有新梗，生活绝不冷场', scores: { humor: 2, talkative: 1 } }, { label: '遇到问题能认真商量，彼此靠得住', scores: { long_form: 1, steady: 2 } }
  ])
]
const fullExtra: Question[] = [
  q('你半夜发“睡不着”，哪种回复最有用？', '全面测试 · 日常照顾', [{ label: '陪你聊到困，再提醒你明天别迟到', scores: { social: 1, life: 2 } }, { label: '给你发一张安静的风景图', scores: { media: 2, steady: 1 } }, { label: '讲个冷笑话，争取把你笑困', scores: { humor: 2, talkative: 1 } }, { label: '认真分析失眠原因，给你一个小方案', scores: { tech: 1, long_form: 2 } }]),
  q('看见群友被奇怪链接骗了，你会？', '全面测试 · 处理麻烦', [{ label: '马上提醒大家别点，再解释风险', scores: { tech: 2, life: 1 } }, { label: '做一张“骗子语录”图发群里', scores: { humor: 2, media: 1 } }, { label: '私聊确认对方有没有损失', scores: { life: 2, steady: 1 } }, { label: '查清楚来源，把证据整理出来', scores: { tech: 2, long_form: 1 } }]),
  q('一起看番时最不能接受什么？', '全面测试 · 作品口味', [{ label: '提前剧透还说“这不算剧透”', scores: { anime: 2, humor: 1 } }, { label: '只看切片，不肯补正片', scores: { anime: 2, long_form: 1 } }, { label: '看到一半突然切去打游戏', scores: { anime: 1, steady: 2 } }, { label: '看完不评价，像没看过一样', scores: { anime: 1, social: 2 } }]),
  q('如果一起养一盆植物，你负责？', '全面测试 · 生活习惯', [{ label: '记浇水时间，按表执行', scores: { steady: 2, tech: 1 } }, { label: '给它拍照，长新叶就发群里', scores: { media: 2, life: 1 } }, { label: '给它起个离谱的名字', scores: { humor: 2, life: 1 } }, { label: '查资料，弄清楚光照和土壤', scores: { tech: 2, long_form: 1 } }]),
  q('你们吵架后，对方最好的第一步是？', '全面测试 · 相处方式', [{ label: '先说“我在，等你想聊再聊”', scores: { steady: 2, social: 1 } }, { label: '发一个很蠢的表情，先让你笑一下', scores: { humor: 2, media: 1 } }, { label: '把事情经过写清楚，逐点讨论', scores: { long_form: 2, tech: 1 } }, { label: '带你出去吃饭，边走边说', scores: { life: 2, steady: 1 } }]),
  q('群友说“这游戏太坐牢了”，你会？', '全面测试 · 游戏日常', [{ label: '“那我们换个轻松的，别折磨自己”', scores: { game: 1, life: 2 } }, { label: '分享自己的坐牢高光，继续整活', scores: { game: 1, humor: 2 } }, { label: '研究攻略，找出下一把的解法', scores: { game: 2, tech: 1 } }, { label: '先陪着玩，输赢都算共同回忆', scores: { game: 2, steady: 1 } }]),
  q('你发了一段很长的吐槽，最希望收到？', '全面测试 · 聊天回应', [{ label: '逐条看完，认真回应重点', scores: { long_form: 2, steady: 1 } }, { label: '先回一句“抱抱”，再慢慢听', scores: { life: 2, social: 1 } }, { label: '截取其中最离谱的一句做成梗图', scores: { humor: 2, media: 1 } }, { label: '给你一个能立刻执行的小办法', scores: { tech: 2, life: 1 } }]),
  q('下雨天临时取消计划，你们会？', '全面测试 · 计划变化', [{ label: '在家看番，把取消变成新计划', scores: { anime: 2, steady: 1 } }, { label: '线上开黑，雨天也要有节目', scores: { game: 2, social: 1 } }, { label: '找附近能躲雨的店，继续吃饭', scores: { life: 2, social: 1 } }, { label: '研究天气和交通，安排下一次', scores: { tech: 1, steady: 2 } }]),
  q('你最想和对方共享哪种群聊瞬间？', '全面测试 · 倒数第二题', [{ label: '半夜突然爆发的连续玩梗', scores: { humor: 2, talkative: 1 } }, { label: '大家一起讨论新番名场面', scores: { anime: 2, social: 1 } }, { label: '临时组队赢下很难的一局', scores: { game: 2, steady: 1 } }, { label: '某个人被照顾到后说“谢谢你们”', scores: { life: 2, steady: 1 } }]),
  q('如果要给老婆/老公发一条群公告，你会写什么？', '全面测试 · 最后一题', [{ label: '今天也要记得吃饭和早点休息', scores: { life: 2, steady: 1 } }, { label: '今晚谁来开黑，速来报名', scores: { game: 2, social: 1 } }, { label: '新番更新了，禁止任何人剧透', scores: { anime: 2, humor: 1 } }, { label: '本群今日份瑟图和笑话已经准备完毕', scores: { humor: 2, talkative: 1 } }])
]
const fullQuestions = [...simpleQuestions, ...fullExtra]
const traitStyles: Record<Trait, string[]> = {
  game: ['game_ranked'], anime: ['anime_lore'], tech: ['tech_tinker'], life: ['care_food'],
  humor: ['meme_reply', 'chaos_absurd'], talkative: ['group_host'], steady: ['health_sleep'],
  long_form: ['long_rant'], media: ['media_forward'], social: ['group_host'],
}
function choiceStyles(choice: Choice) {
  const styles: string[] = []
  const add = (...values: string[]) => values.forEach(value => { if (!styles.includes(value)) styles.push(value) })
  // Explicit wording takes precedence over broad trait names. This gives a
  // "瑟图搬运" answer a different route from a generic media answer, and a
  // "卡池" answer a different route from a generic game answer.
  if (/瑟图|色图|涩图|鉴赏|搬运/.test(choice.label)) add('spicy_forward')
  if (/抽卡|卡池|冥神|大保底|歪/.test(choice.label)) add('card_draw')
  if (/抽象|小妈|孩子|离谱|发癫/.test(choice.label)) add('chaos_absurd', 'roleplay')
  if (/怪|梗|笑|绷|整活|表情包/.test(choice.label)) add('meme_reply')
  if (/研究|逐条|分析|考据|查清|方案|攻略|版本|设定/.test(choice.label)) add('game_analysis', 'long_rant')
  if (/吃饭|外卖|散步|店|菜单/.test(choice.label)) add('care_food')
  if (/水和药|晚安|休息|睡|浇水|提醒/.test(choice.label)) add('health_sleep')
  if (/图|表情|视频|链接|素材|频道|风景/.test(choice.label)) add('media_forward')
  if (/问问|陪你聊|拉回群聊|私聊|一起聊/.test(choice.label)) add('group_host')
  Object.keys(choice.scores).forEach((trait) => (traitStyles[trait as Trait] || []).forEach(style => add(style)))
  return styles
}
const traitKeys: Trait[] = ['game', 'anime', 'tech', 'life', 'humor', 'talkative', 'steady', 'long_form', 'media', 'social']
const { data, error } = await useFetch<PartnerData>('/data/qq-partner-game.json', { key: 'qq-partner-game' })
const phase = ref<'intro' | 'quiz' | 'result'>('intro')
const mode = ref<Mode>('simple')
const questionIndex = ref(0)
const answers = ref<Record<number, Choice>>({})
const sourceGroup = computed(() => data.value?.sourceGroup || '沙雕网友游戏生活聊天群')
const profiles = computed(() => data.value?.profiles ?? [])
const activeQuestions = computed(() => mode.value === 'full' ? fullQuestions : simpleQuestions)
const currentQuestion = computed(() => activeQuestions.value[questionIndex.value]!)
const progress = computed(() => Math.round(((questionIndex.value + 1) / activeQuestions.value.length) * 100))
function candidateScore(profile: Profile) {
  const answered = activeQuestions.value.map((_, index) => answers.value[index]).filter(Boolean) as Choice[]
  if (!answered.length) return 50
  let total = 0
  for (const choice of answered) {
    const desired = Object.fromEntries(traitKeys.map(trait => [trait, 50])) as Record<Trait, number>
    for (const [trait, weight] of Object.entries(choice.scores)) desired[trait as Trait] = 50 + Number(weight) * 16
    const distance = traitKeys.reduce((sum, trait) => sum + ((profile.traits[trait] - desired[trait]) ** 2), 0)
    const traitMatch = Math.max(0, 100 - distance / (traitKeys.length * 55))
    const styles = choiceStyles(choice)
    const primary = styles[0]
    const profileStyles = profile.styles || []
    // The first style is each card's signature. Secondary tags explain the
    // card, but cannot make one broadly tagged profile win every question.
    const styleMatch = primary && profileStyles[0] === primary ? 100 : 0
    total += traitMatch * 0.38 + styleMatch * 0.62
  }
  return total / answered.length
}
const ranked = computed(() => [...profiles.value].map(profile => ({ profile, score: candidateScore(profile) })).sort((a, b) => b.score - a.score || a.profile.id.localeCompare(b.profile.id)))
const winner = computed(() => ranked.value[0]?.profile)
const runnerUps = computed(() => ranked.value.slice(1, 3))
const matchPercent = (score: number) => Math.max(0, Math.min(100, Math.round(score)))
function start(selectedMode: Mode) { mode.value = selectedMode; phase.value = 'quiz'; questionIndex.value = 0; answers.value = {} }
function choose(choice: Choice) { answers.value = { ...answers.value, [questionIndex.value]: choice }; if (questionIndex.value === activeQuestions.value.length - 1) phase.value = 'result'; else questionIndex.value += 1 }
function restart() { phase.value = 'intro'; questionIndex.value = 0; answers.value = {} }
function pointFor(axis: Axis, index: number, value: number) { const angle = -Math.PI / 2 + index * (Math.PI * 2 / axes.length); const radius = 72 * Math.max(0, Math.min(100, value)) / 100; return { x: 120 + Math.cos(angle) * radius, y: 105 + Math.sin(angle) * radius } }
function ringPoints(value: number) { return axes.map((axis, index) => { const point = pointFor(axis, index, value); return `${point.x},${point.y}` }).join(' ') }
function profilePoints(profile: Profile | undefined) { return axes.map((axis, index) => { const point = pointFor(axis, index, profile?.traits[axis.key] || 0); return `${point.x},${point.y}` }).join(' ') }
function labelPoint(index: number) { const angle = -Math.PI / 2 + index * (Math.PI * 2 / axes.length); return { x: 120 + Math.cos(angle) * 93, y: 105 + Math.sin(angle) * 93 } }
function radarSummary(profile: Profile) { return axes.map(axis => `${axis.label} ${profile.traits[axis.key] || 0}`).join(' · ') }
</script>

<template>
  <div class="partner-game">
    <div v-if="error" class="empty-state" role="alert"><strong>群友卡片暂时没有加载好</strong><p>请刷新页面后再试。</p></div>
    <template v-else-if="phase === 'intro'">
      <section class="intro-card"><div class="intro-icon"><Sparkles :size="28" aria-hidden="true" /></div><div><p class="eyebrow">{{ sourceGroup }} · QQ 昵称版</p><h2>测测谁是你的老婆/老公</h2><p class="intro-copy">从群聊里的高活跃代表中选出最多 20 张卡片。根据你的日常选择，算出最适合成为你老婆/老公的群友，再给出两位接近人选。</p></div></section>
      <div class="privacy-note"><ShieldCheck :size="18" aria-hidden="true" /><span>“实名”指 QQ 昵称，不是现实姓名。页面不展示 QQ 号和聊天原句。</span></div>
      <details class="question-preview"><summary>先看看具体试题（简单 10 题 / 全面 20 题）</summary><ol><li v-for="question in simpleQuestions" :key="question.title">{{ question.title }}</li></ol><p>全面测试会在这 10 题后追加 10 道日常题。</p></details>
      <div class="mode-buttons"><button class="btn primary" type="button" @click="start('simple')"><Sparkles :size="17" aria-hidden="true" />简单测试 · 10 题</button><button class="btn ghost" type="button" @click="start('full')">全面测试 · 20 题</button></div>
      <section class="roster" aria-labelledby="roster-title"><div class="roster-heading"><div><h3 id="roster-title">入选群友卡片</h3><p>每张卡都附有六项指标雷达，方便先看风格再开始测试。</p></div><span>{{ profiles.length }} 位高活跃代表</span></div><div class="cards"><article v-for="profile in profiles" :key="profile.id" class="friend-card"><div class="friend-card-copy"><strong>{{ profile.nickname }}</strong><span>{{ profile.manual ? '站长自定义卡' : profile.tagline }}</span><p>{{ profile.callout }}</p></div><svg class="card-radar" viewBox="0 0 240 210" role="img" :aria-label="profile.nickname + '的六项指标雷达图'"><polygon v-for="ring in [25,50,75,100]" :key="ring" class="radar-ring" :points="ringPoints(ring)" /><line v-for="(axis,index) in axes" :key="axis.key" class="radar-axis" x1="120" y1="105" :x2="pointFor(axis,index,100).x" :y2="pointFor(axis,index,100).y" /><polygon class="radar-fill card-radar-fill" :points="profilePoints(profile)" /><circle v-for="(axis,index) in axes" :key="axis.key + '-card-dot'" class="radar-dot" :cx="pointFor(axis,index,profile.traits[axis.key] || 0).x" :cy="pointFor(axis,index,profile.traits[axis.key] || 0).y" r="3" /><text v-for="(axis,index) in axes" :key="axis.key + '-card-label'" class="radar-label" :x="labelPoint(index).x" :y="labelPoint(index).y">{{ axis.label }}</text></svg><p class="card-radar-values">{{ radarSummary(profile) }}</p></article></div></section>
    </template>
    <template v-else-if="phase === 'quiz'"><div class="progress-head"><span>{{ mode === 'simple' ? '简单测试' : '全面测试' }} · 第 {{ questionIndex + 1 }} / {{ activeQuestions.length }} 题</span><span>{{ progress }}%</span></div><div class="progress-track" aria-hidden="true"><i :style="{ width: progress + '%' }" /></div><section class="question-card" :aria-labelledby="'partner-question-' + questionIndex"><p class="eyebrow">老婆/老公选择题</p><h2 :id="'partner-question-' + questionIndex">{{ currentQuestion.title }}</h2><p class="question-hint">{{ currentQuestion.hint }}</p><div class="choices"><button v-for="(choice, index) in currentQuestion.choices" :key="choice.label" class="choice" type="button" @click="choose(choice)"><span class="choice-number">{{ String.fromCharCode(65 + index) }}</span><span>{{ choice.label }}</span><ChevronRight :size="18" aria-hidden="true" /></button></div></section></template>
    <template v-else><section class="result-card"><p class="eyebrow">你的老婆/老公候选结果</p><div class="winner-mark"><Check :size="28" aria-hidden="true" /></div><h2>{{ winner?.nickname || '暂时没有结果' }}</h2><p class="winner-line">最适合成为你的老婆/老公</p><p class="winner-tagline">{{ winner?.tagline }}</p><p class="winner-callout">{{ winner?.callout }}</p><div class="match-score">匹配度 {{ matchPercent(ranked[0]?.score || 0) }} / 100</div><div class="radar-wrap"><svg viewBox="0 0 240 210" role="img" :aria-label="winner?.nickname + '的六项指标雷达图'"><polygon v-for="ring in [25,50,75,100]" :key="ring" class="radar-ring" :points="ringPoints(ring)" /><line v-for="(axis,index) in axes" :key="axis.key" class="radar-axis" x1="120" y1="105" :x2="pointFor(axis,index,100).x" :y2="pointFor(axis,index,100).y" /><polygon class="radar-fill" :points="profilePoints(winner)" /><circle v-for="(axis,index) in axes" :key="axis.key + '-dot'" class="radar-dot" :cx="pointFor(axis,index,winner?.traits[axis.key] || 0).x" :cy="pointFor(axis,index,winner?.traits[axis.key] || 0).y" r="3" /><text v-for="(axis,index) in axes" :key="axis.key + '-label'" class="radar-label" :x="labelPoint(index).x" :y="labelPoint(index).y">{{ axis.label }}</text></svg><div class="score-list"><div v-for="axis in axes" :key="axis.key"><span>{{ axis.label }}</span><strong>{{ winner?.traits[axis.key] || 0 }}</strong></div></div></div><p class="result-explain">这次结果优先看你的答案和群友风格标签是否对得上，再参考六项指标，只是群友游戏里的娱乐结果。</p></section><section v-if="runnerUps.length" class="runner-ups" aria-labelledby="runner-title"><h3 id="runner-title">另外两位接近人选</h3><div v-for="item in runnerUps" :key="item.profile.id" class="runner-row"><span>{{ item.profile.nickname }}</span><span class="runner-tag">{{ item.profile.manual ? '站长自定义卡' : item.profile.tagline }}</span><strong>{{ matchPercent(item.score) }} 分</strong></div></section><button class="btn ghost restart" type="button" @click="restart"><RotateCcw :size="16" aria-hidden="true" />重新测试</button></template>
  </div>
</template>

<style scoped>
.partner-game { max-width: 680px; margin-inline: auto; }.intro-card,.question-card,.result-card { border: 1px solid #dce8f5; border-radius: 22px; background: #ffffffd9; padding: clamp(20px,4vw,34px); box-shadow: 0 9px 32px rgba(34,79,133,.065); }.intro-card { display: grid; grid-template-columns: auto 1fr; gap: 18px; align-items: start; }.intro-icon,.winner-mark { display: grid; place-items: center; width: 60px; height: 60px; border-radius: 20px 26px 19px 25px; color: #2864be; background: #e1efff; transform: rotate(-6deg); }.eyebrow { color: #2864be; font-size: 13px; letter-spacing: .08em; font-weight: 700; }h2 { margin-top: 6px; font-size: clamp(24px,4vw,32px); line-height: 1.4; }.intro-copy,.question-hint,.result-explain { margin-top: 10px; color: var(--copy); font-size: 15px; line-height: 1.85; }.privacy-note { display: flex; align-items: center; gap: 9px; margin: 18px 2px 22px; color: #3f6c63; background: #effaf5; border: 1px solid #cbe9dc; border-radius: 13px; padding: 11px 13px; font-size: 13px; }.question-preview { margin: 0 0 20px; border: 1px dashed #b9d2ec; border-radius: 14px; padding: 10px 14px; color: var(--copy); background: #fbfdff; }.question-preview summary { color: #2864be; font-size: 14px; font-weight: 700; }.question-preview ol { display: grid; gap: 7px; margin: 11px 0 3px 21px; padding: 0; font-size: 13px; line-height: 1.6; }.mode-buttons { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; }.roster { margin-top: 32px; padding-top: 20px; border-top: 1px solid #dce8f5; }.roster-heading { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }.roster-heading h3 { font-size: 18px; }.roster-heading span { color: var(--muted); font-size: 13px; }.cards { display: grid; grid-template-columns: repeat(auto-fill,minmax(145px,1fr)); gap: 8px; padding: 2px; }.friend-card { min-width: 0; display: grid; gap: 3px; padding: 10px 11px; border: 1px solid #dfeaf5; border-radius: 12px; background: #fff; }.friend-card strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; }.friend-card span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #536b85; font-size: 11px; }.start,.restart { margin-inline: auto; }.progress-head { display: flex; justify-content: space-between; color: var(--copy); font-size: 14px; margin-bottom: 8px; }.progress-track { height: 7px; overflow: hidden; border-radius: 10px; background: #e5eef8; margin-bottom: 22px; }.progress-track i { display: block; height: 100%; border-radius: inherit; background: #d987ae; transition: width .25s var(--ease); }.question-card h2 { margin-top: 8px; }.choices { display: grid; gap: 11px; margin-top: 24px; }.choice { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 12px; text-align: left; min-height: 56px; border: 1px solid #d6e4f2; border-radius: 15px; padding: 10px 13px; background: white; color: var(--ink); }.choice:hover,.choice:focus-visible { border-color: #db8fb2; background: #fff5fa; transform: translateX(3px); }.choice-number { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 10px; background: #ffe8f1; color: #b24970; font-weight: 700; }.result-card { text-align: center; background: linear-gradient(150deg,#fff7fb,#fffaf0); }.winner-mark { margin: 4px auto 10px; color: #a46420; background: #fff0c9; transform: rotate(5deg); }.winner-line { color: #b24970; font-weight: 650; margin-top: 5px; }.winner-tagline { margin: 12px auto 0; color: #6f4160; font-weight: 700; }.winner-callout { max-width: 52ch; margin: 10px auto 0; color: var(--copy); line-height: 1.8; }.match-score { display: inline-block; margin-top: 12px; padding: 4px 12px; border-radius: 18px; color: #9d4166; background: #ffe7f0; font-weight: 700; font-size: 13px; }.radar-wrap { display: grid; grid-template-columns: minmax(220px,1fr) minmax(120px,.7fr); align-items: center; gap: 6px; margin: 18px auto 0; max-width: 540px; }.radar-wrap svg { width: 100%; max-height: 250px; overflow: visible; }.radar-ring { fill: none; stroke: #dce5f0; stroke-width: 1; }.radar-axis { stroke: #e6edf5; stroke-width: 1; }.radar-fill { fill: #e89abd80; stroke: #bd5b7c; stroke-width: 2; }.radar-dot { fill: #bd5b7c; stroke: white; stroke-width: 1; }.radar-label { fill: #5c7088; font-size: 9px; text-anchor: middle; dominant-baseline: middle; }.score-list { display: grid; gap: 7px; text-align: left; }.score-list div { display: flex; justify-content: space-between; gap: 8px; color: var(--copy); font-size: 12px; }.score-list strong { color: #b24970; }.result-explain { font-size: 13px; margin-top: 18px; }.runner-ups { margin: 23px 0; padding: 2px 3px; }.runner-ups h3 { font-size: 16px; margin-bottom: 10px; }.runner-row { display: grid; grid-template-columns: 1fr 1.3fr auto; align-items: center; gap: 10px; min-height: 43px; padding: 7px 11px; border-bottom: 1px dashed #dbe7f3; color: var(--copy); font-size: 14px; }.runner-row strong { color: #b24970; font-size: 13px; }.runner-tag { color: #536b85; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }@media(max-width:580px) { .intro-card { grid-template-columns: 1fr; } .intro-icon { width: 48px; height: 48px; } .radar-wrap { grid-template-columns: 1fr; } .radar-wrap svg { width: min(100%,320px); margin-inline: auto; } .score-list { grid-template-columns: repeat(2,1fr); padding-inline: 12px; } .runner-row { grid-template-columns: 1fr auto; gap: 6px; } .runner-tag { grid-column: 1; grid-row: 2; } .runner-row strong { grid-column: 2; grid-row: 1 / span 2; } }
</style>