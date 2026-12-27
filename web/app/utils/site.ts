import { BookOpenText, Camera, Clapperboard, Map, Heart, Gamepad2, Mail, Link2 } from '@lucide/vue'

export const sections = [
  { title: '生活手记', description: '照片与今天的小事', icon: Camera, to: '/journal', tone: 'peach' },
  { title: '个人博客', description: '长文章与随笔', icon: BookOpenText, to: '/blog', tone: 'blue' },
  { title: '追番档案', description: '季度追番表与个人番剧库', icon: Clapperboard, to: '/anime', tone: 'lilac' },
  { title: '足迹地图', description: '沿着地图翻阅旅行记录', icon: Map, to: '/map', tone: 'mint' },
  { title: '角色收藏馆', description: '遇见喜欢的角色', icon: Heart, to: '/characters', tone: 'rose' },
  { title: '妙妙屋', description: '实用工具和小游戏', icon: Gamepad2, to: '/myo', tone: 'gold' },
  { title: '明信片墙', description: '给我留言，翻面读回信', icon: Mail, to: '/post-office', tone: 'sky' },
  { title: '友链与导航', description: '去朋友的小站坐坐', icon: Link2, to: '/links', tone: 'green' }
]
export const kindNames = { blog: '博客', journal: '生活手记', anime: '追番感想', travel: '旅行记录', vault: '私密空间' } as const
export const visibilityNames = { public: '公开', private: '仅自己可见', draft: '草稿', scheduled: '定时发布' } as const
export const animeStatuses = { planned: '想看', watching: '在看', completed: '看完', paused: '搁置', dropped: '弃番' } as const
export const levels = { world: '世界', country: '国家', region: '地区', city: '城市' } as const
export const stampNames = { river: '河畔', mountain: '山野', coast: '海边', city: '街巷' } as const
export const cardStyles = { 'sunset-blue': '晴空', peach: '晚霞', mint: '新绿' } as const
export type ContentKind = keyof typeof kindNames
export type PageData<T> = { count: number; results: T[]; next?: string | null; previous?: string | null }
export type Story = {
  id: number; kind: ContentKind; slug: string; title: string; summary: string; cover: string | null
  category: string; tags: string; created_at: string; publish_at: string | null; updated_at: string; is_featured: boolean
  place?: Pick<Place, 'id'|'name'> | null
}
export type Article = Story & {
  blocks: { image?: string; alt?: string; html?: string }[]; external_source: string
  place: Pick<Place, 'id' | 'name'> | null
}
export type Anime = {
  id: number; title: string; season: string; section: string; weekday: number | null; source_id: string
  status: keyof typeof animeStatuses; progress: number; total_episodes: number | null; source_url: string
  cover_url: string; rating: string | number | null; review: string; is_public: boolean; updated_at: string
}
export type Character = {
  id: number; name: string; work: string; avatar: string | null; guide?: string | null; greeting: string; personal_note: string
  keepsake?: string
  source_url: string; source_key: string; source_summary: string; is_home_guide: boolean; is_favorite: boolean; is_public: boolean
}
export type Place = {
  id: number; name: string; level: keyof typeof levels; note: string; x: number; y: number
  visited_at: string | null; stamp: keyof typeof stampNames | ''; parent: number | null; children: Place[]; is_public: boolean
}
export type Postcard = {
  id: number; nickname: string; message: string; reply: string; created_at: string; template_key: keyof typeof cardStyles
  replied_at: string | null; is_approved?: boolean
}
export type Bookmark = { id: number; title: string; url: string; description: string; group: string; is_public: boolean }
export type Site = { name: string; signature: string; subtitle: string; intro: string }
export type SiteInfo = {site: Site; guide: Character | null}
export const defaultSite: Site = { name: '明日川', signature: 'Asitakawa', subtitle: '沿着晚霞，那是汇入我们的川流不息',
  intro: '你好，我是 Asitakawa。这里有我的生活手记、追番清单和旅行足迹。逛累了，也可以去妙妙屋玩一会儿。' }
export const day = (value?: string | null) => value?.slice(0, 10).replaceAll('-', '.') || ''
export const articleLink = (item: Pick<Story, 'slug'>) => '/read/' + encodeURIComponent(item.slug)
export function messageFrom(error: unknown, fallback = '暂时无法连接，请稍后再试。') {
  const response = error as { statusCode?: number; data?: Record<string, unknown> }
  if (response.statusCode === 429) return '操作得太频繁了，请稍后再试。'
  if (response.statusCode === 413) return '文件过大，请换一张不超过 8 MB 的图片。'
  if (response.data && typeof response.data === 'object') {
    const value = response.data.detail || Object.values(response.data)[0]
    if (Array.isArray(value)) return String(value[0])
    if (typeof value === 'string' && value.length < 240) return value
  }
  return fallback
}
