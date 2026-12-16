import { get, post } from './request'

export const listTasks = (limit = 50) => get('/tasks', { query: { limit } })
export const getTask = (taskId) => get(`/tasks/${taskId}`)
export const listTurns = (taskId) => get(`/tasks/${taskId}/turns`)
export const createTask = (type, params = {}) => post('/tasks', { type, params })
export const abortTask = (taskId) => post(`/tasks/${taskId}/abort`)
export const resumeTask = (taskId) => post(`/tasks/${taskId}/resume`)

// 状态元数据由后端提供（NFR-M3：枚举不许前端硬编码第二份）
export const getStateMeta = () => get('/meta/states')
