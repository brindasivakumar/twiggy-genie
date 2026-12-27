const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const TOKEN_KEY = 'twiggy_access_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export function isAuthenticated() {
  return Boolean(getToken())
}

export function getUserIdFromToken() {
  const token = getToken()
  if (!token) return null
  try {
    const payload = token.split('.')[0]
    const decoded = atob(payload)
    return JSON.parse(decoded).user_id
  } catch {
    return null
  }
}

function detailMessage(detail) {
  if (typeof detail === 'string') {
    const message = detail.trim()
    if (!message) return 'The request could not be completed.'
    try {
      const parsed = JSON.parse(message)
      if (typeof parsed === 'string' || (parsed && typeof parsed === 'object')) {
        return detailMessage(parsed)
      }
    } catch {
      return message
    }
    return message
  }
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => detailMessage(item))
      .filter((message) => message !== 'The request could not be completed.')
    return messages.length ? messages.join(' ') : 'The request could not be completed.'
  }
  if (detail && typeof detail === 'object') {
    if (detail.detail !== undefined) return detailMessage(detail.detail)
    if (typeof detail.message === 'string') return detailMessage(detail.message)
    if (typeof detail.msg === 'string') return detailMessage(detail.msg)
    if (detail.error !== undefined) return detailMessage(detail.error)
  }
  return 'The request could not be completed.'
}

export async function apiRequest(path, options = {}) {
  const token = getToken()
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) }
  if (token) headers.Authorization = `Bearer ${token}`

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers })
  } catch {
    throw new Error('Cannot reach the Twiggy API. Make sure the backend is running.')
  }

  let data = null
  const text = await response.text()
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = text
    }
  }

  if (response.status === 401) {
    setToken(null)
    window.dispatchEvent(new CustomEvent('twiggy:auth-expired'))
  }
  if (!response.ok) {
    throw new Error(detailMessage(data?.detail ?? data))
  }
  return data
}

export const authApi = {
  login: (email, password) => apiRequest('/api/auth/login', {
    method: 'POST',
    body: JSON.stringify({ email, password }),
  }),
  signup: (payload) => apiRequest('/api/auth/signup', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),
}

export const profileApi = {
  get: () => apiRequest('/api/users/me'),
  update: (profile) => apiRequest('/api/users/me', {
    method: 'PATCH',
    body: JSON.stringify(profile),
  }),
  getDefaultAddress: () => apiRequest('/api/users/me/default-address'),
  saveDefaultAddress: (address) => apiRequest('/api/users/me/default-address', {
    method: 'PUT',
    body: JSON.stringify(address),
  }),
}

export const restaurantApi = {
  list: (params = {}) => {
    const query = new URLSearchParams()
    Object.entries(params).forEach(([key, value]) => {
      if (value !== '' && value !== undefined && value !== null) query.set(key, value)
    })
    const suffix = query.toString() ? `?${query}` : ''
    return apiRequest(`/api/restaurants/${suffix}`)
  },
  menu: (restaurantId) => apiRequest(`/api/restaurants/${restaurantId}/menu`),
}

export const cartApi = {
  get: () => apiRequest('/api/cart/'),
  add: (dishId, quantity = 1) => apiRequest('/api/cart/items', {
    method: 'POST',
    body: JSON.stringify({ dish_id: dishId, quantity }),
  }),
  update: (dishId, quantity) => apiRequest(`/api/cart/items/${dishId}`, {
    method: 'PUT',
    body: JSON.stringify({ quantity }),
  }),
  remove: (dishId) => apiRequest(`/api/cart/items/${dishId}`, { method: 'DELETE' }),
}

export const orderApi = {
  preview: () => apiRequest('/api/orders/preview', { method: 'POST' }),
  place: (confirmationToken, confirmHighValue = false) => apiRequest('/api/orders/place', {
    method: 'POST',
    body: JSON.stringify({
      confirm_high_value: confirmHighValue,
      ...(confirmationToken ? { confirmation_token: confirmationToken } : {}),
    }),
  }),
  track: (orderId) => apiRequest(`/api/orders/${orderId}`),
  cancel: (orderId) => apiRequest(`/api/orders/${orderId}/cancel`, { method: 'POST' }),
  simulate: (orderId) => apiRequest(`/api/orders/${orderId}/simulate`, { method: 'POST' }),
}