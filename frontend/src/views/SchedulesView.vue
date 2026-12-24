<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { CalendarClock, Pencil, Play, Plus, RefreshCw, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { error as toastError, success, warning } from '../toast'
import { formatDate } from '../format'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import Drawer from '../components/Drawer.vue'
import EmptyState from '../components/EmptyState.vue'
import LoadingState from '../components/LoadingState.vue'

const router = useRouter()
const loading = ref(true)
const errorText = ref('')
const schedules = ref([])
const conditions = ref([])
const minInterval = ref(15)
const drawerOpen = ref(false)
const editingId = ref(null)
const saving = ref(false)
const deleteOpen = ref(false)
const deleteTarget = ref(null)
const deleting = ref(false)
const runningId = ref(null)
const togglingId = ref(null)

const form = reactive({ name: '', condition_id: '', interval_minutes: 120, enabled: false })
const intervalOptions = [
  { value: 15, label: '每 15 分钟' }, { value: 30, label: '每 30 分钟' }, { value: 60, label: '每 1 小时' },
  { value: 120, label: '每 2 小时' }, { value: 360, label: '每 6 小时' }, { value: 720, label: '每 12 小时' }, { value: 1440, label: '每天' },
]
const activeConditions = computed(() => conditions.value.filter((item) => !item.deleted_at))

function intervalLabel(minutes) {
  return intervalOptions.find((item) => item.value === Number(minutes))?.label || `每 ${minutes} 分钟`
}

async function load() {
  loading.value = true
  errorText.value = ''
  try {
    const [schedulePayload, conditionPayload] = await Promise.all([api.get('/api/schedules'), api.get('/api/conditions')])
    schedules.value = schedulePayload.items || []
    minInterval.value = schedulePayload.min_interval_minutes || 15
    conditions.value = conditionPayload.items || []
  } catch (error) { errorText.value = error.message } finally { loading.value = false }
}

function openCreate() {
  if (!activeConditions.value.length) { warning('请先创建筛选条件，再设置定时任务'); return }
  editingId.value = null
  Object.assign(form, { name: '', condition_id: String(activeConditions.value[0].id), interval_minutes: 120, enabled: false })
  drawerOpen.value = true
}
function openEdit(task) {
  editingId.value = task.id
  Object.assign(form, { name: task.name, condition_id: String(task.condition_id), interval_minutes: task.interval_minutes, enabled: task.enabled })
  drawerOpen.value = true
}
async function save() {
  if (!form.name.trim()) { warning('请填写定时任务名称'); return }
  if (!form.condition_id) { warning('请选择筛选条件'); return }
  if (Number(form.interval_minutes) < minInterval.value) { warning(`定时抓取间隔最低 ${minInterval.value} 分钟`); return }
  saving.value = true
  try {
    const payload = { name: form.name.trim(), condition_id: Number(form.condition_id), interval_minutes: Number(form.interval_minutes), enabled: Boolean(form.enabled) }
    if (editingId.value) await api.put(`/api/schedules/${editingId.value}`, payload)
    else await api.post('/api/schedules', payload)
    success(editingId.value ? '定时任务已更新' : '定时任务已创建')
    drawerOpen.value = false
    await load()
  } catch (error) { toastError(error.message) } finally { saving.value = false }
}
async function toggle(task) {
  togglingId.value = task.id
  try { await api.put(`/api/schedules/${task.id}`, { enabled: !task.enabled }); success(task.enabled ? '定时任务已暂停' : '定时任务已启用'); await load() } catch (error) { toastError(error.message) } finally { togglingId.value = null }
}
async function runNow(task) {
  runningId.value = task.id
  try { await api.post(`/api/schedules/${task.id}/run`); success('定时任务已立即入队'); router.push('/jobs') } catch (error) { toastError(error.message) } finally { runningId.value = null }
}
function askDelete(task) { deleteTarget.value = task; deleteOpen.value = true }
async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try { await api.delete(`/api/schedules/${deleteTarget.value.id}`); success('定时任务已删除'); deleteOpen.value = false; await load() } catch (error) { toastError(error.message) } finally { deleting.value = false }
}
onMounted(load)
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">定时任务</h1>
        <p class="page-subtitle">按固定周期自动抓取同一条件，并持续与本地快照比较。默认关闭，最低间隔 {{ minInterval }} 分钟，推荐 2 小时。</p>
      </div>
      <div class="header-actions"><button class="btn" @click="load()"><RefreshCw :size="16" />刷新</button><button class="btn btn-primary" @click="openCreate"><Plus :size="16" />新建定时任务</button></div>
    </div>
    <div class="alert alert-info mb-16"><strong>风控提示：</strong>定时任务仍受全系统单并发限制；如果目标站已有任务在运行，本次定时会推迟 5 分钟再检查。请使用合理周期，避免高频请求。</div>
    <LoadingState v-if="loading" label="正在读取定时任务…" />
    <div v-else-if="errorText" class="card card-pad"><EmptyState title="定时任务加载失败" :message="errorText"><button class="btn btn-primary" @click="load()">重试</button></EmptyState></div>
    <EmptyState v-else-if="!schedules.length" title="还没有定时任务" message="先创建筛选条件，再为它设置自动抓取周期。">
      <button class="btn btn-primary" @click="openCreate"><Plus :size="16" />新建定时任务</button>
    </EmptyState>
    <section v-else class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>任务名称</th><th>筛选条件</th><th>周期</th><th>启用状态</th><th>上次执行</th><th>下次执行</th><th>最近任务</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="task in schedules" :key="task.id">
              <td><div class="row"><CalendarClock :size="16" style="color:var(--primary)" /><strong>{{ task.name }}</strong></div></td>
              <td>{{ task.condition_name || '-' }}</td>
              <td><span class="tag">{{ intervalLabel(task.interval_minutes) }}</span></td>
              <td><button class="switch" :class="{ on: task.enabled }" :disabled="togglingId === task.id" :aria-label="task.enabled ? '暂停定时任务' : '启用定时任务'" @click="toggle(task)" /></td>
              <td><div class="small">{{ formatDate(task.last_run_at) }}</div><div v-if="task.last_job_id" class="tiny muted mt-8">任务 #{{ task.last_job_id }}</div></td>
              <td><div class="small">{{ formatDate(task.next_run_at) }}</div></td>
              <td><router-link v-if="task.last_job_id" class="btn btn-sm btn-ghost" to="/jobs">查看任务</router-link><span v-else class="muted small">暂无</span></td>
              <td><div class="table-actions"><button class="btn btn-sm btn-primary" :disabled="runningId === task.id" @click="runNow(task)"><Play :size="14" />立即执行</button><button class="btn btn-sm" @click="openEdit(task)"><Pencil :size="14" />编辑</button><button class="btn btn-sm btn-danger-ghost" @click="askDelete(task)"><Trash2 :size="14" />删除</button></div></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <Drawer :open="drawerOpen" :title="editingId ? '编辑定时任务' : '新建定时任务'" subtitle="系统会自动按周期入队，仍遵守单并发和风控限制" @close="drawerOpen = false">
      <form class="form-grid" @submit.prevent="save">
        <div class="field full"><label class="label">任务名称</label><input v-model="form.name" class="input" maxlength="120" placeholder="例如：食品饮料近7天每日巡检" /></div>
        <div class="field full"><label class="label">筛选条件</label><select v-model="form.condition_id" class="select"><option v-for="item in activeConditions" :key="item.id" :value="String(item.id)">{{ item.name }}</option></select></div>
        <div class="field full"><label class="label">抓取周期</label><select v-model.number="form.interval_minutes" class="select"><option v-for="item in intervalOptions" :key="item.value" :value="item.value">{{ item.label }}</option></select><div class="help-text">最低 {{ minInterval }} 分钟；推荐 2 小时或更长，避免高频访问目标站。</div></div>
        <div class="field full"><label class="row" style="cursor:pointer"><button type="button" class="switch" :class="{ on: form.enabled }" @click="form.enabled = !form.enabled" /><span><strong>创建后立即启用</strong><span class="help-text" style="display:block">关闭时仅保存任务，不会自动调度。</span></span></label></div>
        <div class="full row between"><button type="button" class="btn" @click="drawerOpen = false">取消</button><button type="submit" class="btn btn-primary" :disabled="saving">{{ saving ? '保存中…' : '保存定时任务' }}</button></div>
      </form>
    </Drawer>
    <ConfirmDialog :open="deleteOpen" title="删除定时任务？" :message="`「${deleteTarget?.name || ''}」将停止调度并被删除，历史抓取任务和快照不会删除。`" confirm-text="删除定时任务" danger :loading="deleting" @confirm="confirmDelete" @cancel="deleteOpen = false" />
  </div>
</template>
