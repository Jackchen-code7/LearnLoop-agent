# 空白插件 A（demo.a）

- 插件 id：`demo.a`
- 组：未声明 → 组键 = `demo.a`（单插件组）
- 后端目录：`backend/plugins/demo_a/`
- 前端目录：`frontend/src/plugins/demo_a/`
- 页面路由：`/demo-a`
- 侧栏入口：`空白功能 A`

## 负责什么

**不负责任何业务功能。** 用于演示"单个插件构成一组，并提供该组唯一的前端功能界面"。

## 用到的扩展点

| 扩展点 | 位置 | 说明 |
| --- | --- | --- |
| E9 健康项 | `health.py:ITEMS` | 声明自身已加载 |
| E7 前端页面 | `frontend/src/plugins/demo_a/manifest.js` | 路由 `/demo-a`；`frontend_entry: True` |

## 与 demo.b / demo.c / demo.d / demo.e 的关系

本插件**不属于** `demo_chain` 组，与它们无依赖关系。多插件组的规则见
[`demo.d` 的 README](../demo_d/README.md) 与
[02 插件开发公约](../../../平台化/02-插件开发公约.md) 的「插件组与功能入口」章节。

## 以它为起点新建带界面的插件

1. 复制 `backend/plugins/demo_a` 与 `frontend/src/plugins/demo_a` 两个目录；
2. 改 id、title、目录名、页面路由与 `nav.label`；
3. 若该插件属于某个多插件组，声明 `group`，并确认组内只有它一个 `frontend_entry`。

## 已知限制

- 空白界面不含任何业务逻辑与接口调用。
- 修改后需重启后端（插件装配）与前端（Vite 重新编译）。
