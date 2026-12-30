<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { auth, logout } from '../auth'
import { api } from '../api'
import { targetMeta } from '../format'
import {
  CalendarClock, CircleHelp, Filter, LayoutDashboard, Library, ListChecks,
  LogOut, Menu, Settings, Trash2, TrendingUp,
} from 'lucide-vue-next'

const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)
const target = ref({ status: 'unknown', message: '' })
let timer = null

const navItems = [
  { to: '/', label: '工作台', icon: LayoutDashboard },
  { to: '/conditions', label: '筛选条件', icon: Filter },
  { to: '/ranking', label: '当前榜单', icon: TrendingUp },
  { to: '/jobs', label: '抓取任务', icon: ListChecks },
  { to: '/library', label: '作品库', icon: Library },
  { to: '/trash', label: '回收站', icon: Trash2 },
  { to: '/schedules', label: '定时任务', icon: CalendarClock },
  { to: '/settings', label: '系统设置', icon: Settings },
]

const targetInfo = computed(() => targetMeta(target.value.status))
const pageTitle = computed(() => route.meta.title || '归领素材雷达')
const userInitial = computed(() => (auth.user?.display_name || auth.user?.username || 'U').slice(0, 1).toUpperCase())

async function loadTarget() {
  try {
    target.value = await api.get('/api/target/status', { timeout: 8000 })
  } catch {
    target.value = { status: 'unknown', message: '' }
  }
}

function closeMobile() { mobileOpen.value = false }

async function doLogout() {
  await logout()
  router.push('/login')
}

watch(() => route.fullPath, closeMobile)
onMounted(() => {
  loadTarget()
  timer = window.setInterval(loadTarget, 60000)
})
onBeforeUnmount(() => { if (timer) window.clearInterval(timer) })
</script>

<template>
  <div class="app-shell">
    <div v-if="mobileOpen" style="position:fixed;inset:0;background:rgba(0,0,0,.28);z-index:25" @click="closeMobile" />
    <aside class="sidebar" :class="{ 'is-open': mobileOpen }">
      <div class="brand">
        <div class="brand-logo-card">
          <img class="brand-logo" src="/brand-logo.png" alt="R&L Medical 归领医疗" />
        </div>
        <div class="brand-product">
          <img class="app-icon" src="/app-icon.svg" width="36" height="36" alt="" aria-hidden="true" />
          <div class="grow">
            <div class="brand-name">归领素材雷达</div>
            <div class="brand-sub">直播引流素材库</div>
          </div>
        </div>
      </div>
      <nav class="nav">
        <div class="nav-label">运营工作台</div>
        <router-link v-for="item in navItems" :key="item.to" :to="item.to" class="nav-item">
          <component :is="item.icon" :size="18" />
          <span>{{ item.label }}</span>
        </router-link>
      </nav>
      <div class="sidebar-foot">
        <div class="sidebar-user">
          <div class="avatar">{{ userInitial }}</div>
          <div class="grow">
            <div>{{ auth.user?.display_name || auth.user?.username || '运营人员' }}</div>
            <small>共享作品库</small>
          </div>
          <button class="logout-link" title="退出登录" @click="doLogout"><LogOut :size="16" /></button>
        </div>
      </div>
    </aside>

    <div class="main">
      <header class="topbar">
        <div class="topbar-left">
          <button class="btn btn-ghost btn-icon mobile-toggle" @click="mobileOpen = true"><Menu :size="20" /></button>
          <div>
            <div style="font-weight:800;font-size:15px">{{ pageTitle }}</div>
            <div class="tiny muted">本地部署 · 数据只保存在本机</div>
          </div>
        </div>
        <div class="row wrap">
          <router-link to="/settings" class="target-pill" :class="targetInfo[1]">
            <span class="dot" />{{ targetInfo[0] }}
          </router-link>
          <router-link to="/settings" class="btn btn-sm btn-ghost"><CircleHelp :size="15" />帮助与设置</router-link>
        </div>
      </header>
      <main class="page">
        <div v-if="['login_required', 'login_failed'].includes(target.status)" class="alert alert-warning" style="margin-bottom:18px">
          <strong>目标站需要处理：</strong>{{ target.message || '登录状态异常' }}。<router-link to="/settings">去系统设置登录目标站点</router-link>
        </div>
        <slot />
      </main>
    </div>
  </div>
</template>
