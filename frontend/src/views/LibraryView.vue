<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { Download, Eye, ExternalLink, ImageOff, LayoutGrid, List, RefreshCw, RotateCcw, Search, Trash2 } from 'lucide-vue-next'
import { api, authUrl, downloadFile } from '../api'
import { error as toastError, success, warning } from '../toast'
import { formatBytes, formatCompact, formatDate, formatNumber } from '../format'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import Drawer from '../components/Drawer.vue'
import EmptyState from '../components/EmptyState.vue'
import LoadingState from '../components/LoadingState.vue'
import Pagination from '../components/Pagination.vue'

const props = defineProps({ mode: { type: String, default: 'library' } })
const isTrash = computed(() => props.mode === 'trash')
const loading = ref(true)
const errorText = ref('')
const items = ref([])
const conditions = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = 24
const pages = ref(0)
const search = ref('')
const conditionId = ref('')
const sort = ref('last_seen')
const hasVideo = ref('')
const viewMode = ref('table')
const selectedIds = ref([])
const exporting = ref(false)
const deleteOpen = ref(false)
const deleteTargets = ref([])
const deleteReason = ref('')
const deleting = ref(false)
const purgeOpen = ref(false)
const purgeTargets = ref([])
const purging = ref(false)
const detailOpen = ref(false)
const detailLoading = ref(false)
const detail = ref(null)

const selectedSet = computed(() => new Set(selectedIds.value))
const allSelected = computed(() => items.value.length > 0 && items.value.every((item) => selectedSet.value.has(item.id)))
const detailVideoUrl = computed(() => detail.value?.files?.video?.url ? authUrl(detail.value.files.video.url) : '')
const detailCoverUrl = computed(() => detail.value?.files?.cover?.url ? authUrl(detail.value.files.cover.url) : '')

function coverUrl(video) {
  return video.files?.cover?.url ? authUrl(video.files.cover.url) : ''
}

function buildQuery(includePaging = true, forSelected = false) {
  const query = new URLSearchParams()
  query.set('deleted', String(isTrash.value))
  if (search.value.trim()) query.set('search', search.value.trim())
  if (conditionId.value) query.set('condition_id', conditionId.value)
  if (sort.value) query.set('sort', sort.value)
  if (hasVideo.value !== '') query.set('has_video', hasVideo.value)
  if (forSelected && selectedIds.value.length) query.set('ids', selectedIds.value.join(','))
  if (includePaging) { query.set('page', String(page.value)); query.set('page_size', String(pageSize)) }
  return query.toString()
}

async function loadConditions() {
  try {
    const payload = await api.get('/api/conditions')
    conditions.value = payload.items || []
  } catch { /* filters can still work without condition options */ }
}

async function loadVideos(silent = false) {
  if (!silent) loading.value = true
  errorText.value = ''
  try {
    const payload = await api.get(`/api/videos?${buildQuery(true)}`)
    items.value = payload.items || []
    total.value = payload.total || 0
    pages.value = payload.pages || 0
    if (page.value > 1 && items.value.length === 0 && total.value > 0) { page.value = 1; await loadVideos(true) }
  } catch (error) {
    if (!silent) errorText.value = error.message
  } finally {
    loading.value = false
  }
}

function applyFilters() { page.value = 1; selectedIds.value = []; loadVideos() }
function resetFilters() { search.value = ''; conditionId.value = ''; sort.value = 'last_seen'; hasVideo.value = ''; page.value = 1; selectedIds.value = []; loadVideos() }
function changePage(value) { page.value = value; loadVideos(); window.scrollTo({ top: 0, behavior: 'smooth' }) }

function toggleSelect(id) {
  const set = new Set(selectedIds.value)
  if (set.has(id)) set.delete(id); else set.add(id)
  selectedIds.value = [...set]
}
function toggleAll() {
  if (allSelected.value) selectedIds.value = []
  else selectedIds.value = [...new Set([...selectedIds.value, ...items.value.map((item) => item.id)])]
}

function askDelete(ids) {
  deleteTargets.value = [...new Set(ids)]
  deleteReason.value = ''
  deleteOpen.value = true
}
async function confirmDelete() {
  if (!deleteTargets.value.length) return
  deleting.value = true
  try {
    await api.post(`/api/videos/bulk-delete?reason=${encodeURIComponent(deleteReason.value.trim())}`, { ids: deleteTargets.value })
    success(`已移入回收站 ${deleteTargets.value.length} 条；后续再次抓取不会自动恢复`)
    deleteOpen.value = false
    selectedIds.value = selectedIds.value.filter((id) => !deleteTargets.value.includes(id))
    await loadVideos(true)
  } catch (error) { toastError(error.message) } finally { deleting.value = false }
}

async function restore(ids) {
  try {
    const result = await api.post('/api/videos/restore', { ids })
    success(`已恢复 ${result.changed || ids.length} 条作品`)
    selectedIds.value = selectedIds.value.filter((id) => !ids.includes(id))
    await loadVideos(true)
  } catch (error) { toastError(error.message) }
}

function askPurge(ids) { purgeTargets.value = [...ids]; purgeOpen.value = true }
async function confirmPurge() {
  purging.value = true
  try {
    const result = await api.post('/api/videos/purge', { ids: purgeTargets.value })
    success(`已彻底删除 ${result.purged || purgeTargets.value.length} 条作品及无引用文件`)
    purgeOpen.value = false
    selectedIds.value = selectedIds.value.filter((id) => !purgeTargets.value.includes(id))
    await loadVideos(true)
  } catch (error) { toastError(error.message) } finally { purging.value = false }
}

async function exportFile(format) {
  exporting.value = true
  try {
    const query = buildQuery(false, selectedIds.value.length > 0)
    const suffix = `format=${format}&${query}`
    const filename = `${isTrash.value ? '回收站' : '作品库'}_${new Date().toISOString().slice(0, 10)}.${format === 'json' ? 'json' : 'csv'}`
    await downloadFile(`/api/videos/export?${suffix}`, filename)
    success(`已导出${selectedIds.value.length ? '已选作品' : '当前筛选结果'}（${format.toUpperCase()}）`)
  } catch (error) { toastError(error.message) } finally { exporting.value = false }
}

async function openDetail(video) {
  detailOpen.value = true; detailLoading.value = true; detail.value = null
  try { detail.value = (await api.get(`/api/videos/${video.id}`)).video } catch (error) { toastError(error.message); detailOpen.value = false } finally { detailLoading.value = false }
}
async function downloadDetail() {
  if (!detail.value?.files?.video?.url) return
  try { await downloadFile(detail.value.files.video.url, `${detail.value.author_name || '素材'}_${detail.value.platform_video_id}.mp4`); success('视频已开始下载') } catch (error) { toastError(error.message) }
}

watch(() => props.mode, () => { page.value = 1; selectedIds.value = []; loadVideos() })
onMounted(async () => { await Promise.all([loadConditions(), loadVideos()]) })
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">{{ isTrash ? '回收站' : '作品库' }}</h1>
        <p class="page-subtitle">{{ isTrash ? '回收站里的作品再次被抓到也不会自动恢复；可手动恢复或彻底删除。' : '统一管理本地保存的素材、封面和投放指标。删除默认进入回收站，不会直接丢失文件。' }}</p>
      </div>
      <div class="header-actions">
        <span v-if="!isTrash" class="tag">本地作品 {{ formatNumber(total) }} 条</span>
        <button class="btn" :disabled="exporting" @click="exportFile('csv')"><Download :size="16" />导出 CSV</button>
        <button class="btn" :disabled="exporting" @click="exportFile('json')"><Download :size="16" />导出 JSON</button>
        <button class="btn" @click="loadVideos()"><RefreshCw :size="16" />刷新</button>
      </div>
    </div>

    <section class="card card-pad mb-16">
      <div class="toolbar" style="margin-bottom:0">
        <div class="grow"><div class="field"><label class="label">搜索作品</label><input v-model="search" class="input" placeholder="标题、账号或抖音视频 ID" @keyup.enter="applyFilters" /></div></div>
        <div class="field" style="min-width:180px"><label class="label">筛选条件</label><select v-model="conditionId" class="select"><option value="">全部条件</option><option v-for="item in conditions" :key="item.id" :value="item.id">{{ item.name }}</option></select></div>
        <div class="field" style="min-width:135px"><label class="label">视频文件</label><select v-model="hasVideo" class="select"><option value="">全部</option><option value="true">已有本地视频</option><option value="false">缺少视频</option></select></div>
        <div class="field" style="min-width:140px"><label class="label">排序</label><select v-model="sort" class="select"><option value="last_seen">最近发现</option><option value="first_seen">最早发现</option><option value="run_score">跑量分最高</option><option value="likes">点赞最多</option><option value="delivery_days">投放天数最长</option></select></div>
        <div class="field" style="justify-content:flex-end"><button class="btn btn-primary" @click="applyFilters"><Search :size="15" />筛选</button></div>
        <div class="field" style="justify-content:flex-end"><button class="btn btn-ghost" @click="resetFilters">重置</button></div>
      </div>
    </section>

    <div class="row between wrap mb-12">
      <div class="row wrap"><label class="checkbox"><input type="checkbox" :checked="allSelected" @change="toggleAll" />全选当前页</label><span v-if="selectedIds.length" class="pill pill-info">已选择 {{ selectedIds.length }} 条（跨页保留）</span></div>
      <div class="row wrap">
        <div v-if="!isTrash" class="row wrap"><button class="btn btn-sm btn-danger-ghost" :disabled="!selectedIds.length" @click="askDelete(selectedIds)"><Trash2 :size="14" />批量移入回收站</button></div>
        <div v-if="isTrash" class="row wrap"><button class="btn btn-sm btn-success" :disabled="!selectedIds.length" @click="restore(selectedIds)"><RotateCcw :size="14" />批量恢复</button><button class="btn btn-sm btn-danger" :disabled="!selectedIds.length" @click="askPurge(selectedIds)"><Trash2 :size="14" />批量彻底删除</button></div>
        <div class="segmented"><button :class="{ active: viewMode === 'table' }" @click="viewMode = 'table'"><List :size="14" />列表</button><button :class="{ active: viewMode === 'cards' }" @click="viewMode = 'cards'"><LayoutGrid :size="14" />卡片</button></div>
      </div>
    </div>

    <LoadingState v-if="loading" label="正在读取作品库…" />
    <div v-else-if="errorText" class="card card-pad"><EmptyState title="作品库加载失败" :message="errorText"><button class="btn btn-primary" @click="loadVideos()">重试</button></EmptyState></div>
    <EmptyState v-else-if="!items.length" :title="isTrash ? '回收站是空的' : '作品库还是空的'" :message="isTrash ? '被移入回收站的作品会出现在这里。' : '完成一次抓取后，保存的视频和封面会出现在作品库。'"><router-link v-if="!isTrash" class="btn btn-primary" to="/conditions">去抓取素材</router-link></EmptyState>

    <template v-else>
      <section v-if="viewMode === 'table'" class="card">
        <div class="table-wrap">
          <table>
            <thead><tr><th class="checkbox-cell"><input type="checkbox" :checked="allSelected" @change="toggleAll" /></th><th>作品</th><th>账号</th><th>指标</th><th>文件</th><th>{{ isTrash ? '删除信息' : '最近发现' }}</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="video in items" :key="video.id">
                <td class="checkbox-cell"><input type="checkbox" :checked="selectedSet.has(video.id)" @change="toggleSelect(video.id)" /></td>
                <td style="min-width:300px"><div class="row" style="align-items:flex-start"><div style="width:64px;height:50px;border-radius:9px;overflow:hidden;background:var(--bg-soft);flex:0 0 auto"><img v-if="coverUrl(video)" :src="coverUrl(video)" :alt="video.title" style="width:100%;height:100%;object-fit:cover" /><div v-else class="cover-fallback"><ImageOff :size="18" /></div></div><div class="grow"><div style="font-weight:700;line-height:1.45">{{ video.title || '未命名素材' }}</div><div class="tiny muted mt-8">抖音 {{ video.platform_video_id }} · 首次发现 {{ formatDate(video.first_seen_at) }}</div></div></div></td>
                <td><div style="font-weight:700">{{ video.author_name || '未知账号' }}</div><div class="tiny muted mt-8">粉丝 {{ formatCompact(video.followers_value) }}</div></td>
                <td><div class="small">跑量分 <strong>{{ video.run_score ?? 0 }}</strong> · 投放 {{ video.delivery_days || 0 }} 天</div><div class="tiny muted mt-8">赞 {{ formatNumber(video.like_count) }} · 评 {{ formatNumber(video.comment_count) }} · 享 {{ formatNumber(video.share_count) }}</div></td>
                <td><div class="row wrap"><span class="pill" :class="video.has_video ? 'pill-success' : 'pill-warning'">视频{{ video.has_video ? '已存' : '缺失' }}</span><span class="pill" :class="video.has_cover ? 'pill-success' : 'pill-warning'">封面{{ video.has_cover ? '已存' : '缺失' }}</span></div><div class="tiny muted mt-8">{{ formatBytes(video.files?.video?.size_bytes) }}</div></td>
                <td><template v-if="isTrash"><div class="small">{{ formatDate(video.deleted_at) }}</div><div class="tiny muted mt-8">{{ video.delete_reason || '未填写原因' }}</div></template><template v-else><div class="small">{{ formatDate(video.last_seen_at) }}</div><div class="tiny muted mt-8">排名 {{ video.latest_rank || '-' }}</div></template></td>
                <td><div class="table-actions"><button class="btn btn-sm" @click="openDetail(video)"><Eye :size="14" />详情</button><button v-if="!isTrash" class="btn btn-sm btn-danger-ghost" @click="askDelete([video.id])"><Trash2 :size="14" />删除</button><button v-if="isTrash" class="btn btn-sm btn-success" @click="restore([video.id])"><RotateCcw :size="14" />恢复</button><button v-if="isTrash" class="btn btn-sm btn-danger-ghost" @click="askPurge([video.id])"><Trash2 :size="14" />彻底删除</button></div></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-else class="grid grid-3">
        <article v-for="video in items" :key="video.id" class="video-card">
          <div class="cover-wrap"><img v-if="coverUrl(video)" :src="coverUrl(video)" :alt="video.title" loading="lazy" /><div v-else class="cover-fallback"><ImageOff :size="24" /></div><label class="checkbox" style="position:absolute;top:10px;left:10px;background:rgba(255,255,255,.9);padding:4px 7px;border-radius:8px"><input type="checkbox" :checked="selectedSet.has(video.id)" @change="toggleSelect(video.id)" /></label></div>
          <div class="video-body"><div class="video-title">{{ video.title || '未命名素材' }}</div><div class="author-row"><span class="author-avatar">{{ (video.author_name || '?').slice(0, 1) }}</span><span class="truncate">{{ video.author_name || '未知账号' }} · 粉丝 {{ formatCompact(video.followers_value) }}</span></div><div class="metrics"><span class="metric">跑量分 <strong>{{ video.run_score ?? 0 }}</strong></span><span class="metric">投放 <strong>{{ video.delivery_days || 0 }} 天</strong></span><span class="pill" :class="video.has_video ? 'pill-success' : 'pill-warning'">{{ video.has_video ? '本地视频已存' : '缺少视频' }}</span></div><div v-if="isTrash" class="alert alert-warning tiny">删除于 {{ formatDate(video.deleted_at) }} · {{ video.delete_reason || '未填写原因' }}</div><div class="video-actions"><button class="btn btn-sm" @click="openDetail(video)"><Eye :size="14" />详情</button><button v-if="!isTrash" class="btn btn-sm btn-danger-ghost" @click="askDelete([video.id])"><Trash2 :size="14" />移入回收站</button><button v-if="isTrash" class="btn btn-sm btn-success" @click="restore([video.id])"><RotateCcw :size="14" />恢复</button><button v-if="isTrash" class="btn btn-sm btn-danger-ghost" @click="askPurge([video.id])"><Trash2 :size="14" />彻底删除</button></div></div>
        </article>
      </section>
      <Pagination :page="page" :pages="pages" :total="total" :page-size="pageSize" @change="changePage" />
    </template>

    <Drawer :open="detailOpen" :title="detail?.title || '作品详情'" :subtitle="detail ? `${detail.author_name || '未知账号'} · 抖音 ${detail.platform_video_id}` : '正在读取作品详情'" large @close="detailOpen = false">
      <LoadingState v-if="detailLoading" label="正在读取作品详情…" />
      <template v-else-if="detail">
        <div v-if="detailVideoUrl" class="player"><video :src="detailVideoUrl" :poster="detailCoverUrl || undefined" controls preload="metadata" /></div>
        <div v-else class="player-fallback"><div><ImageOff :size="30" style="margin:0 auto 8px" /><strong>本地视频暂不可用</strong><div class="small" style="color:#c9c5bd;margin-top:6px">{{ detail.files?.video?.error || '尚未抓到本地视频文件' }}</div><img v-if="detailCoverUrl" :src="detailCoverUrl" style="max-height:220px;margin:16px auto 0;border-radius:10px" /></div></div>
        <div class="row wrap mt-16"><button v-if="detailVideoUrl" class="btn btn-primary" @click="downloadDetail"><Download :size="15" />下载本地视频</button><a v-if="detail.source_url" class="btn" :href="detail.source_url" target="_blank" rel="noreferrer"><ExternalLink :size="15" />打开抖音来源</a><button v-if="!detail.deleted_at" class="btn btn-danger-ghost" @click="askDelete([detail.id])"><Trash2 :size="15" />移入回收站</button><button v-if="detail.deleted_at" class="btn btn-success" @click="restore([detail.id]); detailOpen = false"><RotateCcw :size="15" />恢复作品</button><button v-if="detail.deleted_at" class="btn btn-danger" @click="askPurge([detail.id])"><Trash2 :size="15" />彻底删除</button></div>
        <div v-if="detail.deleted_at" class="alert alert-warning mt-16">该作品在回收站中，再次抓取不会自动恢复。删除原因：{{ detail.delete_reason || '未填写' }}</div>
        <div class="detail-grid mt-20"><div class="detail-item"><span>跑量分</span><strong>{{ detail.run_score ?? 0 }}</strong></div><div class="detail-item"><span>粉丝数</span><strong>{{ detail.followers_text || formatCompact(detail.followers_value) }}</strong></div><div class="detail-item"><span>投放周期</span><strong>{{ detail.delivery_days || 0 }} 天 · {{ detail.delivery_period || '-' }}</strong></div><div class="detail-item"><span>互动数据</span><strong>赞 {{ formatNumber(detail.like_count) }} · 评 {{ formatNumber(detail.comment_count) }} · 享 {{ formatNumber(detail.share_count) }}</strong></div><div class="detail-item"><span>视频文件</span><strong>{{ detail.has_video ? `已保存 · ${formatBytes(detail.files.video.size_bytes)}` : '未保存' }}</strong></div><div class="detail-item"><span>封面文件</span><strong>{{ detail.has_cover ? `已保存 · ${formatBytes(detail.files.cover.size_bytes)}` : '未保存' }}</strong></div></div>
        <div class="mt-20"><div class="card-title" style="font-size:14px">文件校验</div><div class="detail-grid mt-12"><div class="detail-item" style="grid-column:1/-1"><span>视频 SHA-256</span><strong class="mono small">{{ detail.files?.video?.sha256 || '暂无' }}</strong></div><div class="detail-item" style="grid-column:1/-1"><span>封面 SHA-256</span><strong class="mono small">{{ detail.files?.cover?.sha256 || '暂无' }}</strong></div></div></div>
        <div class="mt-20"><div class="card-title" style="font-size:14px">排名历史</div><div class="history-list mt-8"><div v-for="item in detail.rank_history || []" :key="`${item.snapshot_id}-${item.rank}`" class="history-item"><span>{{ formatDate(item.captured_at) }}</span><strong>{{ item.rank ? `第 ${item.rank} 名` : '移出前十' }} · {{ item.change_type }}</strong></div><div v-if="!(detail.rank_history || []).length" class="small muted">暂无排名历史</div></div></div>
      </template>
    </Drawer>

    <ConfirmDialog :open="deleteOpen" title="移入回收站？" message="移入回收站后，该作品再次被抓取时不会自动恢复。可在回收站中手动恢复。" confirm-text="移入回收站" danger :loading="deleting" @confirm="confirmDelete" @cancel="deleteOpen = false"><div class="field"><label class="label">删除原因（可选）</label><input v-model="deleteReason" class="input" maxlength="500" placeholder="例如：素材已下架、重复内容" /></div></ConfirmDialog>
    <ConfirmDialog :open="purgeOpen" title="彻底删除作品？" :message="`将永久删除 ${purgeTargets.length} 条作品的数据库记录和本地媒体文件；只会清理没有其他作品引用的文件，此操作不可恢复。`" confirm-text="彻底删除" danger require-text="彻底删除" :loading="purging" @confirm="confirmPurge" @cancel="purgeOpen = false" />
  </div>
</template>
