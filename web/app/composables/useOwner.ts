type Session = { owner: boolean; csrf: string }

export function useOwner() {
  // Never put private data into server-rendered pages or persistent storage.
  const session = useState<Session | null>('session', () => null)
  const isOwner = computed(() => session.value?.owner === true)
  async function checkSession() {
    session.value = await $fetch<Session>('/api/session', { cache: 'no-store' })
    return session.value
  }
  async function change<T>(url: string, method: 'GET' | 'POST' | 'PATCH' | 'DELETE', body?: FormData | Record<string, unknown>) {
    if (!session.value) await checkSession()
    try {
      return await $fetch<T>(url, { method, body, headers: { 'X-CSRFToken': session.value!.csrf }, cache: 'no-store' })
    } catch (error) {
      if ((error as { statusCode?: number }).statusCode === 403) await checkSession().catch(() => { session.value = null })
      throw error
    }
  }
  async function login(username: string, password: string) {
    await checkSession()
    session.value = await change<Session>('/api/session', 'POST', { username, password })
  }
  async function logout() {
    session.value = await change<Session>('/api/session', 'DELETE')
  }
  return { isOwner, checkSession, change, login, logout }
}
