# kb.store · 知识库存储

知识库内核（W1，组 `kb`）的最底层：维护知识条目与向量两张表，并提供仓储内部工具。

## 负责什么

- E5 数据表：`plg_kb_store_item`（条目）、`plg_kb_store_embedding`（向量）。
- 内部工具（W1 契约 1.5 节，仅供组 kb 内通过 `resolve_tool` 调用）：
  `kb_store_write_items`、`kb_store_filter_new`、`kb_store_list_items`、`kb_store_get_item`、
  `kb_store_all_items`、`kb_store_vector_meta`、`kb_store_load_index`、
  `kb_store_upsert_embeddings`、`kb_store_stats`。
- 幂等写入：`provenance` 唯一，重复提交跳过并计入 `skipped`。
- 向量格式：float32 小端字节；`load_index` 以 base64 交上层解码。

## 扩展点

E1（内部工具）、E5（两张表）、E6（`KB_STORE_*`）、E9（健康项 `kb_store`）。

## 依赖

无插件依赖；只使用 Host API `db` / `new_id` / `utcnow` 与 SQLAlchemy（平台已装）。

## 配置项

本插件不声明设置；知识库设置组 `kb` 由 `kb.embed` 声明（见契约第五节）。

## 已知限制

- 没有自动迁移工具；表结构变更需在 PR 中说明迁移方式。
- `load_index` 一次返回全部向量，适合单机中小规模知识库（上千条量级）。
