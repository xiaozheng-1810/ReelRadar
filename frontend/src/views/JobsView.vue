<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { AlertTriangle, Ban, Clock, Eye, ListChecks, Play, RefreshCw, RotateCcw } from 'lucide-vue-next'
import { api } from '../api'
import { error as toastError, success, warning } from '../toast'
import { errorGuidance, formatDate } from '../format'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import Drawer from '../components/Drawer.vue'
import EmptyState from '../components/EmptyState.vue'
import LoadingState from '../components/LoadingState.vue'
import StatusPill from '../components/StatusPill.vue'

const router = useRouter()
const loading = ref(true)
const errorText = ref('')
const jobs = ref([])
const statusFilter = ref('')
const detailOpen = ref(false)
const detailLoading = ref(false)
const detail = ref(null)
const retryOpen = ref(false)
const retryTarget = ref(null)
const retrying = ref(false)
const cancellingId = ref(null)
let timer = null

const filteredJobs = computed(() => jobs.value)
const activeCount = computed(() => jobs.value.filter((job) => ['queued', 'running'].includes(job.status)).length)
const detailGuidance = computed(() => detail.value?.error_code ? errorGuidance(detail.value.error_code) : null)
const timelineSteps = computed(() => {
  const progress = detail.value?.progress || 0
  const steps = [{ label: '启动', min: 2 }, { label: '打开页面', min: 12 }, { label: '筛选条件', min: 22 }, { label: '读取卡片', min: 36 }, { label: '媒体下载', min: 45 }, { label: '写入作品库', min: 94 }, { label: '完成', min: 100 }]
  return steps.map((step) => ({ ...step, state: progress >= step.min ? 'done' : (progress >= step.min - 10 ? 'active' : '') }))
})

function triggerLabel(trigger) {
  return trigger === 'schedule' ? '定时任务' : '手动抓取'
}

async function loadJobs(silent = false) {
  if (!silent) loading.value = true
  errorText.value = ''
  try {
    const query = statusFilter.value ? `?status=${encodeURIComponent(statusFilter.value)}` : ''
    const payload = await api.get(`/api/jobs${query}`, { timeout: 12000 })
    jobs.value = payload.items || []
  } catch (error) {
    if (!silent) errorText.value = error.message
  } finally {
    loading.value = false
    scheduleNext()
  }
}

function scheduleNext() {
  if (timer) window.clearTimeout(timer)
  const hasActive = jobs.value.some((job) => ['queued', 'running'].includes(job.status))
  timer = window.setTimeout(() => loadJobs(true), hasActive ? 4000 : 15000)
}

async function openDetail(job) {
  detailOpen.value = true
  detailLoading.value = true
  detail.value = null
  try {
    const payload = await api.get(`/api/jobs/${job.id}`)
    detail.value = payload.job
  } catch (error) {
    toastError(error.message)
    detailOpen.value = false
  } finally {
    detailLoading.value = false
  }
}

async function refreshDetail() {
  if (!detail.value) return
  try {
    const payload = await api.get(`/api/jobs/${detail.value.id}`)
    detail.value = payload.job
  } catch { /* next poll handles */ }
}

async function cancelJob(job) {
  cancellingId.value = job.id
  try {
    await api.post(`/api/jobs/${job.id}/cancel`)
    success('已发出取消指令')
    await loadJobs(true)
    if (detail.value?.id === job.id) await refreshDetail()
  } catch (error) {
    toastError(error.message)
  } finally {
    cancellingId.value = null
  }
}

async function retryJob(job) {
  if (job.risk_detected) {
    retryTarget.value = job
    retryOpen.value = true
    return
  }
  await doRetry(job, false)
}

async function confirmRiskRetry() {
  if (!retryTarget.value) return
  retrying.value = true
  try {
    const ok = await doRetry(retryTarget.value, true)
    if (ok) retryOpen.value = false
  } finally {
    retrying.value = false
  }
}

async function doRetry(job, confirmRisk) {
  try {
    await api.post(`/api/jobs/${job.id}/retry${confirmRisk ? '?confirm_risk=true' : ''}`)
    success('重试任务已入队')
    await loadJobs(true)
    return true
  } catch (error) {
    toastError(error.message)
    return false
  }
}

function viewRanking(job) {
  if (!job?.condition_id) return
  detailOpen.value = false
  router.push({ path: '/ranking', query: { condition_id: job.condition_id } })
}

onMounted(() => loadJobs())
onBeforeUnmount(() => { if (timer) window.clearTimeout(timer) })
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">抓取任务</h1>
        <p class="page-subtitle">查看任务进度、阶段日志和异常原因。风控、登录失效、页面改版等异常会在这里明确显示。</p>
      </div>
      <div class="header-actions">
        <select v-model="statusFilter" class="select" style="min-width:150px" @change="loadJobs()">
          <option value="">全部状态</option><option value="queued">排队中</option><option value="running">运行中</option><option value="success">已完成</option><option value="failed">失败</option><option value="cancelled">已取消</option>
        </select>
        <button class="btn" @click="loadJobs()"><RefreshCw :size="16" />刷新</button>
      </div>
    </div>

    <div v-if="activeCount" class="alert alert-info mb-16"><strong>有 {{ activeCount }} 个任务正在排队或执行。</strong> 页面每 4 秒自动刷新；任务完成后降低刷新频率。</div>
    <LoadingState v-if="loading" label="正在读取任务…" />
    <div v-else-if="errorText" class="card card-pad"><EmptyState title="任务加载失败" :message="errorText"><button class="btn btn-primary" @click="loadJobs()">重试</button></EmptyState></div>
    <EmptyState v-else-if="!filteredJobs.length" title="暂无抓取任务" message="在「筛选条件」中点击立即抓取，任务就会出现在这里。">
      <router-link class="btn btn-primary" to="/conditions"><Play :size="16" />去发起抓取</router-link>
    </EmptyState>

    <section v-else class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>任务</th><th>条件</th><th>状态</th><th>进度</th><th>阶段</th><th>触发方式</th><th>创建时间</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="job in filteredJobs" :key="job.id">
              <td><div class="row"><span class="tag">#{{ job.id }}</span><span class="small muted">{{ job.created_by_name }}</span></div></td>
              <td><div style="font-weight:700">{{ job.condition_name }}</div><div v-if="job.error_code" class="tiny muted mt-8">{{ job.error_code }}</div></td>
              <td><StatusPill :status="job.status" /></td>
              <td style="min-width:130px"><div class="progress" :class="{ success: job.status === 'success', danger: job.status === 'failed' }"><span :style="{ width: `${job.progress || 0}%` }" /></div><div class="tiny muted mt-8">{{ job.progress || 0 }}% · {{ job.downloaded_items || 0 }}/{{ job.total_items || 10 }} 文件</div></td>
              <td><div class="small">{{ job.stage }}</div><div v-if="job.error_message" class="tiny" style="color:var(--danger);max-width:230px">{{ job.error_message }}</div></td>
              <td><span class="tag">{{ triggerLabel(job.trigger) }}</span></td>
              <td><div class="small">{{ formatDate(job.created_at) }}</div></td>
              <td><div class="table-actions"><button class="btn btn-sm" @click="openDetail(job)"><Eye :size="14" />详情</button><button v-if="['queued','running'].includes(job.status)" class="btn btn-sm btn-danger-ghost" :disabled="cancellingId === job.id" @click="cancelJob(job)"><Ban :size="14" />取消</button><button v-if="['failed','cancelled'].includes(job.status)" class="btn btn-sm" @click="retryJob(job)"><RotateCcw :size="14" />重试</button></div></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <Drawer :open="detailOpen" :title="detail ? `任务 #${detail.id}` : '任务详情'" :subtitle="detail?.condition_name || '正在读取任务日志'" large @close="detailOpen = false">
      <LoadingState v-if="detailLoading" label="正在读取任务详情…" />
      <template v-else-if="detail">
        <div class="row wrap mb-16"><StatusPill :status="detail.status" /><span class="tag">{{ triggerLabel(detail.trigger) }}</span><span class="tag">创建人：{{ detail.created_by_name }}</span><span class="tag">{{ formatDate(detail.created_at) }}</span></div>
        <div class="progress mb-16" :class="{ success: detail.status === 'success', danger: detail.status === 'failed' }"><span :style="{ width: `${detail.progress || 0}%` }" /></div>
        <div class="timeline"><div v-for="step in timelineSteps" :key="step.label" class="timeline-step" :class="step.state"><span class="dot" />{{ step.label }}</div></div>
        <div class="detail-grid mt-16">
          <div class="detail-item"><span>当前阶段</span><strong>{{ detail.stage }}</strong></div>
          <div class="detail-item"><span>进度</span><strong>{{ detail.progress || 0 }}%</strong></div>
          <div class="detail-item"><span>开始时间</span><strong>{{ formatDate(detail.started_at) }}</strong></div>
          <div class="detail-item"><span>完成时间</span><strong>{{ formatDate(detail.finished_at) }}</strong></div>
        </div>
        <div v-if="detailGuidance && detail.status === 'failed'" class="alert" :class="detail.risk_detected ? 'alert-danger' : 'alert-warning'" style="margin-top:16px">
          <div class="row"><AlertTriangle :size="18" /><strong>{{ detailGuidance[0] }}</strong><span class="code-badge">{{ detail.error_code }}</span></div>
          <p class="mt-8">{{ detail.error_message || detailGuidance[1] }}</p>
          <p class="small mt-8">{{ detailGuidance[1] }}</p>
          <div class="row wrap mt-12"><router-link v-if="detail.condition_id" class="btn btn-sm" to="/conditions">查看条件</router-link><button v-if="detail.condition_id" class="btn btn-sm btn-ghost" @click="viewRanking(detail)">查看榜单</button></div>
        </div>
        <div v-else-if="detail.message" class="alert alert-info mt-16"><strong>任务说明：</strong>{{ detail.message }}</div>
        <div class="row wrap mt-16">
          <button v-if="['queued','running'].includes(detail.status)" class="btn btn-danger-ghost" :disabled="cancellingId === detail.id" @click="cancelJob(detail)"><Ban :size="15" />取消任务</button>
          <button v-if="['failed','cancelled'].includes(detail.status)" class="btn btn-primary" @click="retryJob(detail)"><RotateCcw :size="15" />重试任务</button>
          <button v-if="detail.condition_id" class="btn" @click="viewRanking(detail)">查看对应榜单</button>
        </div>
        <div class="mt-24">
          <div class="row between"><div class="card-title" style="font-size:14px">任务日志</div><span class="tiny muted">{{ detail.logs?.length || 0 }} 条</span></div>
          <div class="log-list mt-12">
            <div v-for="log in detail.logs || []" :key="log.id" class="log-item" :class="log.level">
              <div class="row between"><strong>{{ log.message }}</strong><span class="tiny muted">{{ formatDate(log.created_at) }}</span></div>
              <div v-if="log.details && Object.keys(log.details).length" class="tiny mono" style="margin-top:5px;opacity:.78">{{ JSON.stringify(log.details) }}</div>
            </div>
            <div v-if="!(detail.logs || []).length" class="small muted">暂无日志</div>
          </div>
        </div>
        <div v-if="detail.snapshot" class="alert alert-success mt-20">本次任务已生成榜单快照：共抓取 {{ detail.snapshot.summary?.top_n || 0 }} 条，新增 {{ detail.snapshot.summary?.new_count || 0 }}，移出 {{ detail.snapshot.summary?.dropped_count || 0 }}。</div>
      </template>
    </Drawer>

    <ConfirmDialog :open="retryOpen" title="确认重试风控任务？" message="该任务曾触发平台风控。请先确认账号状态和目标站页面正常，再手动重试；系统不会自动重试或绕过风控。" confirm-text="我已知悉，继续重试" danger :loading="retrying" @confirm="confirmRiskRetry" @cancel="retryOpen = false" />
  </div>
</template>
