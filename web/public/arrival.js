// Start the skip gesture before Vue hydrates. This file loads only once per document.
(() => {
  if (location.pathname !== '/') return
  const html = document.documentElement
  const stop = (e) => {
    if (e?.type === 'keydown' && [' ', 'Enter', 'Tab'].includes(e.key)) e.preventDefault()
    window.removeEventListener('keydown', stop, true)
    window.removeEventListener('pointerdown', stop, true)
    window.removeEventListener('touchstart', stop, true)
    window.clearTimeout(timer)
    html.dataset.entered = 'yes'
    window.dispatchEvent(new Event('river:entered'))
  }
  const timer = window.setTimeout(stop, 3800)
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { stop(); return }
  window.addEventListener('keydown', stop, true)
  window.addEventListener('pointerdown', stop, { capture: true, passive: true })
  window.addEventListener('touchstart', stop, { capture: true, passive: true })
})()
