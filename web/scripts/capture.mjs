/** Capture public pages only, with an anonymous, temporary browser context. */
import { chromium } from 'playwright'
import { mkdir, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

const baseURL = process.argv[2]
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(baseURL ?? '')) throw new Error('A loopback preview URL is required')
const root = resolve(import.meta.dirname, '../../.local/review')
const pages = [
  ['home', '/', '首页'], ['anime', '/anime', '追番档案'], ['characters', '/characters', '角色收藏馆'],
  ['myo', '/myo', '妙妙屋'], ['myo-text', '/myo/text', '文字整理'], ['myo-json', '/myo/json', 'JSON 格式化'],
  ['myo-draw', '/myo/draw', '随手抽签'], ['myo-pairs', '/myo/pairs', '河畔翻翻乐'], ['myo-lights', '/myo/lights', '点亮河岸'],
  ['map', '/map', '足迹地图'], ['postcards', '/post-office', '明信片墙'],
  ['blog', '/blog', '个人博客']
]
await mkdir(root, { recursive: true })
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge', headless: true })
try {
  for (const [width, height] of [[1440,960],[390,844]]) {
    const page = await browser.newPage({baseURL, viewport:{width,height}, reducedMotion:'reduce'})
    const problems = []
    page.on('pageerror', e => problems.push(e.message))
    page.on('console', m => { if(m.type() === 'error' || /hydration/i.test(m.text())) problems.push(m.text()) })
    page.setDefaultTimeout(8500)
    for (const [name, path] of pages) {
      const response = await page.goto(path, {waitUntil:'domcontentloaded'})
      if (!response?.ok()) throw new Error('Could not load ' + path)
      await page.waitForFunction(() => document.documentElement.dataset.interactive === 'yes')
      await page.locator('.intro-splash').waitFor({state:'detached'})
      await page.evaluate(() => document.fonts.ready)
      await page.evaluate(() => Promise.all([...document.images].map(img => { img.loading = 'eager'; return img.decode().catch(() => {}) })))
      const sizes = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth, document.body.scrollHeight])
      if (sizes[0] > sizes[1]) problems.push(path + ' exceeds viewport')
      const filename = name + '-' + width + '.jpg'
      await page.screenshot({ path: resolve(root, filename), quality: 91, type:'jpeg', animations:'disabled', fullPage:true })
      console.log(filename, sizes[0], sizes[2])
    }
    await page.close()
    if (problems.length) throw new Error(problems.join('\n'))
  }
} finally {
  await browser.close()
}

const nav = pages.map(([slug,,title]) => '<a href="#' + slug + '">' + title + '</a>').join('')
function thumbnail(slug, title, width) {
  const src = slug + '-' + width + '.jpg'
  const label = width === 1440 ? '电脑 · 1440 px' : '手机 · 390 px'
  return '<figure><figcaption>' + label + '</figcaption><a href="' + src + '"><img loading="lazy" alt="' +
    title + ' ' + label + '" width="' + width + '" src="' + src + '"></a></figure>'
}
const sections = pages.map(([slug,,title]) => '<section id="' + slug + '"><h2>' + title +
  '</h2><div>' + thumbnail(slug,title,1440) + thumbnail(slug,title,390) + '</div></section>').join('')
const css = [
  'body{margin:0;color:#1c385e;background:linear-gradient(150deg,#e6f5ff,#fff5ed 480px,#f7fbff 980px);font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}',
  'main{width:min(95%,1560px);margin:auto;padding:18px 0 70px}h1{margin:12px 0 0;color:#174f98}p{margin:6px 0 18px;color:#495f77}',
  'nav{position:sticky;top:0;padding:10px;display:flex;gap:8px;background:#f9fcfffa;border:1px solid #d4e4f7;border-radius:16px;overflow-x:auto}',
  'nav a{flex:none;padding:7px 16px;border-radius:50px;background:#e8f3ff;color:#1b559d;white-space:nowrap;text-decoration:none}nav a:hover{color:white;background:#2563eb}',
  'section{scroll-margin-top:80px;margin:40px 0}section div{display:grid;grid-template-columns:minmax(0,3.15fr) minmax(0,1fr);align-items:start;gap:24px}',
  'h2{margin:0}figure{margin:0}figcaption{font-size:14px;color:#465b78;padding:6px 0}img{display:block;width:100%;height:auto;border-radius:15px;box-shadow:0 8px 35px #1a3e661c}',
  '@media(max-width:700px){section div{grid-template-columns:1fr}figure:last-child{max-width:390px}}'
].join('')
const html = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<title>明日川 · 页面预览</title><style>' + css + '</style><main><h1>明日川 · Asitakawa</h1>' +
  '<p>电脑和手机使用同一套页面。这里是本地访客视角的静态截图，点击图片可看原图。</p><nav>' + nav + '</nav>' + sections + '</main></html>'
await writeFile(resolve(root, 'index.html'), html, 'utf8')
