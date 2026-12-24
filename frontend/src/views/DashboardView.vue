<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, Filter, RefreshCw, Settings, Target, TrendingUp } from 'lucide-vue-next'
import { api } from '../api'
import { formatBytes, formatDate, formatShortDate, statusMeta } from '../format'
import LoadingState from '../components/LoadingState.vue'
import EmptyState from '../components/EmptyState.vue'
import StatusPill from '../components/StatusPill.vue'

const router = useRouter()
const loading = ref(true)
const refreshing = ref(false)
const errorText = ref('')
const data = ref(null)

const stats = computed(() => [
  { label: '有效作品', value: data.value?.stats?.active_videos ?? 0, foot: '本地已保存作品', accent: true },
  { label: '回收站', value: data.value?.stats?.trash_videos ?? 0, foot: '删除后不会自动恢复' },
  { label: '筛选条件', value: data.value?.stats?.active_conditions ?? 0, foot: '当前有效条件' },
  { label: '运行任务', value: data.value?.stats?.running_jobs ?? 0, foot: '排队或执行中' },
  { label: '近7日成功率', value: `${data.value?.stats?.success_rate ?? 0}%`, foot: '已完成任务统计' },
  { label: '占用空间', value: formatBytes(data.value?.stats?.storage_bytes), foot: '视频与封面文件' },
])

const latest = computed(() => data.value?.latest_snapshot || null)
const ranked = computed(() => latest.value?.ranked?.slice(0, 6) || [])
const recentJobs = computed(() => data.value?.recent_jobs || [])
const conditions = computed(() => data.value?.conditions || [])
const target = computed(() => data.value?.target_session || { status: 'unknown', message: '' })
const targetClass = computed(() => {
  if (target.value.status === 'logged_in') return 'ready'
  if (target.value.status === 'login_failed') return 'bad'
  return 'warn'
})

async function load() {
  loading.value = true
  errorText.value = ''
  try {
    data.value = await api.get('/api/dashboard')
  } catch (error) {
    errorText.value = error.message
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

async function refresh() {
  refreshing.value = true
  await load()
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-header">
      <div>
        <h1 class="page-title">工作台</h1>
        <p class="page-subtitle">今天有哪些素材在跑量？先看目标站状态，再查看最新榜单和任务。</p>
      </div>
      <div class="header-actions">
        <router-link class="btn" to="/conditions"><Filter :size="16" />管理条件</router-link>
        <button class="btn" :disabled="refreshing" @click="refresh"><RefreshCw :size="16" :class="{ spin: refreshing }" />刷新</button>
      </div>
    </div>

    <LoadingState v-if="loading" label="正在读取工作台数据…" />
    <div v-else-if="errorText" class="card card-pad">
      <EmptyState title="工作台加载失败" :message="errorText">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>
    <div v-else class="grid" style="gap:18px">
      <div class="stat-grid">
        <div v-for="item in stats" :key="item.label" class="stat-card" :class="{ accent: item.accent }">
          <div class="stat-label">{{ item.label }}</div>
          <div class="stat-value">{{ item.value }}</div>
          <div class="stat-foot">{{ item.foot }}</div>
        </div>
      </div>

      <div class="grid grid-2">
        <section class="card card-pad">
          <div class="row between">
            <div class="card-title"><Target :size="18" style="vertical-align:-3px;color:var(--primary)" /> 目标站状态</div>
            <span class="target-pill" :class="targetClass"><span class="dot" />{{ target.message || '状态未知' }}</span>
          </div>
          <p class="small muted mt-12">目标站登录状态用于确认抓取器是否可以访问直播引流素材。登录会话只保存在本机。</p>
          <div class="row wrap mt-16">
            <router-link class="btn btn-sm" to="/settings"><Settings :size="14" />去设置登录</router-link>
            <span class="tiny muted">凭据只从环境变量或登录窗口读取，不会写入前端。</span>
          </div>
        </section>

        <section class="card card-pad">
          <div class="row between">
            <div class="card-title"><TrendingUp :size="18" style="vertical-align:-3px;color:var(--success)" /> 最新榜单摘要</div>
            <router-link v-if="latest" class="btn btn-sm btn-ghost" to="/ranking">完整榜单 <ArrowRight :size="14" /></router-link>
          </div>
          <template v-if="latest">
            <div class="row wrap mt-12">
              <span class="pill pill-info">共 {{ latest.total_results }} 条</span>
              <span class="pill pill-success">新增 {{ latest.summary.new_count || 0 }}</span>
              <span class="pill pill-neutral">保留 {{ latest.summary.retained_count || 0 }}</span>
              <span class="pill pill-danger">移出 {{ latest.summary.dropped_count || 0 }}</span>
            </div>
            <p class="small muted mt-12">抓取于 {{ formatDate(latest.captured_at) }}</p>
            <div v-if="ranked.length" class="grid mt-12" style="gap:8px">
              <router-link v-for="item in ranked" :key="item.id" class="row card" style="padding:10px;border-radius:11px;gap:10px" :to="'/ranking'">
                <div class="rank-badge" style="position:static;min-width:28px;height:28px;font-size:12px">{{ item.rank }}</div>
                <div class="grow">
                  <div class="truncate small" style="font-weight:700">{{ item.video.title }}</div>
                  <div class="tiny muted">{{ item.video.author_name }} · 跑量分 {{ item.video.run_score }}</div>
                </div>
                <span class="pill" :class="item.change_type === 'new' ? 'pill-success' : 'pill-neutral'">{{ item.change_type === 'new' ? '新增' : '保留' }}</span>
              </router-link>
            </div>
          </template>
          <EmptyState v-else title="还没有榜单快照" message="创建筛选条件并完成一次抓取后，这里会显示最新前十摘要。">
            <router-link class="btn btn-primary btn-sm" to="/conditions">创建筛选条件</router-link>
          </EmptyState>
        </section>
      </div>

      <div class="grid grid-2">
        <section class="card">
          <div class="card-header">
            <div>
              <div class="card-title">最近任务</div>
              <div class="card-subtitle">任务中心会显示完整进度和异常原因</div>
            </div>
            <router-link class="btn btn-sm btn-ghost" to="/jobs">全部任务 <ArrowRight :size="14" /></router-link>
          </div>
          <div class="card-body">
            <EmptyState v-if="!recentJobs.length" title="暂无抓取任务" message="从条件卡片发起一次抓取，即可在这里查看进度。" />
            <div v-else class="grid" style="gap:10px">
              <div v-for="job in recentJobs.slice(0, 5)" :key="job.id" class="row wrap" style="padding:10px 0;border-bottom:1px solid var(--line)">
                <div class="grow">
                  <div class="row wrap"><strong>{{ job.condition_name }}</strong><StatusPill :status="job.status" /></div>
                  <div class="tiny muted mt-8">{{ formatDate(job.created_at) }} · {{ job.stage }}</div>
                </div>
                <div style="min-width:130px">
                  <div class="progress" :class="{ success: job.status === 'success', danger: job.status === 'failed' }"><span :style="{ width: `${job.progress || 0}%` }" /></div>
                  <div class="tiny muted mt-8">{{ job.progress || 0 }}%</div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section class="card">
          <div class="card-header">
            <div>
              <div class="card-title">条件概览</div>
              <div class="card-subtitle">同一条件重复抓取会与本地快照比较</div>
            </div>
            <router-link class="btn btn-sm btn-ghost" to="/conditions">管理条件 <ArrowRight :size="14" /></router-link>
          </div>
          <div class="card-body">
            <EmptyState v-if="!conditions.length" title="还没有筛选条件" message="先创建一个条件，再按当前排序抓取前十条视频。">
              <router-link class="btn btn-primary btn-sm" to="/conditions">创建条件</router-link>
            </EmptyState>
            <div v-else class="grid" style="gap:9px">
              <div v-for="condition in conditions.slice(0, 6)" :key="condition.id" class="row wrap" style="padding:10px 0;border-bottom:1px solid var(--line)">
                <div class="grow">
                  <div class="row wrap"><strong>{{ condition.name }}</strong><StatusPill v-if="condition.latest_job" :status="condition.latest_job.status" /></div>
                  <div class="tiny muted mt-8">{{ condition.latest_snapshot ? `最近抓取 ${formatShortDate(condition.latest_snapshot.captured_at)}` : '尚未抓取' }} · 任务 {{ condition.job_count || 0 }} 次</div>
                </div>
                <router-link class="btn btn-sm btn-ghost" :to="'/ranking?condition_id=' + condition.id">看榜单</router-link>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
