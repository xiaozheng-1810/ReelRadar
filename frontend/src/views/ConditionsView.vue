<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { AlertTriangle, ExternalLink, Pencil, Play, Plus, RefreshCw, Search, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { error as toastError, success, warning } from '../toast'
import { formatShortDate } from '../format'
import ConfirmDialog from '../components/ConfirmDialog.vue'
import Drawer from '../components/Drawer.vue'
import EmptyState from '../components/EmptyState.vue'
import LoadingState from '../components/LoadingState.vue'

const router = useRouter()
const loading = ref(true)
const errorText = ref('')
const conditions = ref([])
const schema = ref(null)
const schemaLoading = ref(false)
const drawerOpen = ref(false)
const editingId = ref(null)
const editingHasHistory = ref(false)
const saving = ref(false)
const deleteOpen = ref(false)
const deleteTarget = ref(null)
const deleting = ref(false)
const conflict = ref(null)

const form = reactive({
  name: '',
  keyword: '',
  search_type: '按综合搜',
  hot_tags: [],
  category: '',
  material_form: '',
  account_types: [],
  date_range: '近30天',
  sort_field: '投放时间',
  sort_sub: '',
  popovers: {},
})

const fallback = {
  searchTypes: ['按综合搜', '按达人搜', '按标题搜', '按直播搜', '按口播文案搜'],
  hotTags: ['新发素材', '潜力素材', '团队追踪账号', '品牌自营号'],
  categories: ['全部', '综合', '食品饮料', '美妆护肤', '服饰内衣', '日用百货', '3C数码', '厨卫家电'],
  materialForms: ['全部', '商品展示', '单人出镜', '多人演绎', 'AI创作'],
  accountTypes: ['品牌自营号', '商家自营号', '达人号'],
  dateRanges: ['近1小时', '近6小时', '今天', '昨天', '近7天', '近30天', '近90天'],
  sortOptions: [{ field: '投放时间', subs: [] }, { field: '投放天数', subs: [] }, { field: '跑量分', subs: [] }, { field: '点赞数', subs: [] }],
}

const options = computed(() => ({
  searchTypes: schema.value?.search_type?.options || fallback.searchTypes,
  hotTags: schema.value?.hot_tags?.options || fallback.hotTags,
  categories: schema.value?.category?.options || fallback.categories,
  materialForms: schema.value?.material_form?.options || fallback.materialForms,
  accountTypes: schema.value?.account_types?.options || fallback.accountTypes,
  dateRanges: schema.value?.date_range?.options || fallback.dateRanges,
  sortOptions: schema.value?.sort?.options || fallback.sortOptions,
  popovers: (schema.value?.popover_filters || []).filter((item) => item.supported),
  unsupported: schema.value?.unsupported || [],
}))
const sortSubOptions = computed(() => options.value.sortOptions.find((item) => item.field === form.sort_field)?.subs || [])
const selectedSortHasSubs = computed(() => sortSubOptions.value.length > 0)

function resetForm() {
  editingId.value = null
  editingHasHistory.value = false
  Object.assign(form, {
    name: '', keyword: '', search_type: '按综合搜', hot_tags: [], category: '', material_form: '',
    account_types: [], date_range: '近30天', sort_field: '投放时间', sort_sub: '', popovers: {},
  })
}

function syncPopoverKeys() {
  const next = {}
  for (const item of options.value.popovers) {
    next[item.label] = form.popovers[item.label] || (item.type === 'multi' ? [] : '')
  }
  form.popovers = next
}

function summaryText(filters) {
  if (!filters) return '尚未设置筛选条件'
  const parts = []
  if (filters.keyword) parts.push(`关键词：${filters.keyword}`)
  if (filters.search_type) parts.push(filters.search_type)
  for (const tag of filters.hot_tags || []) parts.push(tag)
  if (filters.category) parts.push(filters.category)
  if (filters.material_form) parts.push(filters.material_form)
  for (const account of filters.account_types || []) parts.push(account)
  if (filters.date_range) parts.push(filters.date_range)
  if (filters.sort?.field) parts.push(`排序：${filters.sort.field}${filters.sort.sub ? ' / ' + filters.sort.sub : ''}`)
  for (const item of filters.popover_filters || []) parts.push(`${item.label}：${item.values.join('、')}`)
  if (filters.extra_filters) parts.push('待适配条件')
  return parts.length ? parts.join(' · ') : '默认直播引流素材排序'
}

function shortFingerprint(value) {
  return value ? `${value.slice(0, 8)}…${value.slice(-4)}` : '-'
}

async function loadConditions() {
  loading.value = true
  errorText.value = ''
  try {
    const payload = await api.get('/api/conditions')
    conditions.value = payload.items || []
  } catch (error) {
    errorText.value = error.message
  } finally {
    loading.value = false
  }
}

async function loadSchema() {
  try {
    const payload = await api.get('/api/schema', { timeout: 30000 })
    schema.value = payload.schema
    syncPopoverKeys()
  } catch (error) {
    toastError(error.message)
  }
}

async function refreshSchema() {
  schemaLoading.value = true
  try {
    const payload = await api.post('/api/schema/probe', {}, { timeout: 90000 })
    schema.value = payload.schema
    syncPopoverKeys()
    success('筛选结构感知已更新')
  } catch (error) {
    if (error.code === 'TARGET_LOGIN_REQUIRED') warning('目标站登录失效，请先到系统设置登录蝉妈妈')
    else if (error.code === 'RISK_CONTROL') warning('结构感知触发风控，已停止，请稍后再试')
    else toastError(error.message)
  } finally {
    schemaLoading.value = false
  }
}

function openCreate() {
  resetForm()
  syncPopoverKeys()
  drawerOpen.value = true
}

async function openEdit(condition) {
  conflict.value = null
  try {
    const payload = await api.get(`/api/conditions/${condition.id}`)
    const detail = payload.condition
    editingId.value = detail.id
    editingHasHistory.value = Boolean(detail.latest_snapshot)
    const filters = detail.filters || {}
    Object.assign(form, {
      name: detail.name,
      keyword: filters.keyword || '',
      search_type: filters.search_type || '按综合搜',
      hot_tags: [...(filters.hot_tags || [])],
      category: filters.category || '',
      material_form: filters.material_form || '',
      account_types: [...(filters.account_types || [])],
      date_range: filters.date_range || '近30天',
      sort_field: filters.sort?.field || '投放时间',
      sort_sub: filters.sort?.sub || '',
      popovers: {},
    })
    for (const item of options.value.popovers) {
      const selected = (filters.popover_filters || []).find((entry) => entry.label === item.label)
      form.popovers[item.label] = selected ? [...selected.values] : (item.type === 'multi' ? [] : '')
    }
    drawerOpen.value = true
  } catch (error) {
    toastError(error.message)
  }
}

async function saveCondition() {
  if (!form.name.trim()) { warning('请填写条件名称'); return }
  saving.value = true
  conflict.value = null
  try {
    const filters = {
      keyword: form.keyword.trim(),
      search_type: form.search_type,
      hot_tags: [...form.hot_tags],
      category: form.category || '全部',
      material_form: form.material_form || '全部',
      account_types: [...form.account_types],
      date_range: form.date_range,
      sort: { field: form.sort_field, sub: form.sort_sub || '' },
      popover_filters: Object.entries(form.popovers)
        .filter(([, value]) => Array.isArray(value) ? value.length : String(value || '').trim())
        .map(([label, value]) => ({ label, values: Array.isArray(value) ? value : [value] })),
    }
    if (editingId.value) await api.put(`/api/conditions/${editingId.value}`, { name: form.name.trim(), filters })
    else await api.post('/api/conditions', { name: form.name.trim(), filters })
    success(editingId.value ? '条件已更新' : '条件已创建')
    drawerOpen.value = false
    await loadConditions()
  } catch (error) {
    if (error.details?.existing_id) conflict.value = { id: error.details.existing_id, message: error.message }
    else toastError(error.message)
  } finally {
    saving.value = false
  }
}

async function openExisting() {
  if (!conflict.value) return
  const existing = conditions.value.find((item) => item.id === conflict.value.id)
  if (existing) {
    drawerOpen.value = false
    await openEdit(existing)
  } else {
    router.push('/conditions')
  }
}

async function startCrawl(condition) {
  try {
    await api.post(`/api/conditions/${condition.id}/crawl`)
    success('抓取任务已入队')
    router.push('/jobs')
  } catch (error) {
    if (error.details?.job_id) warning(`该条件已有任务正在执行，已打开任务中心`)
    else toastError(error.message)
    router.push('/jobs')
  }
}

function askDelete(condition) {
  deleteTarget.value = condition
  deleteOpen.value = true
}

async function confirmDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await api.delete(`/api/conditions/${deleteTarget.value.id}`)
    success('条件已删除，历史快照仍保留')
    deleteOpen.value = false
    await loadConditions()
  } catch (error) {
    toastError(error.message)
  } finally {
    deleting.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadConditions(), loadSchema()])
})
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">筛选条件</h1>
        <p class="page-subtitle">把常用筛选保存成条件。同一条件重复抓取时，会与本地最近一次前十快照自动比较。</p>
      </div>
      <div class="header-actions">
        <button class="btn" :disabled="schemaLoading" @click="refreshSchema"><RefreshCw :size="16" :class="{ spin: schemaLoading }" />{{ schemaLoading ? '结构感知中…' : '刷新结构感知' }}</button>
        <button class="btn btn-primary" @click="openCreate"><Plus :size="16" />新建条件</button>
      </div>
    </div>

    <div v-if="options.unsupported.length" class="alert alert-warning mb-16">
      <strong>待适配筛选项：</strong>{{ options.unsupported.map((item) => `${item.label}（${item.reason}）`).join('；') }}。这些条件不会被静默忽略，提交后会明确拒绝。
    </div>

    <LoadingState v-if="loading" label="正在读取筛选条件…" />
    <div v-else-if="errorText" class="card card-pad">
      <EmptyState title="条件加载失败" :message="errorText"><button class="btn btn-primary" @click="loadConditions">重试</button></EmptyState>
    </div>
    <EmptyState v-else-if="!conditions.length" title="还没有筛选条件" message="创建第一个条件，选择品类、时间范围和排序，然后抓取当前榜单前十。">
      <button class="btn btn-primary" @click="openCreate"><Plus :size="16" />新建条件</button>
    </EmptyState>
    <div v-else class="condition-grid">
      <article v-for="condition in conditions" :key="condition.id" class="condition-card">
        <div class="condition-top">
          <div>
            <div class="condition-name">{{ condition.name }}</div>
            <div class="tiny muted mt-8">指纹 {{ shortFingerprint(condition.fingerprint) }}</div>
          </div>
          <span v-if="condition.schedule" class="pill" :class="condition.schedule.enabled ? 'pill-success' : 'pill-neutral'">{{ condition.schedule.enabled ? '定时已开启' : '定时已暂停' }}</span>
        </div>
        <div class="condition-summary">{{ summaryText(condition.filters) }}</div>
        <div class="condition-meta">
          <span class="tag">任务 {{ condition.job_count || 0 }}</span>
          <span class="tag">{{ condition.latest_snapshot ? `最近抓取 ${formatShortDate(condition.latest_snapshot.captured_at)}` : '尚未抓取' }}</span>
          <span v-if="condition.schedule" class="tag">{{ condition.schedule.enabled ? '定时已开启' : '定时已暂停' }}</span>
        </div>
        <div v-if="condition.latest_snapshot" class="row wrap" style="gap:6px">
          <span class="pill pill-success">新增 {{ condition.latest_snapshot.summary?.new_count || 0 }}</span>
          <span class="pill pill-neutral">保留 {{ condition.latest_snapshot.summary?.retained_count || 0 }}</span>
          <span class="pill pill-danger">移出 {{ condition.latest_snapshot.summary?.dropped_count || 0 }}</span>
        </div>
        <div class="condition-actions">
          <button class="btn btn-sm btn-primary" @click="startCrawl(condition)"><Play :size="14" />立即抓取</button>
          <button class="btn btn-sm" @click="openEdit(condition)"><Pencil :size="14" />编辑</button>
          <router-link class="btn btn-sm btn-ghost" :to="'/ranking?condition_id=' + condition.id"><Search :size="14" />看榜单</router-link>
          <button class="btn btn-sm btn-danger-ghost" @click="askDelete(condition)"><Trash2 :size="14" />删除</button>
        </div>
      </article>
    </div>

    <Drawer :open="drawerOpen" :title="editingId ? '编辑筛选条件' : '新建筛选条件'" subtitle="选项来自最新筛选结构；待适配项不会出现在可选区域" large @close="drawerOpen = false">
      <div v-if="conflict" class="alert alert-warning mb-16">
        {{ conflict.message }}
        <button class="btn btn-sm" style="margin-left:8px" @click="openExisting">打开已有条件 <ExternalLink :size="14" /></button>
      </div>
      <form class="form-grid" @submit.prevent="saveCondition">
        <div class="field full"><label class="label">条件名称</label><input v-model="form.name" class="input" maxlength="120" placeholder="例如：食品饮料近7天高跑量" /></div>
        <div class="field"><label class="label">搜索关键词</label><input v-model="form.keyword" class="input" :disabled="editingHasHistory" placeholder="可选，例如：冰箱 补贴" /></div>
        <div class="field"><label class="label">搜索方式</label><select v-model="form.search_type" class="select" :disabled="editingHasHistory"><option v-for="item in options.searchTypes" :key="item" :value="item">{{ item }}</option></select></div>
        <div class="field full"><label class="label">热门筛选</label><div class="row wrap"><label v-for="item in options.hotTags" :key="item" class="checkbox"><input v-model="form.hot_tags" type="checkbox" :value="item" :disabled="editingHasHistory" />{{ item }}</label></div></div>
        <div class="field"><label class="label">品类筛选</label><select v-model="form.category" class="select" :disabled="editingHasHistory"><option value="">全部</option><option v-for="item in options.categories" :key="item" :value="item">{{ item }}</option></select></div>
        <div class="field"><label class="label">素材形式</label><select v-model="form.material_form" class="select" :disabled="editingHasHistory"><option value="">全部</option><option v-for="item in options.materialForms" :key="item" :value="item">{{ item }}</option></select></div>
        <div class="field"><label class="label">抖音号类型</label><div class="row wrap"><label v-for="item in options.accountTypes" :key="item" class="checkbox"><input v-model="form.account_types" type="checkbox" :value="item" :disabled="editingHasHistory" />{{ item }}</label></div></div>
        <div class="field"><label class="label">时间范围</label><select v-model="form.date_range" class="select" :disabled="editingHasHistory"><option v-for="item in options.dateRanges" :key="item" :value="item">{{ item }}</option></select></div>
        <div class="field"><label class="label">排序字段</label><select v-model="form.sort_field" class="select" :disabled="editingHasHistory" @change="form.sort_sub = ''"><option v-for="item in options.sortOptions" :key="item.field" :value="item.field">{{ item.field }}</option></select></div>
        <div class="field"><label class="label">排序子项</label><select v-model="form.sort_sub" class="select" :disabled="editingHasHistory || !selectedSortHasSubs"><option value="">默认</option><option v-for="item in sortSubOptions" :key="item" :value="item">{{ item }}</option></select></div>
        <div class="field full"><label class="label">更多筛选</label><div class="grid grid-2">
          <div v-for="item in options.popovers" :key="item.label" class="field">
            <label class="label">{{ item.label }}</label>
            <select v-if="item.type !== 'multi'" v-model="form.popovers[item.label]" class="select" :disabled="editingHasHistory"><option value="">不限制</option><option v-for="option in item.options" :key="option" :value="option">{{ option }}</option></select>
            <div v-else class="row wrap"><label v-for="option in item.options" :key="option" class="checkbox"><input v-model="form.popovers[item.label]" type="checkbox" :value="option" :disabled="editingHasHistory" />{{ option }}</label></div>
          </div>
        </div></div>
        <div v-if="editingHasHistory" class="alert alert-info full">该条件已有抓取历史。为保证“同一条件比较”准确，筛选字段不可修改；如需调整筛选，请新建条件。当前仅可修改名称。</div>
        <div class="full row between"><span class="tiny muted">{{ options.unsupported.length ? `当前有 ${options.unsupported.length} 个待适配筛选项未显示` : '筛选选项来自最新结构感知' }}</span><div class="row"><button type="button" class="btn" @click="drawerOpen = false">取消</button><button type="submit" class="btn btn-primary" :disabled="saving">{{ saving ? '保存中…' : '保存条件' }}</button></div></div>
      </form>
    </Drawer>

    <ConfirmDialog :open="deleteOpen" title="删除筛选条件？" :message="`「${deleteTarget?.name || ''}」将被删除，历史榜单快照和作品库不会删除。`" confirm-text="删除条件" danger :loading="deleting" @confirm="confirmDelete" @cancel="deleteOpen = false" />
  </div>
</template>
