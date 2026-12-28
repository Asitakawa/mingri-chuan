<script setup lang="ts">
import { ImagePlus, Paperclip, ExternalLink } from '@lucide/vue'
import { type Tab, type Row, pictureKey, contentKinds as kindOptions } from '~/lib/workspace'
const props = defineProps<{ tab: Tab; dirty: boolean }>()
const record = defineModel<Row>({ required: true })
const emit = defineEmits<{
  file: [value: File | null]; removeImage: [value: boolean]; uploaded: [row: Row]; galleryUpdated: [row: Row]; saving: [busy: boolean]
}>()
const { change } = useOwner()
const places = ref<Row[]>([])
const problem = ref('')
const posting = ref(false)
const caption = ref('')
const photo = ref<File | null>(null)
const gallery = ref<Row[]>([])
const galleryBusy = ref(false)
const remoteImageUrl = ref('')
const remoteImagePage = ref('')
const galleryNotice = ref('')
const cutoutPreview = shallowRef<{ id: number; current: string; original: string; blob: Blob; url: string }>()
const previewPanel = ref<HTMLElement>()
let disposed = false
const levelOrder = Object.keys(levels)
const availableParents = computed(() => {
  const idx = levelOrder.indexOf(String(record.value.level))
  return places.value.filter(row => row.level === levelOrder[idx - 1] && row.id !== record.value.id)
})
const weekdays = ['周一','周二','周三','周四','周五','周六','周日']
async function loadPlaces() {
  const result: Row[] = []
  let page = 1
  try {
    while (true) {
      const batch = await $fetch<PageData<Row>>('/api/owner/places', { query: { page, size:100 }, cache:'no-store' })
      result.push(...batch.results)
      if (!batch.next) break
      page++
    }
    places.value = result
  } catch (err) { problem.value = messageFrom(err) }
}
async function loadGallery() {
  if (props.tab !== 'characters' || !record.value.id) { gallery.value = []; return }
  try { gallery.value = (await $fetch<{images:Row[]}>(`/api/owner/characters/${record.value.id}/images`, { cache:'no-store' })).images }
  catch (err) { problem.value = messageFrom(err) }
}
async function uploadGallery(event: Event) {
  if (!record.value.id) { problem.value = '先保存角色，再添加图片。'; return }
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files || [])
  if (!files.length) return
  if (files.length > 8 || files.some(file => file.size > 8 * 1024 * 1024)) {
    problem.value = '一次最多选择 8 张图片，每张不超过 8 MB。'
    input.value = ''
    return
  }
  galleryBusy.value = true; problem.value = ''; galleryNotice.value = ''
  emit('saving', true)
  let uploadedCount = 0
  try {
    for (const file of files) {
      const form = new FormData()
      form.append('image', file)
      await change(`/api/owner/characters/${record.value.id}/images`, 'POST', form)
      uploadedCount++
    }
  } catch (err) { problem.value = messageFrom(err) }
  finally {
    if (uploadedCount) {
      await loadGallery()
      galleryNotice.value = `已添加 ${uploadedCount} / ${files.length} 张图片。`
    }
    galleryBusy.value = false; input.value = ''
    emit('saving', false)
  }
}
async function addRemoteImage(image: { url:string; title:string; source_page:string }, mode: 'link'|'copy') {
  if (!record.value.id) { problem.value = '先保存角色，再添加资料图片。'; return }
  if (galleryBusy.value) return
  galleryBusy.value = true; problem.value = ''; galleryNotice.value = ''
  emit('saving', true)
  try {
    await change(`/api/owner/characters/${record.value.id}/images`, 'POST', { source_url:image.url, source_page:image.source_page || record.value.source_url, label:image.title, mode })
    await loadGallery()
    galleryNotice.value = '已加入角色图片库。'
  } catch (err) { problem.value = messageFrom(err) }
  finally { galleryBusy.value = false; emit('saving', false) }
}
async function addManualImage() {
  if (!record.value.id || !remoteImageUrl.value.trim() || galleryBusy.value) return
  await addRemoteImage({ url: remoteImageUrl.value.trim(), source_page: remoteImagePage.value.trim(), title: '网络图片' }, 'link')
  if (!problem.value) {
    remoteImageUrl.value = ''
    remoteImagePage.value = ''
  }
}
async function setGalleryImage(id: number, target: 'cover'|'guide') {
  if (!record.value.id || galleryBusy.value) return
  if (props.dirty) { problem.value = '请先保存当前角色修改，再选择图片。'; return }
  const image = gallery.value.find(item => item.id === id)
  if (target === 'guide' && !image?.cutout_url) { problem.value = '这张图片没有透明抠图版本。'; return }
  galleryBusy.value = true; problem.value = ''
  emit('saving', true)
  try {
    const row = await change<Row>(`/api/owner/characters/${record.value.id}/images/${id}/set`, 'POST', {
      target, expected_version: record.value.updated_at,
    })
    emit('galleryUpdated', row)
  }
  catch (err) { problem.value = messageFrom(err) }
  finally { galleryBusy.value = false; emit('saving', false) }
}
function clearCutoutPreview() {
  if (cutoutPreview.value) URL.revokeObjectURL(cutoutPreview.value.url)
  cutoutPreview.value = undefined
}
async function makeCutout(image: Row) {
  const characterId = record.value.id
  if (!characterId || galleryBusy.value) return
  if (props.dirty) { problem.value = '请先保存当前角色修改，再生成抠图。'; return }
  clearCutoutPreview()
  galleryBusy.value = true; problem.value = ''; galleryNotice.value = '正在生成自动抠图预览…'
  emit('saving', true)
  try {
    const blob = await change<Blob>(`/api/owner/characters/${characterId}/images/${image.id}`, 'POST', { preview: true })
    if (disposed || characterId !== record.value.id) return
    const current = String(image.cutout_url || '')
    cutoutPreview.value = { id: Number(image.id), current, original: current || String(image.url), blob, url: URL.createObjectURL(blob) }
    galleryNotice.value = '自动抠图预览已生成。'
    await nextTick()
    previewPanel.value?.focus()
  }
  catch (err) { galleryNotice.value = ''; problem.value = messageFrom(err) }
  finally { galleryBusy.value = false; emit('saving', false) }
}
async function saveCutout(id: number, file: Blob, filename: string, expected?: string) {
  galleryBusy.value = true; problem.value = ''; galleryNotice.value = ''
  emit('saving', true)
  try {
    const form = new FormData()
    form.set('cutout', file, filename)
    if (expected !== undefined) form.set('expected_cutout', expected)
    await change(`/api/owner/characters/${record.value.id}/images/${id}`, 'POST', form)
    if (cutoutPreview.value?.id === id) clearCutoutPreview()
    await loadGallery()
    galleryNotice.value = '已保存透明图。'
    if (id === record.value.guide_image) void refreshNuxtData('site')
  } catch (err) { problem.value = messageFrom(err) }
  finally { galleryBusy.value = false; emit('saving', false) }
}
async function uploadManualCutout(event: Event, id: number) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || !record.value.id || galleryBusy.value) return
  if (file.size > 8 * 1024 * 1024) { problem.value = '透明看板图不能超过 8 MB。'; return }
  await saveCutout(id, file, file.name)
}
async function deleteGalleryImage(id: number) {
  if (!record.value.id || galleryBusy.value || props.dirty) {
    if (props.dirty) problem.value = '请先保存当前角色修改，再删除图片。'
    return
  }
  if (!window.confirm('确定删除这张角色图片吗？')) return
  galleryBusy.value = true; problem.value = ''
  emit('saving', true)
  try {
    const row = await change<Row>(`/api/owner/characters/${record.value.id}/images/${id}`, 'DELETE', {
      expected_version: record.value.updated_at,
    })
    if (cutoutPreview.value?.id === id) clearCutoutPreview()
    emit('galleryUpdated', row)
  } catch (err) { problem.value = messageFrom(err) }
  finally { galleryBusy.value = false; emit('saving', false) }
}
watch(() => record.value.id, () => { clearCutoutPreview(); void loadGallery() }, { immediate:true })
onBeforeUnmount(() => { disposed = true; clearCutoutPreview() })
watch(() => props.tab === 'places' || (props.tab === 'content' && record.value.kind === 'travel'),
  needed => { if (needed && !places.value.length) void loadPlaces() }, { immediate: true })
function placeTitle(place: Row) {
  const names = [String(place.name)]
  let node = place
  let hidden = !node.is_public
  while (node.parent && names.length < 4) {
    const parent = places.value.find(it => it.id === node.parent)
    if (!parent) break
    node = parent
    hidden ||= !node.is_public
    names.unshift(String(node.name))
  }
  return names.join(' / ') + (hidden ? '（私密）' : '')
}
function pick(event: Event, inline = false) {
  const input = event.target as HTMLInputElement
  let file = input.files?.[0] || null
  problem.value = ''
  if (file && file.size > 8*1024*1024) {
    problem.value = '图片不能超过 8 MB。'
    file = null
    input.value = ''
  }
  if (inline) photo.value = file
  else emit('file', file)
}
async function attach() {
  if (props.dirty || !record.value.id || !photo.value || posting.value) return
  const form = new FormData()
  form.set('image', photo.value)
  form.set('label', caption.value.trim() || String(record.value.title).slice(0,150))
  if (record.value.updated_at) form.set('expected_version', String(record.value.updated_at))
  posting.value = true
  emit('saving', true)
  try {
    const result = await change<{body:string; updated_at:string}>('/api/owner/content/' + record.value.id + '/attachments', 'POST', form)
    emit('uploaded',{ ...record.value, body:result.body, updated_at:result.updated_at })
  } catch (err) { problem.value = messageFrom(err) }
  finally { posting.value = false; emit('saving', false) }
}
</script>
<template>
  <div class="fields">
    <CatalogPreview v-if="tab === 'characters' || tab === 'anime'" v-model="record" :service="tab" @image-source="addRemoteImage" />
    <template v-if="tab === 'content' || tab === 'vault'">
      <label v-if="tab === 'content'" class="field" for="content-kind">栏目
        <select id="content-kind" v-model="record.kind"><option v-for="(name, k) in kindOptions" :key="k" :value="k">{{ name }}</option></select>
      </label>
      <label v-if="tab === 'content'" class="field" for="content-visibility">可见性
        <select id="content-visibility" v-model="record.visibility"><option v-for="(name,k) in visibilityNames" :key="k" :value="k">{{ name }}</option></select>
      </label>
      <label v-if="tab === 'content' && record.kind === 'travel'" class="field wide">关联足迹
        <select v-model="record.place">
          <option :value="null">暂不关联地点</option>
          <option v-for="place in places" :key="String(place.id)" :value="place.id">
            {{ placeTitle(place) }}
          </option>
        </select>
        <small class="muted">地点或其上级设为私密时，关联游记和图片也只对自己可见。</small>
      </label>
      <label v-if="record.visibility === 'scheduled'" class="field wide">发布时间（北京时间）
        <input v-model="record.publish_at" type="datetime-local" required />
      </label>
      <label class="field wide">标题<input v-model.trim="record.title" required maxlength="180" placeholder="今天想记下什么？" /></label>
      <label class="field wide">正文
        <textarea v-model="record.body" rows="11" maxlength="150000" placeholder="支持 Markdown，空一行另起一段。" />
      </label>
      <MarkdownPreview class="wide" :item-id="record.id ? Number(record.id) : undefined" :body="String(record.body || '')" :disabled="posting" />
      <details v-if="record.id" class="wide">
        <summary><Paperclip :size="16" />添加正文插图</summary>
        <div class="attachment">
          <p class="muted">{{ dirty ? '先保存当前更改，再添加插图。' : '上传后会在正文末尾添加插图标记，可以移动到其他段落之间。' }}</p>
          <label class="field">图片说明<input v-model="caption" maxlength="150" placeholder="简短描述画面" /></label>
          <label class="field">插图<input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="pick($event,true)" /></label>
          <button type="button" :disabled="dirty || !photo || posting" class="btn ghost" @click="attach"><ImagePlus :size="16" />上传并插入</button>
        </div>
      </details>
      <p v-else class="muted wide">首次保存后可以插入正文图片。</p>
      <template v-if="tab === 'content'">
        <label class="field wide">摘要<textarea v-model.trim="record.summary" rows="3" maxlength="1000" /></label>
        <label class="field">分类<input v-model.trim="record.category" maxlength="80" /></label>
        <label class="field">标签<input v-model.trim="record.tags" maxlength="320" placeholder="用逗号分隔" /></label>
        <label class="field wide">原文链接<input v-model.trim="record.external_source" type="url" maxlength="200" /></label>
        <label class="check wide"><input v-model="record.is_featured" type="checkbox" />标为推荐</label>
      </template>
    </template>
    <template v-else-if="tab === 'anime'">
      <label class="field wide">作品名<input v-model.trim="record.title" required maxlength="180" /></label>
      <label class="field">季度<input v-model.trim="record.season" placeholder="2026-07" maxlength="30" /></label>
      <label class="field">分组<input v-model.trim="record.section" list="sections" maxlength="30" placeholder="新作、续作或原创" /></label>
      <datalist id="sections"><option>续作</option><option>新作</option><option>原创</option></datalist>
      <label class="field">状态<select v-model="record.status"><option v-for="(title,k) in animeStatuses" :key="k" :value="k">{{ title }}</option></select></label>
      <label class="field">每周放送日<select v-model="record.weekday"><option :value="null">未定</option><option v-for="(day,i) in weekdays" :key="day" :value="i+1">{{ day }}</option></select></label>
      <label class="field">已看集数<input v-model.number="record.progress" type="number" min="0" :max="Number(record.total_episodes) || undefined" required /></label>
      <label class="field">总集数<input v-model.number="record.total_episodes" type="number" min="1" placeholder="未知时留空" /></label>
      <label class="field">个人评分<input v-model.number="record.rating" type="number" min="1" max="10" step="0.1" placeholder="1 到 10" /></label>
      <label class="field">Bangumi 编号<input v-model.trim="record.source_id" inputmode="numeric" maxlength="10" /></label>
      <label class="field wide">资料来源<input v-model.trim="record.source_url" type="url" maxlength="200" /></label>
      <label class="field wide">封面图片地址<input v-model.trim="record.cover_url" type="url" maxlength="500" /></label>
      <label class="field wide">短评<textarea v-model="record.review" rows="4" maxlength="4000" /></label>
    </template>
    <template v-else-if="tab === 'characters'">
      <label class="field">角色名<input v-model.trim="record.name" required maxlength="160" /></label>
      <label class="field">出自作品<input v-model.trim="record.work" maxlength="160" /></label>
      <label class="field wide">资料来源<input v-model.trim="record.source_url" type="url" maxlength="500" /></label>
      <label class="field wide">角色简介<textarea v-model="record.source_summary" rows="4" maxlength="4000" /></label>
      <label class="field wide">喜欢的理由<textarea v-model="record.personal_note" rows="4" maxlength="4000" /></label>
      <label class="field wide">问候语<input v-model="record.greeting" maxlength="200" /></label>
      <label class="field wide">小纸条（可选）
        <textarea v-model.trim="record.keepsake" rows="2" maxlength="280" placeholder="打过招呼后，访客可以打开这张纸条。" />
      </label>
      <label class="check"><input v-model="record.is_favorite" type="checkbox" />标为特别喜欢</label>
      <label class="check"><input v-model="record.is_home_guide" :disabled="!record.is_public" type="checkbox" />设为首页看板角色</label>
      <div v-if="record.id" class="gallery wide">
        <div class="gallery-head"><strong>角色图片库</strong><span class="muted">每张上传图会压缩为 WebP，最多 8 张一次</span></div>
        <label class="btn ghost gallery-upload" :class="{ disabled: galleryBusy }">添加多张图片
          <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" multiple :disabled="galleryBusy" @change="uploadGallery" />
        </label>
        <div class="remote-image wide">
          <label class="field">网络图片 HTTPS 地址<input v-model.trim="remoteImageUrl" type="url" inputmode="url" maxlength="1000" placeholder="https://…" /></label>
          <label class="field">来源页面（可选）<input v-model.trim="remoteImagePage" type="url" inputmode="url" maxlength="1000" placeholder="https://…" /></label>
          <button type="button" class="btn ghost" :disabled="galleryBusy || !remoteImageUrl" @click="addManualImage">加入图片库</button>
        </div>
        <p v-if="galleryNotice" class="feedback" role="status">{{ galleryNotice }}</p>
        <p v-if="dirty && gallery.length" class="muted">保存当前编辑后可以选择或删除角色图片。</p>
        <section v-if="cutoutPreview" ref="previewPanel" class="cutout-preview" aria-label="自动抠图预览" tabindex="-1">
          <div class="cutout-comparison">
            <figure>
              <img :src="cutoutPreview.original" alt="" referrerpolicy="no-referrer" />
              <figcaption>{{ cutoutPreview.current ? '当前透明图' : '原图' }}</figcaption>
            </figure>
            <figure>
              <img :src="cutoutPreview.url" alt="" />
              <figcaption>自动抠图预览</figcaption>
            </figure>
          </div>
          <div class="actions">
            <button type="button" class="btn primary" :disabled="galleryBusy || dirty" @click="saveCutout(cutoutPreview.id, cutoutPreview.blob, 'cutout.webp', cutoutPreview.current)">保存这张透明图</button>
            <button type="button" class="btn ghost" :disabled="galleryBusy" @click="clearCutoutPreview(); galleryNotice = ''">取消预览</button>
          </div>
        </section>
        <div v-if="gallery.length" class="gallery-grid">
          <figure v-for="image in gallery" :key="String(image.id)">
            <img :src="String(image.cutout_url || image.url)" :alt="String(image.label || '角色图片')" loading="lazy" referrerpolicy="no-referrer" />
            <figcaption>{{ image.label || '角色图片' }}<span v-if="record.cover_image === image.id"> · 封面</span><span v-if="record.guide_image === image.id"> · 看板</span></figcaption>
            <div class="gallery-actions">
              <button type="button" class="more" :disabled="galleryBusy || dirty || record.cover_image === image.id" @click="setGalleryImage(Number(image.id), 'cover')">设为封面</button>
              <button type="button" class="more" :disabled="galleryBusy || dirty || !image.cutout_url || record.guide_image === image.id" @click="setGalleryImage(Number(image.id), 'guide')">设为看板</button>
              <button type="button" class="more" :disabled="galleryBusy || dirty" @click="makeCutout(image)">{{ image.cutout_url ? '重新抠图' : '自动抠图' }}</button>
              <label class="more manual-cutout" :class="{ disabled: galleryBusy }">
                {{ image.cutout_url ? '替换透明图' : '上传透明看板图' }}
                <input type="file" accept="image/png,image/webp" :disabled="galleryBusy" @change="uploadManualCutout($event, Number(image.id))" />
              </label>
              <button type="button" class="more danger" :disabled="galleryBusy || dirty" @click="deleteGalleryImage(Number(image.id))">删除</button>
            </div>
          </figure>
        </div>
      </div>
    </template>
    <template v-else-if="tab === 'places'">
      <label class="field wide">地点名称<input v-model.trim="record.name" required maxlength="140" /></label>
      <label class="field">层级<select v-model="record.level" @change="record.parent = null">
        <option v-for="(name,k) in levels" :key="k" :value="k">{{ name }}</option></select></label>
      <label v-if="record.level !== 'world'" class="field">上级地点
        <select v-model="record.parent" required>
          <option :value="null" disabled>请选择上级</option>
          <option v-for="p in availableParents" :key="String(p.id)" :value="p.id">{{ placeTitle(p) }}</option>
        </select>
      </label>
      <label class="field">到访日期<input v-model="record.visited_at" type="date" :required="!!record.stamp" /></label>
      <label class="field">纪念邮戳
        <select v-model="record.stamp">
          <option value="">暂不设置</option>
          <option v-for="(name,key) in stampNames" :key="key" :value="key">{{ name }}</option>
        </select>
      </label>
      <div v-if="record.stamp" class="wide"><TravelStamp :name="String(record.name || '地点名称')" :stamp="String(record.stamp)" :date="String(record.visited_at || '')" /></div>
      <div class="wide">
        <p class="muted">在手绘图上点选位置，或在下方填写百分比坐标。</p>
        <PlacePinboard editable :points="[{ id:0, name:'', x:Number(record.x), y:Number(record.y) }]"
                       @locate="(x,y) => { record.x = x; record.y = y }" />
      </div>
      <label class="field">横向位置（%）<input v-model.number="record.x" type="number" min="0" max="100" step=".1" required /></label>
      <label class="field">纵向位置（%）<input v-model.number="record.y" type="number" min="0" max="100" step=".1" required /></label>
      <label class="field wide">旅行笔记<textarea v-model="record.note" rows="5" maxlength="4000" /></label>
    </template>
    <template v-else-if="tab === 'postcards'">
      <div class="received wide"><strong>{{ record.nickname }}</strong><p>{{ record.message }}</p><time>{{ day(String(record.created_at)) }}</time></div>
      <label class="field wide">公开回信<textarea v-model="record.reply" rows="5" maxlength="1000" placeholder="写在明信片背面" /></label>
      <label class="check wide"><input v-model="record.is_approved" type="checkbox" />审核通过，公开留言与回信</label>
    </template>
    <template v-else-if="tab === 'bookmarks'">
      <label class="field">名称<input v-model.trim="record.title" required maxlength="100" /></label>
      <label class="field">分组<input v-model.trim="record.group" maxlength="60" /></label>
      <label class="field wide">网址<input v-model.trim="record.url" type="url" required maxlength="500" placeholder="https://" /></label>
      <label class="field wide">简介<textarea v-model.trim="record.description" rows="3" maxlength="250" /></label>
      <a v-if="record.id && record.url && !dirty" class="more wide" :href="String(record.url)" target="_blank" rel="noreferrer noopener">打开网址 <ExternalLink :size="16" /></a>
    </template>
    <template v-else-if="tab === 'site'">
      <label class="field">站名<input v-model.trim="record.name" required maxlength="80" /></label>
      <label class="field">署名<input v-model.trim="record.signature" required maxlength="120" /></label>
      <label class="field wide">副标题<input v-model.trim="record.subtitle" required maxlength="200" /></label>
      <label class="field wide">网站介绍<textarea v-model.trim="record.intro" rows="5" required maxlength="2000" /></label>
    </template>
    <template v-if="['vault','content','characters'].includes(tab)">
      <label class="field wide">{{ tab === 'characters' ? '角色图' : '封面' }}（最多 8 MB）
        <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" @change="pick($event)" />
      </label>
      <label v-if="record[pictureKey(tab)]" class="check wide">
        <input type="checkbox" @change="emit('removeImage', ($event.target as HTMLInputElement).checked)" />移除原图
      </label>
    </template>
    <label v-if="['anime','characters','places','bookmarks'].includes(tab)" class="check wide">
      <input v-model="record.is_public" type="checkbox" @change="!record.is_public && tab === 'characters' && (record.is_home_guide = false)" />
      {{ tab === 'bookmarks' ? '显示在公开友链（取消后只在私人导航可见）' : '公开展示' }}
    </label>
    <p v-if="problem" role="alert" class="problem wide">{{ problem }}</p>
  </div>
</template>

<style scoped>
.fields { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 16px; }
.wide { grid-column: 1/-1; }
.received { background: #fff6ec; border: 1px solid #f1dfc8; padding: 18px; border-radius: 14px; }
.received p { margin: 10px 0; white-space: pre-wrap; }
.received time { font-size: 13px; color: var(--muted); }
details { padding: 12px 16px; border: 1px dashed #b6cee7; border-radius: 14px; }
summary { font-size: 14px; color: var(--blue-dark); }
summary svg { vertical-align: middle; }
.attachment { display: grid; gap: 12px; margin: 14px 0; }
.gallery { padding: 14px; background: #f3f8ff; border: 1px solid var(--edge); border-radius: 14px; }
.gallery-head { display: grid; gap: 4px; margin-bottom: 12px; }
.gallery-upload { display: grid; justify-content: start; }
.cutout-preview { padding: 12px; margin-top: 12px; border: 1px solid var(--edge); border-radius: 12px; background: white; }
.cutout-comparison { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 12px; margin-bottom: 12px; }
.cutout-comparison img { width: 100%; height: clamp(150px, 37vw, 320px); object-fit: contain; border-radius: 8px; background: conic-gradient(#e6eef8 25%, #f6f9ff 0 50%, #e6eef8 0 75%, #f6f9ff 0) 0 0 / 16px 16px; }
.cutout-comparison figcaption { margin-top: 6px; }
.cutout-preview .actions { flex-wrap: wrap; }
.gallery-grid { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(100%,160px),1fr)); gap: 12px; margin-top: 14px; }
.gallery-grid figure { min-width: 0; margin: 0; padding: 9px; background: white; border-radius: 10px; }
.gallery-grid img { display: block; width: 100%; height: 112px; object-fit: contain; background: #e7effa; border-radius: 8px; }
.gallery-grid figcaption { margin-block: 7px; overflow-wrap: anywhere; }
.gallery-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.gallery-actions .danger { color: #a82c46; }
.manual-cutout { position: relative; overflow: hidden; }
.manual-cutout input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
.manual-cutout:focus-within { outline: 2px solid var(--blue); outline-offset: 3px; }
.remote-image { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 10px; align-items: end; margin-top: 12px; }
.remote-image .check { margin: 0; }
@media(max-width:580px) { .remote-image { grid-template-columns: minmax(0,1fr); } }
@media(max-width:580px) { .fields { grid-template-columns: minmax(0,1fr); } }
</style>
