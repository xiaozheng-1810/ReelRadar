import { reactive } from 'vue'
import { api, clearToken, getToken, setToken } from './api'

export const auth = reactive({
  user: null,
  ready: false,
})

export async function ensureAuth() {
  if (auth.ready && auth.user) return auth.user
  if (!getToken()) {
    auth.ready = true
    auth.user = null
    return null
  }
  try {
    const payload = await api.get('/api/auth/me')
    auth.user = payload.user
    auth.ready = true
    return auth.user
  } catch (error) {
    if (error.status === 401) {
      auth.user = null
      auth.ready = true
      clearToken()
      return null
    }
    auth.ready = true
    throw error
  }
}

export async function login(payload) {
  const data = await api.post('/api/auth/login', payload)
  setToken(data.token)
  auth.user = data.user
  auth.ready = true
  return data
}

export async function register(payload) {
  const data = await api.post('/api/auth/register', payload)
  setToken(data.token)
  auth.user = data.user
  auth.ready = true
  return data
}

export async function logout() {
  try {
    await api.post('/api/auth/logout')
  } finally {
    clearToken()
    auth.user = null
    auth.ready = true
  }
}
