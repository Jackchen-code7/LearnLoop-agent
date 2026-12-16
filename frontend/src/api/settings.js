import { get, put, request } from './request'

/** 读取设置。返回 { values, fields, groups, secrets, files, paths }，不含任何密钥值。 */
export const getSettings = () => get('/settings')

/** 保存设置。values 只包含要改的项；校验失败时抛出 ApiError（details 里是逐项原因）。 */
export const saveSettings = (values) => put('/settings', { values })

/** 连通性校验（真实请求，不是判空）。 */
export const checkSettings = (options = {}) =>
  request('/settings/check', { method: 'POST', body: options, timeout: 60_000 })
