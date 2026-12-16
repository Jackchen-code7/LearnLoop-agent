# 空白插件 C（demo.c）

- 组：`demo_chain`
- 依赖：`demo.b`
- 界面：无（`frontend_entry` 未声明）
- 角色：依赖链中间层，被 `demo.d` 依赖

## 负责什么

无业务功能。仅作为 `demo_chain` 组的中间依赖，用于演示多级依赖链。

## 用到的扩展点

| 扩展点 | 位置 | 说明 |
| --- | --- | --- |
| E9 健康项 | `health.py:ITEMS` | 声明自身已加载 |

## 依赖关系

```
demo.b ──► demo.c ──► demo.d（组入口，提供界面）
                       ▲
demo.e ────────────────┘
```

## 验证要点

禁用 `demo.b` 后重启：`demo.c` 与 `demo.d` 都应变为 `failed`，`reason` 指明缺少 `demo.b`。
