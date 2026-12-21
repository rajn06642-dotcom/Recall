import { safeGetStorage } from '../utils/format'

const DEFAULT_TIMEOUT_MS = 20000
let unauthorizedHandler = null

export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn
}

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'API_ERROR', detail = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.detail = detail
  }
}

export function getApiBaseUrl() {
  return (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/+$/, '')
}

function parseErrorMessage(payload, status) {
  if (!payload) {
    if (status === 401) return 'Your session has expired. Please sign in again.'
    if (status === 404) return 'The requested resource was not found.'
    if (status >= 500) return 'The server encountered an error. Please try again.'
    return 'Request failed. Please try again.'
  }
  if (typeof payload === 'string') return payload
  if (payload.error && typeof payload.error === 'object' && typeof payload.error.message === 'string') {
    return payload.error.message
  }
  if (typeof payload.detail === 'string') return payload.detail
  if (Array.isArray(payload.detail) && payload.detail[0]?.msg) {
    return payload.detail[0].msg
  }
  if (typeof payload.message === 'string') return payload.message
  if (typeof payload.error === 'string') return payload.error
  return 'Something went wrong while contacting the server.'
}

export async function httpRequest(path, options = {}) {
  const {
    method = 'GET',
    body,
    headers = {},
    timeoutMs = DEFAULT_TIMEOUT_MS,
  } = options

  const controller = new AbortController()
  const timer = window.setTimeout(() => controller.abort(), timeoutMs)
  const token = safeGetStorage('kp-token')

  const reqHeaders = {
    Accept: 'application/json',
    ...headers,
  }

  if (body !== undefined) {
    reqHeaders['Content-Type'] = 'application/json'
  }
  if (token) {
    reqHeaders.Authorization = `Bearer ${token}`
  }

  const url = `${getApiBaseUrl()}${path.startsWith('/') ? path : `/${path}`}`

  try {
    const response = await fetch(url, {
      method,
      headers: reqHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })

    const text = await response.text()
    let data = null
    if (text) {
      try {
        data = JSON.parse(text)
      } catch {
        data = text
      }
    }

    if (!response.ok) {
      if (response.status === 401 && typeof unauthorizedHandler === 'function') {
        unauthorizedHandler()
      }
      throw new ApiError(parseErrorMessage(data, response.status), {
        status: response.status,
        code: `HTTP_${response.status}`,
        detail: data,
      })
    }

    return data
  } catch (err) {
    if (err instanceof ApiError) throw err
    if (err?.name === 'AbortError') {
      throw new ApiError('The request timed out. Please check your connection and retry.', {
        code: 'TIMEOUT',
      })
    }
    throw new ApiError(
      `Unable to reach the Recall API at ${getApiBaseUrl()}. Make sure the backend is running or switch VITE_USE_MOCKS=true.`,
      { code: 'NETWORK_ERROR' }
    )
  } finally {
    window.clearTimeout(timer)
  }
}
