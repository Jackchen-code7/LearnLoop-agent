## 这个 PR 做了什么

<!-- 一句话。如果是新增插件，写插件 id；如果是内核改动，写 chore/core -->

## 属于哪一类

- [ ] 新增插件 `<插件 id>`
- [ ] 插件内部迭代（工具 / 接口 / 设置 / 任务类型 / 表）
- [ ] 插件文档 / README 补齐
- [ ] 平台内核改动（**必须先在 issue 里说明，并走 chore/core 分支**）
- [ ] 修复

## 自查清单（评审会按这 8 条逐项看）

- [ ] 我只改了自己负责的目录：`backend/plugins/<id>/`、`frontend/src/plugins/<id>/`
- [ ] manifest 的 `id` 与目录名一致（点号 <-> 下划线）
- [ ] 命名空间正确：工具名唯一、接口在 `/api/plugins/<id>`、设置键 `<group>.*`、表名 `plg_<id下划线>_*`、错误码 `<ID大写>_`
- [ ] 插件没有 import 平台内核（`python scripts/check_boundaries.py` 通过）
- [ ] 工具失败返回 `ToolResult.failure`，没有吞异常
- [ ] 新增设置项已在插件里声明，没有去改 `Settings.vue`
- [ ] 如果新增了表，表名前缀正确，且没有改平台表结构
- [ ] 组与入口一致：`group` 拼写与其他成员相同；组内至多一个 `frontend_entry`；非入口成员在入口的依赖链上
- [ ] 插件 README 写清：负责什么、用到的扩展点、配置项默认值、已知限制

## 怎么验证

<!-- 贴命令与结果，不要只写"测过了" -->

```bash
python 基本框架/scripts/verify_platform.py
cd 基本框架/backend && python -m pytest -q
```

## 演示步骤（给评审 / 验收看）

1.
2.

## 影响范围

- [ ] 只影响本插件
- [ ] 影响其他插件（说明是哪个、为什么）
- [ ] 影响平台契约（**需要组长 + 至少一名其他成员 approve**）
