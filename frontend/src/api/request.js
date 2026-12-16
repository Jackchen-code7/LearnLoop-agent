/**
 * 统一的请求封装。
 *
 * 后端所有接口都返回同一外层结构（需求 7.1 节统一约束 1）：
 *   成功 { success: true, data }
 *   失败 { success: false, error, code }
 * 所以前端只需要这一个入口处理"成功取 data、失败抛 ApiError"，
 * 每个页面不必再自带一层 if (!res.ok) 判断。
 */

const BASE = '/api'
const DEFAULT_TIMEOUT = 30_000

export class ApiError extends Error {
  constructor(message, { code = 'UNKNOWN', status = 0, payload = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
    this.payload = payload
  }
}

/** 把错误码翻译成用户能照着做的动作（NFR-U2：错误提示必须可执行）。 */
export function describeError(error) {
  if (error instanceof ApiError) {
    if (error.code === 'NETWORK' || error.status === 0) {
      return '无法连接后端：请确认 Flask 已在 127.0.0.1:5000 启动'
    }
    return error.message || `${error.code}`
  }
  return error?.message || String(error)
}

export async function request(path, options = {}) {
  const {
    method = 'GET',
    body,
    query,
    timeout = DEFAULT_TIMEOUT,
    signal,
    raw = false,
  } = options

  let url = `${BASE}${path}`
  if (query) {
    const params = new URLSearchParams()
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== '') params.set(key, value)
    }
    const qs = params.toString()
    if (qs) url += `?${qs}`
  }

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  if (signal) signal.addEventListener('abort', () => controller.abort(), { once: true })

  let response
  try {
    response = await fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
  } catch (cause) {
    // 超时与断网都归到这里：给用户的行动指引是同一个（检查后端）
    throw new ApiError(
      cause?.name === 'AbortError' ? '请求超时' : '网络连接失败',
      { code: cause?.name === 'AbortError' ? 'TIMEOUT' : 'NETWORK' },
    )
  } finally {
    clearTimeout(timer)
  }

  if (raw) return response

  let payload = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok || payload?.success === false) {
    throw new ApiError(payload?.error || `请求失败（HTTP ${response.status}）`, {
      code: payload?.code || `HTTP_${response.status}`,
      status: response.status,
      payload,
    })
  }
  return payload?.data ?? null
}

export const get = (path, options) => request(path, { ...options, method: 'GET' })
export const post = (path, body, options) => request(path, { ...options, method: 'POST', body })
export const put = (path, body, options) => request(path, { ...options, method: 'PUT', body })
