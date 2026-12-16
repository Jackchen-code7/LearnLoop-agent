/**
 * 前端插件注册表。
 *
 * **没有中心清单文件**：Vite 的 import.meta.glob 在构建期静态扫描
 * `src/plugins/ * /manifest.js`，新增一个前端插件只需要新增目录，
 * 不改路由、不改导航、不改任何平台文件。
 *
 * 与后端的一致性靠一份约定：目录名 = 插件 id 的下划线形式。
 * 不一致的插件会被跳过并打印原因（构建期就能在控制台看到）。
 */
const modules = import.meta.glob('../plugins/*/manifest.js', { eager: true })

function pickManifest(mod) {
  return mod?.default || mod?.manifest || mod?.PLUGIN || {}
}

function dirOf(path) {
  const parts = path.split('/')
  return parts[parts.length - 2]
}

const plugins = []
const usedPaths = new Set()
const pluginRoutes = []

for (const [path, mod] of Object.entries(modules)) {
  const dir = dirOf(path)
  const meta = pickManifest(mod)

  if (!meta || !meta.id) {
    console.warn(`[plugin-host] 跳过 ${path}：manifest 缺少 id`)
    continue
  }
  if (meta.id.replace(/\./g, '_') !== dir) {
    console.warn(
      `[plugin-host] 跳过 ${path}：目录名与插件 id 不一致（应命名为 ${meta.id.replace(/\./g, '_')}/）`,
    )
    continue
  }

  const record = {
    id: meta.id,
    // 插件组：未声明 group 时自成一组。侧栏的功能入口按组聚合，一组一个。
    group: meta.group || meta.id,
    title: meta.title || meta.id,
    order: meta.order ?? 100,
    nav: meta.nav || null,
    routes: [],
    settingsPanels: meta.settingsPanels || [],
    raw: meta,
  }

  for (const route of meta.routes || []) {
    if (!route.path || !route.component) {
      console.warn(`[plugin-host] ${meta.id} 的路由缺 path 或 component，已跳过`)
      continue
    }
    if (usedPaths.has(route.path)) {
      console.warn(`[plugin-host] ${meta.id} 的路由 ${route.path} 已被占用，已跳过`)
      continue
    }
    usedPaths.add(route.path)
    const entry = {
      path: route.path,
      name: route.name || `plugin-${meta.id.replace(/\./g, '-')}-${route.path.replace(/\//g, '-')}`,
      component: route.component,
      meta: {
        title: route.title || meta.title,
        icon: route.icon || meta.nav?.icon || '◇',
        plugin: meta.id,
        pluginTitle: meta.title,
      },
    }
    record.routes.push(entry)
    pluginRoutes.push(entry)
  }

  plugins.push(record)
}

plugins.sort((a, b) => (a.order - b.order) || a.id.localeCompare(b.id))

/**
 * 组导航：侧栏的功能入口，**一组一个**。
 *
 * 聚合规则：按 group 归并，取该组内声明了 nav 且有落地路由的插件作为入口。
 * 后端加载器已校验"一组至多一个入口"，这里再做一次兜底：若仍出现多个，
 * 只取 order 最小的一个并告警，避免侧栏出现两个指向同一功能的入口。
 * 组内无入口时（纯能力组）不产生导航项。
 */
const groupMap = new Map()
for (const plugin of plugins) {
  if (!groupMap.has(plugin.group)) groupMap.set(plugin.group, [])
  groupMap.get(plugin.group).push(plugin)
}

export const groupNav = [...groupMap.entries()]
  .map(([key, members]) => {
    const candidates = members.filter((p) => p.nav && p.routes.length)
    if (!candidates.length) return null
    if (candidates.length > 1) {
      console.warn(
        `[plugin-host] 组 ${key} 有 ${candidates.length} 个导航入口，仅使用 order 最小的一个`,
      )
    }
    const entry = candidates.sort((a, b) => (a.order - b.order) || a.id.localeCompare(b.id))[0]
    return {
      path: entry.routes[0].path,
      label: entry.nav.label || entry.title,
      icon: entry.nav.icon || '◇',
      note: entry.nav.note || '',
      group: key,
      plugin: entry.id,
      order: entry.order,
    }
  })
  .filter(Boolean)
  .sort((a, b) => (a.order - b.order) || a.label.localeCompare(b.label))

/** 设置页底部的插件面板（E8 / 前端扩展点）。 */
export const pluginSettingsPanels = plugins.flatMap((p) =>
  (p.settingsPanels || []).map((panel) => ({ ...panel, plugin: p.id })),
)

export { pluginRoutes }
export default plugins
