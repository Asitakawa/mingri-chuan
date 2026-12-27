// Keep drafts in this tab's Nuxt instance only. Neither URLs nor storage carry tool input.
export function useMyoTool(key: 'text' | 'json' | 'draw', initial = '') {
  const input = useState('myo-' + key + '-input', () => initial)
  const result = useState('myo-' + key + '-result', () => '')
  watch(input, () => { result.value = '' }, { flush: 'sync' })
  return { input, result }
}
