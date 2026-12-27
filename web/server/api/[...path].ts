/** A single same-origin bridge, including session cookies and protected image streams. */
export default defineEventHandler(async (event) => {
  const route = (getRouterParam(event, 'path') || '').replace(/\/$/, '')
  if (!/^[\w-]+(?:\/[\w-]+)*$/.test(route)) {
    throw createError({ statusCode: 404 })
  }
  if (!['GET', 'HEAD', 'POST', 'PATCH', 'DELETE', 'PUT'].includes(event.method)) {
    throw createError({ statusCode: 405 })
  }
  const config = useRuntimeConfig(event)
  const url = new URL(config.apiBase.replace(/\/$/, '') + '/' + route + '/')
  url.search = getRequestURL(event).search

  // Keep unrelated browser cookies out of the application backend.
  const cookies = parseCookies(event)
  const cookie = ['mingri_session', 'mingri_csrf']
    .filter(name => cookies[name])
    .map(name => name + '=' + encodeURIComponent(cookies[name]!)).join('; ')
  const headers = new Headers({ cookie, accept: 'application/json' })
  for (const key of ['origin', 'referer', 'x-csrftoken', 'content-type']) {
    const value = getRequestHeader(event, key)
    if (value) headers.set(key, value)
  }
  if (config.trustTls === true) headers.set('x-forwarded-proto', 'https')
  if (Number(getHeader(event, 'content-length') || 0) > 10 * 1024 * 1024) {
    throw createError({ statusCode: 413 })
  }
  const payload = ['GET', 'HEAD'].includes(event.method) ? undefined : await readRawBody(event, false)
  if (payload && payload.length > 10 * 1024 * 1024) throw createError({ statusCode: 413 })
  return sendProxy(event, url.href, {
    fetchOptions: {
      method: event.method,
      headers,
      body: payload ? new Uint8Array(payload) : undefined,
      redirect: 'manual',
      signal: AbortSignal.timeout(20000)
    },
    onResponse(event, response) {
      setResponseHeader(event, 'Cache-Control', 'private, no-store')
      if (!response.ok && !response.headers.get('content-type')?.includes('application/json')) {
        // Never include the upstream debug page in the public response.
        setResponseHeader(event, 'Content-Type', 'application/json')
        event.node.res.end(JSON.stringify({ detail: response.status === 403 ? '请刷新后重试。' : '页面或资源暂不可用。' }))
      }
    }
  })
})
