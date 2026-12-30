<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Database, ShieldCheck, Sparkles } from 'lucide-vue-next'
import { login, register } from '../auth'

const router = useRouter()
const route = useRoute()
const mode = ref('login')
const loading = ref(false)
const errorText = ref('')
const form = ref({ username: '', password: '', display_name: '' })

const title = computed(() => mode.value === 'login' ? '登录归领素材雷达' : '创建运营账号')
const subtitle = computed(() => mode.value === 'login'
  ? '登录后管理筛选条件、抓取任务和本地素材库。'
  : '注册后即可使用共享作品库，适合电商团队本地协作。')

async function submit() {
  errorText.value = ''
  if (!form.value.username.trim() || !form.value.password) {
    errorText.value = '请输入账号和密码'
    return
  }
  if (mode.value === 'register' && form.value.password.length < 6) {
    errorText.value = '密码至少需要 6 位'
    return
  }
  loading.value = true
  try {
    if (mode.value === 'login') await login({ username: form.value.username, password: form.value.password })
    else await register({ username: form.value.username, password: form.value.password, display_name: form.value.display_name })
    router.push(String(route.query.redirect || '/'))
  } catch (error) {
    errorText.value = error.message || '登录失败，请重试'
  } finally {
    loading.value = false
  }
}

function switchMode(value) {
  mode.value = value
  errorText.value = ''
}
</script>

<template>
  <div class="login-page">
    <section class="login-brand">
      <div class="login-logo">
        <div class="brand-logo-card">
          <img class="brand-logo" src="/brand-logo.png" alt="R&L Medical 归领医疗" />
        </div>
        <div class="login-product">
          <img class="app-icon login-app-icon" src="/app-icon.svg" width="52" height="52" alt="" aria-hidden="true" />
          <div>
            <div class="brand-name">归领素材雷达</div>
            <div class="brand-sub">蝉妈妈直播引流素材库</div>
          </div>
        </div>
      </div>
      <div>
        <h1 class="login-headline">把每一条<br><span>跑量素材</span>，留在本地。</h1>
        <p class="login-desc">按筛选条件追踪直播引流视频前十，保存视频、封面和投放指标。同一条件再次抓取时，自动与本地快照比较新增、保留和移出。</p>
        <div class="login-points">
          <div class="login-point"><Sparkles :size="17" />条件指纹与前十榜单快照</div>
          <div class="login-point"><Database :size="17" />视频、封面和元数据本地保存</div>
          <div class="login-point"><ShieldCheck :size="17" />单并发、拟人化等待、风控即停</div>
        </div>
      </div>
      <div style="position:relative;color:#706b63;font-size:12px">本地部署 · 数据保存在本机 · 面向电商运营</div>
    </section>

    <section class="login-panel">
      <div class="login-card">
        <h1>{{ title }}</h1>
        <p>{{ subtitle }}</p>
        <div class="login-tabs">
          <button :class="{ active: mode === 'login' }" @click="switchMode('login')">登录</button>
          <button :class="{ active: mode === 'register' }" @click="switchMode('register')">注册</button>
        </div>
        <form class="login-form" @submit.prevent="submit">
          <div v-if="mode === 'register'" class="field">
            <label class="label">显示名称</label>
            <input v-model="form.display_name" class="input" maxlength="40" placeholder="例如：小红书运营组" />
          </div>
          <div class="field">
            <label class="label">账号</label>
            <input v-model="form.username" class="input" autocomplete="username" placeholder="英文字母、数字或手机号" />
          </div>
          <div class="field">
            <label class="label">密码</label>
            <input v-model="form.password" class="input" type="password" autocomplete="current-password" placeholder="请输入密码" />
          </div>
          <div v-if="errorText" class="login-error">{{ errorText }}</div>
          <button class="btn btn-primary btn-block" :disabled="loading" type="submit">
            {{ loading ? '处理中…' : mode === 'login' ? '登录工作台' : '注册并登录' }} <ArrowRight :size="16" />
          </button>
        </form>
        <div class="login-foot">账号仅保存在本机数据库。目标站点登录需要在系统设置中单独完成，密码不会写入代码或日志。</div>
      </div>
    </section>
  </div>
</template>
