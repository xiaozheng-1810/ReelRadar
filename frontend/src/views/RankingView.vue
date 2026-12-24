<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowDownRight, ArrowUpRight, ExternalLink, Eye, ImageOff, RefreshCw, Trash2, Video } from 'lucide-vue-next'
import { api, authUrl, downloadFile } from '../api'
import { error as toastError, success, warning } from '../toast'
import { formatBytes, formatCompact, formatDate, formatNumber } from '../format'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import Drawer from '../components/Drawer.vue'
import EmptyState from '../components/EmptyState.vue'
import LoadingState from '../components/LoadingState.vue'
import VideoCard from '../components/VideoCard.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const refreshing = ref(false)
const errorText = ref('')
const conditions = ref([])
const selectedConditionId = ref('')
const payload = ref(null)
const detailOpen = ref(false)
const detailLoading = ref(false)
const detail = ref(null)
const deleteOpen = ref(false)
const deleteTarget = ref(null)
const deleteReason = ref('')
const deleting = ref(false)

const snapshot = computed(() => payload.value?.snapshot || null)
const ranked = computed(() => snapshot.value?.ranked || [])
const dropped = computed(() => snapshot.value?.dropped || [])
const history = computed(() => payload.value?.history || [])
const summary = computed(() => snapshot.value?.summary || {})
const selectedCondition = computed(() => conditions.value.find((item) => String(item.id) === String(selectedConditionId.value)))

async function loadConditions() {
  const data = await api.get('/api/conditions')
  conditions.value = data.items || []
  const queryId = route.query.condition_id ? String(route.query.condition_id) : ''
  if (queryId && conditions.value.some((item) => String(item.id) === queryId)) selectedConditionId.value = queryId
  else if (selectedConditionId.value && !conditions.value.some((item) => String(item.id) === selectedConditionId.value)) selectedConditionId.value = ''
  else if (!selectedConditionId.value && conditions.value.length) selectedConditionId.value = String(conditions.value[0].id)
}

async function loadRanking() {
  loading.value = true
  errorText.value = ''
  try {
    await loadConditions()
    const query = selectedConditionId.value ? `?condition_id=${selectedConditionId.value}` : ''
    payload.value = await api.get(`/api/ranking${query}`)
  } catch (error) {
    errorText.value = error.message
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function onConditionChange() {
  router.replace({ path: '/ranking', query: selectedConditionId.value ? { condition_id: selectedConditionId.value } : {} })
  loadRanking()
}

async function refresh() {
  refreshing.value = true
  await loadRanking()
}

async function openDetail(video) {
  detailOpen.value = true
  detailLoading.value = true
  detail.value = null
  try {
    const response = await api.get(`/api/videos/${video.id}`)
    detail.value = response.video
  } catch (error) {
    toastError(error.message)
    detailOpen.value = false
  } finally {
    detailLoading.value = false
  }
}

function askDelete(video) {
  deleteTarget.value = video
  deleteReason.value = ''
  deleteOpen.value = true
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await api.delete(`/api/videos/${deleteTarget.value.id}`, { reason: deleteReason.value })
    success('作品已移入回收站，后续再次抓取不会自动恢复')
    deleteOpen.value = false
    detailOpen.value = false
    await loadRanking()
  } catch (error) {
    toastError(error.message)
  } finally {
    deleting.value = false
  }
}

async function downloadDetailVideo() {
  if (!detail.value?.files?.video?.url) return
  try {
    const filename = `${detail.value.author_name || '素材'}_${detail.value.platform_video_id}.mp4`
    await downloadFile(detail.value.files.video.url, filename)
    success('视频已开始下载')
  } catch (error) {
    toastError(error.message)
  }
}

const detailVideoUrl = computed(() => detail.value?.files?.video?.url ? authUrl(detail.value.files.video.url) : '')
const detailCoverUrl = computed(() => detail.value?.files?.cover?.url ? authUrl(detail.value.files.cover.url) : '')

watch(() => route.query.condition_id, (value) => {
  if (value && String(value) !== selectedConditionId.value) {
    selectedConditionId.value = String(value)
    loadRanking()
  }
})

onMounted(loadRanking)
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">当前榜单</h1>
        <p class="page-subtitle">查看某个筛选条件下最近一次抓取的前十条，以及相比上次的新增、保留、上升、下降和移出。</p>
      </div>
      <div class="header-actions">
        <select v-model="selectedConditionId" class="select" style="min-width:220px" @change="onConditionChange">
          <option value="">全部条件的最新快照</option>
          <option v-for="item in conditions" :key="item.id" :value="String(item.id)">{{ item.name }}</option>
        </select>
        <button class="btn" :disabled="refreshing" @click="refresh"><RefreshCw :size="16" :class="{ spin: refreshing }" />刷新</button>
      </div>
    </div>

    <LoadingState v-if="loading" label="正在读取榜单快照…" />
    <div v-else-if="errorText" class="card card-pad"><EmptyState title="榜单加载失败" :message="errorText"><button class="btn btn-primary" @click="loadRanking">重试</button></EmptyState></div>
    <EmptyState v-else-if="!snapshot" title="还没有可查看的榜单" message="请选择筛选条件并完成一次抓取，系统会保存前十条快照。">
      <router-link class="btn btn-primary" to="/conditions">去创建或抓取条件</router-link>
    </EmptyState>
    <template v-else>
      <section class="card card-pad mb-16">
        <div class="row between wrap">
          <div>
            <div class="row wrap"><h2 class="card-title">{{ selectedCondition?.name || payload.condition?.name || '最新快照' }}</h2><span class="pill pill-info">共 {{ formatNumber(snapshot.total_results) }} 条结果</span></div>
            <div class="small muted mt-8">抓取时间：{{ formatDate(snapshot.captured_at) }} · 本快照保存前 {{ snapshot.summary?.top_n || ranked.length }} 条</div>
          </div>
          <div class="row wrap">
            <span class="pill pill-success">新增 {{ summary.new_count || 0 }}</span>
            <span class="pill pill-neutral">保留 {{ summary.retained_count || 0 }}</span>
            <span class="pill pill-danger">移出 {{ summary.dropped_count || 0 }}</span>
            <span class="pill pill-success"><ArrowUpRight :size="12" />上升 {{ summary.moved_up || 0 }}</span>
            <span class="pill pill-danger"><ArrowDownRight :size="12" />下降 {{ summary.moved_down || 0 }}</span>
            <span class="pill pill-warning">删除抑制 {{ summary.suppressed_deleted_count || 0 }}</span>
          </div>
        </div>

        <div v-if="history.length > 1" class="row wrap mt-16" style="gap:7px">
          <span class="tiny muted">历史快照：</span>
          <span v-for="item in history.slice(-6)" :key="item.id" class="tag" :title="formatDate(item.captured_at)">{{ formatDate(item.captured_at).slice(5, 16) }} · 新 {{ item.new_count }} / 移 {{ item.dropped_count }}</span>
        </div>
      </section>

      <div class="row between wrap mb-12">
        <div><h2 class="card-title">前十条素材</h2><div class="card-subtitle">点击卡片详情可播放本地视频、查看文件哈希和历史指标</div></div>
        <span class="small muted">排名变化以本条件上一次成功快照为基准</span>
      </div>
      <div v-if="ranked.length" class="video-grid">
        <VideoCard v-for="item in ranked" :key="item.id" :video="item.video" @open="openDetail(item.video)" @delete="askDelete(item.video)" />
      </div>
      <EmptyState v-else title="本次快照没有排名项" message="可能是抓取时没有可读取的素材卡片，请查看任务日志。" />

      <section v-if="dropped.length" class="mt-24">
        <div class="row between wrap mb-12"><div><h2 class="card-title">本次移出前 10</h2><div class="card-subtitle">以下作品上次在前十，这次未进入前十</div></div></div>
        <div class="grid grid-2">
          <div v-for="item in dropped" :key="item.id" class="card card-pad row wrap" style="gap:12px">
            <div class="rank-badge" style="position:static;background:var(--bg-soft);color:var(--ink-soft)">#{{ item.previous_rank }}</div>
            <div class="grow"><div style="font-weight:700">{{ item.video.title }}</div><div class="small muted mt-8">{{ item.video.author_name }} · 上次第 {{ item.previous_rank }} 名</div></div>
            <button class="btn btn-sm" @click="openDetail(item.video)"><Eye :size="14" />详情</button>
          </div>
        </div>
      </section>
    </template>

    <Drawer :open="detailOpen" :title="detail?.title || '作品详情'" :subtitle="detail ? `${detail.author_name || '未知账号'} · 抖音视频 ${detail.platform_video_id}` : '正在读取作品详情'" large @close="detailOpen = false">
      <LoadingState v-if="detailLoading" label="正在读取作品详情…" />
      <template v-else-if="detail">
        <div v-if="detailVideoUrl" class="player"><video :src="detailVideoUrl" :poster="detailCoverUrl || undefined" controls preload="metadata" /></div>
        <div v-else class="player-fallback">
          <div><ImageOff :size="30" style="margin:0 auto 8px" /><div style="font-weight:700;color:#fff">本地视频暂不可用</div><div class="small" style="color:#c9c5bd;margin-top:6px">{{ detail.files?.video?.error || '尚未抓到本地视频文件' }}</div><img v-if="detailCoverUrl" :src="detailCoverUrl" :alt="detail.title" style="max-height:220px;margin:16px auto 0;border-radius:10px;object-fit:cover" /></div>
        </div>
        <div class="row wrap mt-16">
          <button v-if="detailVideoUrl" class="btn btn-primary" @click="downloadDetailVideo"><Video :size="15" />下载本地视频</button>
          <a v-if="detail.source_url" class="btn" :href="detail.source_url" target="_blank" rel="noreferrer"><ExternalLink :size="15" />打开抖音来源</a>
          <button v-if="!detail.deleted_at" class="btn btn-danger-ghost" @click="askDelete(detail)"><Trash2 :size="15" />移入回收站</button>
        </div>
        <div v-if="detail.deleted_at" class="alert alert-warning mt-16">该作品在回收站中，最近一次抓取不会自动恢复它。删除原因：{{ detail.delete_reason || '未填写' }}</div>
        <div class="detail-grid mt-20">
          <div class="detail-item"><span>跑量分</span><strong>{{ detail.run_score ?? 0 }}</strong></div>
          <div class="detail-item"><span>粉丝数</span><strong>{{ detail.followers_text || formatCompact(detail.followers_value) }}</strong></div>
          <div class="detail-item"><span>投放周期</span><strong>{{ detail.delivery_days || 0 }} 天 · {{ detail.delivery_period || '-' }}</strong></div>
          <div class="detail-item"><span>互动数据</span><strong>赞 {{ formatNumber(detail.like_count) }} · 评 {{ formatNumber(detail.comment_count) }} · 享 {{ formatNumber(detail.share_count) }}</strong></div>
          <div class="detail-item"><span>视频文件</span><strong>{{ detail.has_video ? `已保存 · ${formatBytes(detail.files.video.size_bytes)}` : '未保存' }}</strong></div>
          <div class="detail-item"><span>封面文件</span><strong>{{ detail.has_cover ? `已保存 · ${formatBytes(detail.files.cover.size_bytes)}` : '未保存' }}</strong></div>
        </div>
        <div class="mt-20">
          <div class="card-title" style="font-size:14px">文件校验</div>
          <div class="detail-grid mt-12">
            <div class="detail-item full" style="grid-column:1/-1"><span>视频 SHA-256</span><strong class="mono small">{{ detail.files?.video?.sha256 || '暂无' }}</strong></div>
            <div class="detail-item full" style="grid-column:1/-1"><span>封面 SHA-256</span><strong class="mono small">{{ detail.files?.cover?.sha256 || '暂无' }}</strong></div>
          </div>
        </div>
        <div class="mt-20">
          <div class="card-title" style="font-size:14px">排名历史</div>
          <div class="history-list mt-8">
            <div v-for="item in detail.rank_history || []" :key="`${item.snapshot_id}-${item.rank}`" class="history-item"><span>{{ formatDate(item.captured_at) }}</span><strong>{{ item.rank ? `第 ${item.rank} 名` : '移出前十' }} · {{ item.change_type }}</strong></div>
            <div v-if="!(detail.rank_history || []).length" class="small muted">暂无排名历史</div>
          </div>
        </div>
        <div class="mt-20">
          <div class="card-title" style="font-size:14px">指标历史</div>
          <div class="history-list mt-8">
            <div v-for="item in (detail.metric_history || []).slice(0, 8)" :key="item.captured_at" class="history-item"><span>{{ formatDate(item.captured_at) }}</span><span>跑量分 {{ item.metrics?.run_score ?? 0 }} · 赞 {{ formatNumber(item.metrics?.like_count) }}</span></div>
            <div v-if="!(detail.metric_history || []).length" class="small muted">暂无指标历史</div>
          </div>
        </div>
      </template>
    </Drawer>

    <ConfirmDialog :open="deleteOpen" title="移入回收站？" message="移入回收站后，该作品再次被抓取时不会自动恢复。可在回收站中手动恢复。" confirm-text="移入回收站" danger :loading="deleting" @confirm="confirmDelete" @cancel="deleteOpen = false">
      <div class="field"><label class="label">删除原因（可选）</label><input v-model="deleteReason" class="input" maxlength="500" placeholder="例如：素材已下架、重复内容" /></div>
    </ConfirmDialog>
  </div>
</template>
