import { request } from './request'

/** 健康检查返回裸对象（不带 success/data 外层），所以走 raw 再自行解析。 */
export async function health() {
  const response = await request('/health', { raw: true, timeout: 8000 })
  return response.json()
}
