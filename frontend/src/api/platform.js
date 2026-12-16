import { get, post } from './request'

/** 插件加载报告：谁启用了、谁失败了、失败原因。排障第一入口。 */
export const getPlugins = () => get('/platform/plugins')

/** 一屏总览：版本、注册表规模。 */
export const getSummary = () => get('/platform/summary')

/** 扩展点目录：平台对插件承诺的接口（写公约时以它为准）。 */
export const getContracts = () => get('/platform/contracts')

/** 错误码目录（含插件登记的错误码）。 */
export const getErrors = () => get('/platform/errors')

export const disablePlugin = (id) => post(`/platform/plugins/${id}/disable`)
export const enablePlugin = (id) => post(`/platform/plugins/${id}/enable`)

/** 已注册的任务类型（任务台的下拉来源）。 */
export const getTaskTypes = () => get('/meta/task-types')

/** 已注册的工具（工具卡片、文档生成用）。 */
export const getTools = () => get('/meta/tools')
