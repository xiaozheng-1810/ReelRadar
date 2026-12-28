export function formatNumber(value) {
  const number = Number(value || 0)
  if (!Number.isFinite(number)) return '-'
  return new Intl.NumberFormat('zh-CN').format(number)
}

export function formatCompact(value) {
  const number = Number(value || 0)
  if (!Number.isFinite(number)) return '-'
  if (Math.abs(number) >= 100000000) return `${(number / 100000000).toFixed(1).replace(/\.0$/, '')}亿`
  if (Math.abs(number) >= 10000) return `${(number / 10000).toFixed(1).replace(/\.0$/, '')}w`
  return formatNumber(number)
}

export function formatBytes(value) {
  const bytes = Number(value || 0)
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / 1024 ** index).toFixed(index ? 1 : 0)} ${units[index]}`
}

export function formatDate(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '-'
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  }).format(date)
}

export function formatShortDate(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '-'
  return new Intl.DateTimeFormat('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }).format(date)
}

export function statusMeta(status) {
  const map = {
    queued: ['排队中', 'pill-warning'],
    running: ['运行中', 'pill-info'],
    success: ['已完成', 'pill-success'],
    failed: ['失败', 'pill-danger'],
    cancelled: ['已取消', 'pill-neutral'],
    logged_in: ['会话就绪', 'pill-success'],
    logging_in: ['登录中', 'pill-warning'],
    login_required: ['需要登录', 'pill-warning'],
    login_failed: ['登录失败', 'pill-danger'],
    downloaded: ['已保存', 'pill-success'],
    missing: ['未保存', 'pill-warning'],
    error: ['异常', 'pill-danger'],
  }
  return map[status] || [status || '未知', 'pill-neutral']
}

export function targetMeta(status) {
  const map = {
    logged_in: ['目标站已登录', 'ready'],
    logging_in: ['正在登录目标站', 'warn'],
    login_required: ['目标站需要登录', 'warn'],
    login_failed: ['目标站登录失败', 'bad'],
    mock: ['本地 Mock 模式', 'warn'],
  }
  return map[status] || ['目标站状态未知', 'warn']
}

export function errorGuidance(code) {
  const map = {
    TARGET_LOGIN_REQUIRED: ['目标站登录失效', '请到系统设置重新登录蝉妈妈，登录成功后再重试。'],
    RISK_CONTROL: ['触发平台风控', '任务已自动停止，未继续请求。请等待一段时间并确认账号状态后再手动重试。'],
    UNSUPPORTED_FILTER: ['筛选条件暂不支持', '该条件包含待适配筛选项，请修改条件后再抓取。'],
    PAGE_STRUCTURE_CHANGED: ['目标页面可能改版', '抓取器没有找到预期的页面结构，请刷新结构感知并检查页面。'],
    APP_RESTARTED: ['应用重启中断任务', '应用在任务执行中重启，请重新发起抓取。'],
    CRAWL_FAILED: ['抓取失败', '请查看任务日志，确认本地服务、浏览器和目标站状态后再重试。'],
  }
  return map[code] || ['任务未完成', '请查看任务日志了解具体原因。']
}
