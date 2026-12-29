export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  srcDir: 'app/',
  css: ['~/assets/css/main.css'],
  modules: ['@pinia/nuxt'],
  typescript: { strict: true, typeCheck: true },
  runtimeConfig: { apiBase: 'http://127.0.0.1:8000/api', trustTls: false },
  routeRules: {
    '/private': { headers: { 'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex, nofollow' } },
    '/**': { headers: { 'X-Frame-Options': 'DENY', 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'same-origin' } }
  },
  app: {
    head: {
      htmlAttrs: { lang: 'zh-CN' },
      script: [{ src: '/arrival.js', tagPosition: 'head', tagPriority: 'high' }],
      title: '明日川 · Asitakawa',
      meta: [
        { name: 'description', content: '沿着晚霞，那是汇入我们的川流不息。Asitakawa 的博客、生活手记、追番表和旅行足迹。' },
        { name: 'theme-color', content: '#e7f4ff' }
      ],
      link: [
        { rel: 'icon', type: 'image/png', sizes: '192x192', href: '/art/mascot/mingri-mascot-icon-192.png' },
        { rel: 'apple-touch-icon', sizes: '512x512', href: '/art/mascot/mingri-mascot-icon-512.png' }
      ]
    }
  }
})
