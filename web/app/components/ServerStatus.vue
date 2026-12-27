<script setup lang="ts">
import { Activity, HardDrive, Image, MemoryStick, RefreshCw, Server } from '@lucide/vue'
type Status = {
  database:{available:boolean;latency_ms:number|null}; disk:{total:number;free:number;used:number}|null
  media:{files:number;bytes:number;partial:boolean}; memory:{total:number;available:number}|null
  load:number[]|null; cpu_count:number|null; uptime_seconds:number; gallery_limit_per_character:number
  foreground_model_present:boolean; checked_at:string
}
const { change } = useOwner()
const data = ref<Status>()
const problem = ref('')
const busy = ref(false)
function size(bytes:number) {
  const units=['B','KB','MB','GB']; let value=bytes; let i=0
  while(value>=1024 && i<units.length-1){value/=1024;i++}
  return value.toFixed(value>=10||i===0?0:1)+' '+units[i]
}
async function refresh() {
  busy.value=true; problem.value=''
  try { data.value=await change<Status>('/api/owner/status','GET') }
  catch (err) { problem.value=messageFrom(err, '暂时无法读取服务器状态。') }
  finally { busy.value=false }
}
onMounted(refresh)
</script>
<template>
  <section class="server-status panel">
    <div class="status-head"><div><h3><Server :size="19" />服务器状态</h3><p class="muted">只显示容量、媒体和连接摘要，不暴露路径或凭证。</p></div><button class="btn ghost" :disabled="busy" @click="refresh"><RefreshCw :size="16" />{{ busy ? '读取中…' : '刷新' }}</button></div>
    <p v-if="problem" class="problem" role="alert">{{ problem }}</p>
    <div v-if="data" class="status-grid">
      <div><Activity :size="18" /><strong>{{ data.database.available ? '数据库正常' : '数据库异常' }}</strong><small>{{ data.database.latency_ms ?? '—' }} ms</small></div>
      <div><HardDrive :size="18" /><strong>{{ data.disk ? size(data.disk.free) + ' 可用' : '磁盘不可读' }}</strong><small>{{ data.disk ? size(data.disk.total) + ' 总量' : '—' }}</small></div>
      <div><Image :size="18" /><strong>{{ data.media.files }} 个媒体文件</strong><small>{{ size(data.media.bytes) }}{{ data.media.partial ? '（部分统计）' : '' }}</small></div>
      <div><MemoryStick :size="18" /><strong>{{ data.memory ? size(data.memory.available) + ' 可用内存' : '内存不可读' }}</strong><small>{{ data.cpu_count || '—' }} 核 CPU</small></div>
    </div>
    <p v-if="data" class="muted status-foot">透明抠图模型{{ data.foreground_model_present ? '已就绪' : '未安装，将使用保守处理' }} · 已运行 {{ Math.floor(data.uptime_seconds / 60) }} 分钟</p>
  </section>
</template>
<style scoped>
.server-status { margin-top:22px; padding:18px; }
.status-head { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.status-head h3 { display:flex; align-items:center; gap:8px; font-size:17px; }
.status-grid { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin-top:16px; }
.status-grid > div { display:grid; grid-template-columns:auto 1fr; gap:2px 8px; padding:12px; border-radius:12px; background:#f3f8ff; }
.status-grid svg { grid-row:1/3; color:var(--blue); }
.status-grid strong,.status-grid small { overflow-wrap:anywhere; }
.status-grid small { color:var(--muted); }
.status-foot { margin-top:12px; }
@media(max-width:700px){.status-grid{grid-template-columns:repeat(2,minmax(0,1fr));}.status-head{align-items:flex-start;flex-direction:column;}}
</style>
