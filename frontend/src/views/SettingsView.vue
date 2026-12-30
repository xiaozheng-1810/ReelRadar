<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ExternalLink, KeyRound, RefreshCw, Save, ShieldAlert, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { error as toastError, success, warning } from '../toast'
import { formatDate, targetMeta } from '../format'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import EmptyState from '../components/EmptyState.vue'
import LoadingState from '../components/LoadingState.vue'

const loading = ref(true)
const errorText = ref('')
const target = ref({ status: 'unknown', message: '', has_state: false, credentials_configured: false, login_window_running: false })
const settings = ref(null)
const runtime = reactive({ min_delay_seconds: 5, max_delay_seconds: 12, download_video: true, download_cover: true, top_n: 10 })
const saving = ref(false)
const loginBusy = ref(false)
const clearOpen = ref(false)
const clearing = ref(false)
const auditLogs = ref([])
let timer = null

const targetInfo = computed(() => targetMeta(target.value.status))
const targetClass = computed(() => targetInfo.value[1])
const crawlGate = computed(() => settings.value?.crawl_gate || null)
const crawlGateLimits = computed(() => crawlGate.value?.limits || null)
const actionLabels = {
  register: '注册账号', login: '登录系统', logout: '退出系统', start_crawl: '发起抓取', cancel_job: '取消任务', retry_job: '重试任务',
  create_condition: '创建条件', update_condition: '修改条件', delete_condition: '删除条件', update_settings: '修改设置',
  probe_filter_schema: '刷新结构感知', start_target_login: '打开目标站登录', clear_target_session: '清除目标站会话',
  bulk_soft_delete_video: '作品移入回收站', soft_delete_video: '作品移入回收站', restore_video: '恢复作品', purge_video: '彻底删除作品',
  create_schedule: '创建定时任务', update_schedule: '修改定时任务', delete_schedule: '删除定时任务', run_schedule_now: '立即执行定时任务',
}

async function loadTarget(silent = false) {
  try { target.value = await api.get('/api/target/status', { timeout: 8000 }) } catch (error) { if (!silent) toastError(error.message) }
}
async function loadSettings() {
  const payload = await api.get('/api/settings')
  settings.value = payload
  Object.assign(runtime, payload.runtime || {})
  target.value = payload.target_session || target.value
}
async function loadAudit() {
  try { auditLogs.value = (await api.get('/api/audit-logs?limit=80')).items || [] } catch { auditLogs.value = [] }
}
async function load(silent = false) {
  if (!silent) loading.value = true
  errorText.value = ''
  try { await Promise.all([loadTarget(silent), loadSettings(), loadAudit()]) } catch (error) { if (!silent) errorText.value = error.message } finally { loading.value = false }
}

async function startTargetLogin() {
  loginBusy.value = true
  try {
    const result = await api.post('/api/target/login')
    warning(result.message || '已打开目标站登录窗口，请在弹出的浏览器中完成登录')
    window.setTimeout(() => loadTarget(true), 2500)
  } catch (error) { toastError(error.message) } finally { loginBusy.value = false }
}
function askClear() { clearOpen.value = true }
async function clearSession() {
  clearing.value = true
  try { await api.delete('/api/target/session'); success('目标站会话已清除'); clearOpen.value = false; await loadTarget(true) } catch (error) { toastError(error.message) } finally { clearing.value = false }
}

function validateRuntime() {
  if (!Number.isFinite(Number(runtime.min_delay_seconds)) || Number(runtime.min_delay_seconds) < 5) return '最小等待不能低于 5 秒'
  if (!Number.isFinite(Number(runtime.max_delay_seconds)) || Number(runtime.max_delay_seconds) < Number(runtime.min_delay_seconds)) return '最大等待不能小于最小等待'
  if (!Number.isInteger(Number(runtime.top_n)) || Number(runtime.top_n) < 1 || Number(runtime.top_n) > 10) return '抓取数量必须是 1–10 的整数'
  return ''
}
async function saveSettings() {
  const validation = validateRuntime()
  if (validation) { warning(validation); return }
  saving.value = true
  try {
    const payload = { min_delay_seconds: Number(runtime.min_delay_seconds), max_delay_seconds: Number(runtime.max_delay_seconds), download_video: Boolean(runtime.download_video), download_cover: Boolean(runtime.download_cover), top_n: Number(runtime.top_n) }
    const result = await api.put('/api/settings', payload)
    Object.assign(runtime, result.runtime || payload)
    success('运行参数已保存')
    await loadAudit()
  } catch (error) { toastError(error.message) } finally { saving.value = false }
}

function auditText(item) {
  const detail = item.detail || {}
  if (item.action === 'start_crawl') return detail.condition_name ? `条件：${detail.condition_name}` : ''
  if (item.action === 'update_settings') return '更新限速与下载设置'
  if (item.action === 'probe_filter_schema') return `版本 ${item.entity_id || ''}`
  if (item.action === 'create_condition' || item.action === 'update_condition' || item.action === 'delete_condition') return detail.name || ''
  return ''
}

onMounted(async () => { await load(); timer = window.setInterval(() => loadTarget(true), 5000) })
onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">系统设置</h1>
        <p class="page-subtitle">管理目标站登录会话、抓取限速和风控策略。所有设置保存在本机，不会上传外部服务。</p>
      </div>
      <div class="header-actions"><button class="btn" @click="load()"><RefreshCw :size="16" />刷新状态</button></div>
    </div>

    <LoadingState v-if="loading" label="正在读取系统设置…" />
    <div v-else-if="errorText" class="card card-pad"><EmptyState title="设置加载失败" :message="errorText"><button class="btn btn-primary" @click="load()">重试</button></EmptyState></div>
    <div v-else class="settings-grid">
      <section class="card card-pad">
        <div class="row between wrap"><div class="card-title"><KeyRound :size="18" style="vertical-align:-3px;color:var(--primary)" /> 目标站登录</div><span class="target-pill" :class="targetClass"><span class="dot" />{{ targetInfo[0] }}</span></div>
        <p class="small muted mt-12">{{ target.message || '登录会话只保存在本机数据目录，不会写入代码或日志。' }}</p>
        <div class="detail-grid mt-16">
          <div class="detail-item"><span>本机会话文件</span><strong>{{ target.has_state ? '已保存' : '未保存' }}</strong></div>
          <div class="detail-item"><span>环境变量凭据</span><strong>{{ target.credentials_configured ? '已配置（只读）' : '未配置，可人工登录' }}</strong></div>
          <div class="detail-item"><span>登录窗口</span><strong>{{ target.login_window_running ? '正在等待人工操作' : '未打开' }}</strong></div>
          <div class="detail-item"><span>会话更新时间</span><strong>{{ formatDate(target.updated_at) }}</strong></div>
        </div>
        <div class="row wrap mt-16"><button class="btn btn-primary" :disabled="loginBusy || target.login_window_running" @click="startTargetLogin"><ExternalLink :size="15" />{{ target.login_window_running || target.status === 'logging_in' ? '登录窗口已打开…' : '打开登录窗口' }}</button><button class="btn btn-danger-ghost" :disabled="!target.has_state" @click="askClear"><Trash2 :size="15" />清除本机会话</button></div>
        <div class="alert alert-info mt-16 small">打开登录窗口后，请在弹出的 Chrome/Edge 中完成密码登录或安全验证。凭据只输入到官方页面，不会出现在本系统日志里。</div>
      </section>

      <section class="card card-pad">
        <div class="row between"><div class="card-title"><ShieldAlert :size="18" style="vertical-align:-3px;color:var(--warning)" /> 拟人化限速</div><span class="tag">最低 5 秒 · 数量 1–10</span></div>
        <div class="form-grid mt-16">
          <div class="field"><label class="label">最小随机等待（秒）</label><input v-model.number="runtime.min_delay_seconds" class="input" type="number" min="5" max="60" step="1" /><div class="help-text">卡片切换前至少等待；后端也会强制校验。</div></div>
          <div class="field"><label class="label">最大随机等待（秒）</label><input v-model.number="runtime.max_delay_seconds" class="input" type="number" min="5" max="120" step="1" /><div class="help-text">必须大于或等于最小等待。</div></div>
          <div class="field"><label class="label">每次抓取数量</label><input v-model.number="runtime.top_n" class="input" type="number" min="1" max="10" step="1" /><div class="help-text">本项目目标为当前排序前 10 条。</div></div>
          <div class="field"><label class="label">媒体文件下载</label><div class="grid" style="gap:8px"><label class="checkbox"><input v-model="runtime.download_video" type="checkbox" />下载 MP4 视频</label><label class="checkbox"><input v-model="runtime.download_cover" type="checkbox" />下载封面图片</label></div></div>
        </div>
        <div class="row between mt-16"><span class="tiny muted">全系统单任务串行，风控和登录失效不会自动重试。</span><button class="btn btn-primary" :disabled="saving" @click="saveSettings"><Save :size="15" />{{ saving ? '保存中…' : '保存设置' }}</button></div>
      </section>

      <section class="card card-pad">
        <div class="card-title">本地环境</div>
        <div class="detail-grid mt-16">
          <div class="detail-item"><span>数据目录</span><strong class="mono small">{{ settings?.data_dir || '-' }}</strong></div>
          <div class="detail-item"><span>媒体目录</span><strong class="mono small">{{ settings?.media_dir || '-' }}</strong></div>
          <div class="detail-item"><span>Chrome / Edge</span><strong class="mono small">{{ settings?.chrome_path || '自动探测系统浏览器' }}</strong></div>
          <div class="detail-item"><span>目标页面</span><strong class="mono small">{{ settings?.target_url || '-' }}</strong></div>
        </div>
      </section>

      <section class="card card-pad">
        <div class="card-title">风控与合规说明</div>
        <div v-if="crawlGate && crawlGate.allowed === false" class="alert alert-warning mt-12"><strong>真实抓取已暂停：</strong>{{ crawlGate.message }}</div>
        <div v-else-if="crawlGateLimits && crawlGateLimits.mode === 'real'" class="tiny muted mt-12">
          真实抓取保护：风控后冷却 {{ crawlGateLimits.risk_cooldown_minutes }} 分钟 · 两次真实抓取最小间隔 {{ crawlGateLimits.min_interval_minutes }} 分钟 · 每日上限 {{ crawlGateLimits.daily_limit }} 次（当前可发起）
        </div>
        <div class="alert alert-warning mt-16" style="padding:0;border:0;background:transparent"><ul style="margin:0;padding-left:18px;line-height:2"><li v-for="item in settings?.risk_policy || []" :key="item">{{ item }}</li></ul></div>
      </section>

      <section class="card card-pad" style="grid-column:1/-1">
        <div class="row between"><div><div class="card-title">操作审计日志</div><div class="card-subtitle">记录登录、条件、抓取、删除、定时任务和设置变更；不记录密码与令牌</div></div><span class="tag">{{ auditLogs.length }} 条</span></div>
        <div v-if="!auditLogs.length" class="small muted mt-16">暂无审计记录</div>
        <div v-else class="audit-list mt-12"><div v-for="item in auditLogs" :key="item.id" class="audit-item"><div><div class="row wrap"><span class="pill pill-neutral">{{ actionLabels[item.action] || item.action }}</span><span class="small muted">{{ item.entity_type }} {{ item.entity_id }}</span></div><div v-if="auditText(item)" class="tiny muted mt-8">{{ auditText(item) }}</div></div><span class="tiny muted" style="white-space:nowrap">{{ formatDate(item.created_at) }}</span></div></div>
      </section>
    </div>

    <ConfirmDialog :open="clearOpen" title="清除目标站会话？" message="清除后需要重新登录蝉妈妈。不会删除系统账号、作品库或历史快照。" confirm-text="清除会话" danger :loading="clearing" @confirm="clearSession" @cancel="clearOpen = false" />
  </div>
</template>
