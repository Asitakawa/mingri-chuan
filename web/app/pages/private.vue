<script setup lang="ts">
import { LockKeyhole, LogOut, LoaderCircle } from '@lucide/vue'
import { panels, type Tab } from '~/lib/workspace'
const route = useRoute()
const { checkSession, login, logout, isOwner } = useOwner()
const ready = ref(false)
const busy = ref(false)
const username = ref('')
const password = ref('')
const problem = ref('')
const active = computed<Tab>(() => {
  const key = String(route.query.tab || '')
  return Object.hasOwn(panels, key) ? key as Tab : 'content'
})

async function inspect() {
  problem.value = ''
  try { await checkSession() }
  catch (err) { problem.value = messageFrom(err) }
  finally { ready.value = true }
}
async function signIn() {
  if (busy.value) return
  problem.value = ''
  busy.value = true
  try { await login(username.value.trim(), password.value) }
  catch (err) { problem.value = messageFrom(err, '登录失败。请确认站长账号及密码。') }
  finally { busy.value = false; password.value = '' }
}
async function signOut() {
  if (busy.value) return
  busy.value = true
  try {
    await logout()
    username.value = password.value = problem.value = ''
    await navigateTo('/private', { replace: true })
  } catch (err) { problem.value = messageFrom(err) }
  finally { busy.value = false }
}
function visibleAgain() {
  if (document.visibilityState === 'visible') void inspect()
}
onMounted(() => {
  void inspect()
  document.addEventListener('visibilitychange', visibleAgain)
})
onBeforeUnmount(() => document.removeEventListener('visibilitychange', visibleAgain))
useHead({ title: '站长入口 · 明日川', meta: [{ name: 'robots', content: 'noindex,nofollow' }] })
</script>
<template>
  <div class="wrap page">
    <div v-if="!ready" class="empty-state" role="status"><LoaderCircle :size="26" />正在检查登录状态</div>
    <form v-else-if="!isOwner" class="login panel" @submit.prevent="signIn">
      <div class="page-icon"><LockKeyhole :size="27" /></div>
      <h1>站长入口</h1><p class="muted">登录后可写手记、更新追番进度和查看私密内容。</p>
      <label class="field">账号<input v-model.trim="username" maxlength="150" autocomplete="username" required /></label>
      <label class="field">密码<input v-model="password" type="password" maxlength="1024" autocomplete="current-password" required /></label>
      <p v-if="problem" class="problem" role="alert">{{ problem }}</p>
      <button type="submit" class="btn primary" :disabled="busy">{{ busy ? '登录中…' : '登录' }}</button>
      <NuxtLink class="more" to="/">回到首页</NuxtLink>
    </form>
    <template v-else>
      <div class="work-title">
        <h1>站长工作台</h1>
        <button class="btn ghost" :disabled="busy" @click="signOut"><LogOut :size="16" />退出登录</button>
      </div>
      <p v-if="problem" class="problem" role="alert">{{ problem }}</p>
      <nav class="workspace-nav" aria-label="站长模块">
        <NuxtLink v-for="(panel,key) in panels" :key="key" :to="{ path:'/private',query:{tab:key} }"
                  :class="{ selected: key === active }" :aria-current="active === key ? 'page' : undefined">
          <component :is="panel.icon" :size="17" />{{ panel.title }}
        </NuxtLink>
      </nav>
      <OwnerPanel :key="route.fullPath" :tab="active" />
    </template>
  </div>
</template>
<style scoped>
.login { max-width: 440px; margin: 3vh auto; padding: clamp(22px,4vw,40px); display: grid; gap: 16px; }
.login .page-icon { width: 55px; height: 55px; }
.login h1 { font-size: 29px; }
.login .muted { margin: -9px 0 6px; }
.login .primary { margin-top: 9px; }
.work-title,.workspace-nav,.workspace-nav a { display: flex; align-items: center; }
.work-title { justify-content: space-between; gap: 10px; margin-bottom: 20px; }
.work-title h1 { font-size: clamp(24px,4vw,36px); }
.workspace-nav { flex-wrap: wrap; gap: 8px; margin-bottom: 22px; }
.workspace-nav a { min-height: 44px; gap: 7px; padding: 6px 15px; border-radius: 14px; font-size: 14px; background: white; color: var(--copy); border: 1px solid var(--edge); }
.workspace-nav .selected { background: var(--blue); color: white; border-color: var(--blue); }
@media(max-width:620px) {
  .workspace-nav { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); }
  .workspace-nav a { justify-content: center; padding-inline: 6px; }
}
</style>
