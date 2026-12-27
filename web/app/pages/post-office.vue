<script setup lang="ts">
import { Mail, Send, RotateCw, Feather, Check, PencilLine } from '@lucide/vue'
const page = ref(1)
// Guests and the signed-in owner share the wall. A logged-in write needs the session CSRF token.
const { change: submitCard } = useOwner()
const size = 12
const { data, error, refresh } = await useFetch<PageData<Postcard>>('/api/postcards', {
  query: { page, size }, retry: 0
})
const nickname = ref('')
const message = ref('')
const style = ref<keyof typeof cardStyles>('sunset-blue')
const sending = ref(false)
const sent = ref(false)
const issue = ref('')
const flipped = ref<number[]>([])

function turn(id: number) {
  if (flipped.value.includes(id)) flipped.value = flipped.value.filter(value => value !== id)
  else flipped.value.push(id)
}
async function send() {
  if (sending.value || !nickname.value.trim() || !message.value.trim()) return
  issue.value = ''
  sending.value = true
  try {
    await submitCard<Postcard>('/api/postcards', 'POST', {
      nickname: nickname.value.trim(), message: message.value.trim(), template_key: style.value
    })
    nickname.value = message.value = ''
    sent.value = true
  } catch (err) { issue.value = messageFrom(err, '明信片没有寄出，内容已保留，请稍后再试。') }
  finally { sending.value = false }
}
useHead({ title: '明信片墙 · 明日川' })
</script>
<template>
  <div class="wrap page compact-page">
    <PageHeading title="明信片墙" :icon="Mail" description="寄一张明信片给我。留言审核后公开，翻到背面就能看到回信。" tone="sky" action="/private?tab=postcards" />
    <form class="letter panel" :data-card="style" @submit.prevent="send">
      <div class="sight">
        <span class="postmark">明日川</span>
        <span class="script">Dear Asitakawa,</span>
        <div class="card-picks" aria-label="选择卡面">
          <button v-for="(name,k) in cardStyles" :key="k" type="button" :aria-pressed="style === k" @click="style = k">{{ name }}</button>
        </div>
      </div>
      <div v-if="sent" class="posted" role="status">
        <Check :size="32" /><h2>已寄出，等待审核</h2>
        <p>审核通过后，你可以在下面的留言里找到它。</p>
        <button type="button" class="btn ghost" @click="sent = false">再写一张</button>
      </div>
      <div v-else class="letter-fields">
        <label class="field">署名<input v-model="nickname" maxlength="40" required placeholder="怎么称呼你？" autocomplete="nickname" /></label>
        <label class="field">留言<textarea v-model="message" rows="4" required maxlength="500" placeholder="最近在看哪部动画？今天过得怎么样？" /></label>
        <div class="fine-print"><span>请勿留下电话、地址等私人信息</span><span>{{ message.length }} / 500</span></div>
        <p v-if="issue" class="problem" role="alert">{{ issue }}</p>
        <button class="btn primary" type="submit" :disabled="sending || !nickname.trim() || !message.trim()">
          <Send :size="16" />{{ sending ? '寄送中…' : '寄出明信片' }}
        </button>
      </div>
    </form>
    <div class="toolbar">
      <h2>收到的明信片</h2>
      <button class="more" @click="refresh()"><RotateCw :size="15" />刷新</button>
    </div>
    <div v-if="data?.results.length" class="wall">
      <article v-for="card in data.results" :key="card.id" :data-card="card.template_key" class="postcard panel" :class="{ back: flipped.includes(card.id) }">
        <div v-if="flipped.includes(card.id)" class="face">
          <h3><Feather :size="19" />给 {{ card.nickname }} 的回信</h3>
          <p>{{ card.reply || '还没有收到回信。' }}</p>
          <small v-if="card.reply">Asitakawa · {{ day(card.replied_at) }}</small>
        </div>
        <div v-else class="face">
          <h3><PencilLine :size="19" />{{ card.nickname }}</h3>
          <p>{{ card.message }}</p>
          <time>{{ day(card.created_at) }}</time>
        </div>
        <button type="button" class="more" :aria-pressed="flipped.includes(card.id)" @click="turn(card.id)">
          <RotateCw :size="16" />{{ flipped.includes(card.id) ? '翻回正面' : card.reply ? '翻面读回信' : '看看背面' }}
        </button>
      </article>
    </div>
    <EmptyState v-else title="还没有公开的明信片" :failed="!!error" @retry="refresh()" />
    <Pager v-if="data" v-model="page" :total="data.count" :size="size" />
  </div>
</template>
<style scoped>
[data-card] { --card: #ebf6ff; --light: #b5d9ff; --stamp: #315c98; }
[data-card=peach] { --card: #fff3eb; --light: #ffba88; --stamp: #8a472a; }
[data-card=mint] { --card: #ecfcf6; --light: #a1ead1; --stamp: #276452; }
.letter { display: grid; grid-template-columns: .8fr 1.2fr; overflow: hidden; margin-bottom: 50px; }
.sight { position: relative; display: grid; align-content: space-between; justify-items: center; gap: 48px; padding: 30px 22px; background: linear-gradient(to bottom,var(--card),var(--light),#c3d7ed); color: var(--stamp); }
.postmark { justify-self: start; font-size: 14px; border: 1px solid currentColor; display: grid; place-content: center; width: 76px; height: 76px; border-radius: 50%; transform: rotate(-12deg); letter-spacing: .13em; outline: 1px dashed; outline-offset: 3px; }
.script { font: 600 35px var(--hand); transform: rotate(-7deg); text-shadow: 0 1px 2px white; }
.card-picks { display: flex; gap: 4px; border-radius: 20px; padding: 5px; background: white; }
.card-picks button { font-size: 14px; padding: 8px 14px; color: var(--ink); border-radius: 17px; min-height: 40px; }
.card-picks button[aria-pressed=true] { background: var(--stamp); color: white; }
.letter-fields,.posted { padding: clamp(22px,4vw,36px); display: grid; gap: 14px; align-content: center; }
.letter-fields .primary { justify-self: end; }
.fine-print { font-size: 12px; margin-top: -6px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; }
.posted { text-align: center; justify-items: center; }
.posted svg { color: #26806c; }
.wall { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 22px; }
.postcard { display: flex; flex-direction: column; justify-content: space-between; align-items: start; min-height: 230px; padding: 26px 28px 14px; background: linear-gradient(147deg,var(--card),#fff); border-top: 5px solid var(--light); }
.postcard.back { background: #fffdf8; }
.face { width: 100%; }
.face h3 { display: flex; align-items: center; gap: 10px; font-size: 17px; color: var(--stamp); }
.face p { margin: 14px 0; white-space: pre-wrap; line-height: 2; background: repeating-linear-gradient(transparent 0 31px,#b3d2ef60 31px 32px); }
.face time,.face small { display: block; font-size: 13px; text-align: right; color: var(--muted); }
@media(max-width:760px) {
  .letter,.wall { grid-template-columns: 1fr; }
  .letter { margin-bottom: 25px; }
  .sight { gap: 15px; padding: 18px 16px; }
  .postmark { display: none; }
  .script { font-size: 30px; }
  .letter-fields,.posted { min-height: 318px; }
}
</style>
