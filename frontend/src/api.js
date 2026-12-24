const TOKEN_KEY = 'cmm_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  constructor(message, status = 0, code = '', details = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

function detailToMessage(payload) {
  if (!payload) return '请求失败，请稍后重试'
  const detail = payload.detail
  if (typeof detail === 'string' && detail) return detail
  if (detail && typeof detail === 'object') {
    return detail.message || detail.msg || detail.code || '请求失败，请稍后重试'
  }
  return payload.message || '请求失败，请稍后重试'
}

export async function request(path, { method = 'GET', body, headers = {}, timeout = 25000 } = {}) {
  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeout)
  const finalHeaders = { Accept: 'application/json', ...headers }
  const token = getToken()
  if (token) finalHeaders.Authorization = `Bearer ${token}`
  let requestBody
  if (body instanceof FormData) {
    requestBody = body
  } else if (body !== undefined) {
    finalHeaders['Content-Type'] = 'application/json'
    requestBody = JSON.stringify(body)
  }

  try {
    const response = await fetch(path, {
      method,
      headers: finalHeaders,
      body: requestBody,
      credentials: 'include',
      signal: controller.signal,
    })
    const contentType = response.headers.get('content-type') || ''
    let payload = null
    if (contentType.includes('application/json')) {
      try { payload = await response.json() } catch { payload = null }
    } else {
      const text = await response.text()
      payload = text ? { detail: text } : null
    }
    if (response.status === 401) {
      clearToken()
      window.dispatchEvent(new CustomEvent('cmm:unauthorized'))
      throw new ApiError('登录已失效，请重新登录', 401, 'UNAUTHORIZED')
    }
    if (!response.ok) {
      const detail = payload && payload.detail
      throw new ApiError(detailToMessage(payload), response.status, detail?.code || '', detail)
    }
    return payload
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error.name === 'AbortError') throw new ApiError('请求超时，请检查本地服务后重试', 0, 'TIMEOUT')
    throw new ApiError('无法连接本地服务，请确认后端已启动', 0, 'NETWORK')
  } finally {
    window.clearTimeout(timer)
  }
}

export const api = {
  get: (path, options) => request(path, { ...options, method: 'GET' }),
  post: (path, body, options) => request(path, { ...options, method: 'POST', body }),
  put: (path, body, options) => request(path, { ...options, method: 'PUT', body }),
  delete: (path, body, options) => request(path, { ...options, method: 'DELETE', body }),
}

export function authUrl(path) {
  const token = getToken()
  if (!token) return path
  return `${path}${path.includes('?') ? '&' : '?'}token=${encodeURIComponent(token)}`
}

export async function downloadFile(path, filename) {
  const token = getToken()
  const headers = { Accept: '*/*' }
  if (token) headers.Authorization = `Bearer ${token}`
  const response = await fetch(authUrl(path), { headers, credentials: 'include' })
  if (!response.ok) {
    let message = '导出失败，请稍后重试'
    try {
      const payload = await response.json()
      message = detailToMessage(payload)
    } catch { /* keep default */ }
    throw new ApiError(message, response.status)
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}
