import { Newspaper, Film, Heart, MapPinned, Mail, Link, LockKeyhole, Settings } from '@lucide/vue'
import { kindNames, visibilityNames, animeStatuses, levels } from '~/utils/site'

export const panels = {
  content: { title: '文章与手记', icon: Newspaper, route: 'content' },
  vault: { title: '私密空间', icon: LockKeyhole, route: 'content' },
  anime: { title: '追番管理', icon: Film, route: 'anime' },
  characters: { title: '角色管理', icon: Heart, route: 'characters' },
  places: { title: '足迹管理', icon: MapPinned, route: 'places' },
  postcards: { title: '明信片审核', icon: Mail, route: 'postcards' },
  bookmarks: { title: '友链与导航', icon: Link, route: 'bookmarks' },
  site: { title: '网站总览', icon: Settings, route: 'site' }
} as const

export type Tab = keyof typeof panels
export const contentKinds = { blog: '博客', journal: '生活手记', anime: '追番感想', travel: '旅行记录' } as const
const publication = { '': '全部可见性', true: '公开', false: '仅自己可见' }
type Filter = { key: string; title: string; items: Record<string, string> }
const visibilityFilter: Filter = { key: 'is_public', title: '展示范围', items: publication }
export const listFilters: Record<Tab, Filter[]> = {
  content: [
    { key: 'kind', title: '筛选栏目', items: { '': '全部栏目', ...contentKinds } },
    { key: 'visibility', title: '筛选文章与手记', items: { '': '全部状态', ...visibilityNames } }
  ],
  vault: [],
  anime: [
    { key: 'status', title: '筛选追番管理', items: { '': '全部状态', ...animeStatuses } },
    visibilityFilter
  ],
  characters: [visibilityFilter],
  places: [
    { key: 'level', title: '筛选足迹层级', items: { '': '全部层级', ...levels } },
    visibilityFilter
  ],
  postcards: [{ key: 'is_approved', title: '筛选明信片审核', items: { '': '全部明信片', false: '待审核', true: '已公开' } }],
  bookmarks: [visibilityFilter],
  site: []
}
export const searchHints: Record<Tab, string> = {
  content: '标题、正文、分类或标签', vault: '私密记录的标题或正文',
  anime: '作品、季度、编号或短评', characters: '角色名、作品或简介',
  places: '地点名称或旅行笔记', postcards: '署名、留言或回信',
  bookmarks: '名称、网址、分组或简介', site: ''
}
export const bulkOptions: Partial<Record<Tab, Record<string, string>>> = {
  content: { publish: '批量公开', private: '批量设为私密' },
  anime: { show: '批量公开', hide: '批量设为私密' },
  characters: { show: '批量公开', hide: '批量设为私密' },
  places: { show: '批量公开', hide: '批量设为私密' },
  bookmarks: { show: '批量公开', hide: '批量设为私密' },
  postcards: { approve: '批量通过', reject: '批量退回' }
}
type LongText = 'body' | 'summary' | 'review' | 'source_summary' | 'personal_note' | 'keepsake' | 'note' | 'reply' | 'description' | 'intro'
export type Row = Record<string, string | number | boolean | null> & Partial<Record<LongText, string>>
export const titleOf = (item: Row) => String(item.title || item.name || item.nickname || '无标题')

export function summaryOf(tab: Tab, row: Row) {
  if (tab === 'content' || tab === 'vault') {
    return kindNames[row.kind as keyof typeof kindNames] + ' · ' + visibilityNames[row.visibility as keyof typeof visibilityNames]
  }
  if (tab === 'anime') return animeStatuses[row.status as keyof typeof animeStatuses] + ' · 第 ' + row.progress + ' 集'
  if (tab === 'places') return levels[row.level as keyof typeof levels] + (row.is_public ? ' · 公开' : ' · 私密')
  if (tab === 'characters' && row.is_home_guide) return '首页看板角色'
  if (tab === 'postcards') return (row.is_approved ? '已公开' : '待审核') + (row.replied_at ? ' · 已回信' : ' · 未回信')
  return row.is_public ? '公开' : '仅自己可见'
}

export function emptyRow(tab: Tab, requestKind?: unknown): Row {
  const kind = typeof requestKind === 'string' && ['journal', 'blog', 'anime', 'travel'].includes(requestKind) ? requestKind : 'blog'
  switch (tab) {
    case 'vault': return { kind: 'vault', visibility: 'private', title: '', body: '' }
    case 'content': return { kind, visibility: 'public', title: '', body: '', summary: '', tags: '', category: '', is_featured: false }
    case 'anime': return { title: '', section: '', status: 'planned', season: '', weekday: null, total_episodes: null, rating: null, progress: 0, is_public: true, review: '' }
    case 'characters': return { name: '', work: '', source_url: '', source_summary: '', is_home_guide: false, is_favorite: true, is_public: true, personal_note: '', greeting: '', keepsake: '' }
    case 'places': return { name: '', level: 'world', parent: null, visited_at: null, stamp: '', note: '', x: 50, y: 50, is_public: true }
    case 'bookmarks': return { title: '', url: '', description: '', group: '', is_public: false }
    default: return {}
  }
}

export const pictureKey = (tab: Tab) => tab === 'characters' ? 'avatar' : 'cover'

export function formBody(tab: Tab, draft: Row, upload: File | null, removeImage: boolean) {
  const row = { ...draft }
  if (draft.id && draft.updated_at) {
    row.expected_version = draft.updated_at
  }
  const picture = pictureKey(tab)
  for (const key of ['id','created_at','updated_at','avatar','cover','replied_at']) delete row[key]
  if (tab === 'postcards') return { reply: row.reply, is_approved: row.is_approved, expected_version: row.expected_version }
  if (tab === 'site') return { name: row.name, signature: row.signature, subtitle: row.subtitle, intro: row.intro }
  if (tab === 'vault') { row.kind = 'vault'; row.visibility = 'private'; row.publish_at = null }
  if (tab === 'content') {
    if (row.kind !== 'travel') row.place = null
    if (row.visibility === 'scheduled' && row.publish_at) {
      const v = String(row.publish_at)
      row.publish_at = v.length === 16 ? v + ':00+08:00' : v
    } else if (row.visibility !== 'scheduled' && Number(new Date(String(row.publish_at))) > Date.now()) {
      row.publish_at = null
    }
  }
  if (tab === 'places' && row.level === 'world') row.parent = null
  for (const key of ['rating','total_episodes','weekday','parent','place','visited_at','publish_at']) {
    if (row[key] === '') row[key] = null
  }
  if (!upload) {
    if (removeImage) row[picture] = null
    return row
  }
  const form = new FormData()
  for (const [key, value] of Object.entries(row)) form.set(key, value == null ? '' : String(value))
  form.set(picture, upload)
  return form
}
