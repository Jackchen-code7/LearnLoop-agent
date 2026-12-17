# kb.embed · 知识库向量化

知识库内核（W1，组 `kb`）的向量化层：本地 ONNX 模型编码、条目入库、索引重建，并声明设置组 `kb`。

## 负责什么

- 对外工具（E1）：
  - `kb_ingest_chunks`：校验 `material_ref` / `source_type` / `chunks` 与 `provenance` 格式 →
    按 `provenance` 查重（已存在跳过）→ 批量编码 → 交给 `kb_store_write_items` 在单事务里写条目+向量。
    返回 `{indexed, item_ids, skipped}`；幂等。
    `provenance` 总长 ≤ 512 字符（超长返回 `KB_EMBED_BAD_PROVENANCE`）；联网来源（W4）约定：
    `source_type="other"`、`material_ref=web-<hash>`、`provenance=web-<hash>#url=<URL>`，幂等沿用 `provenance`。
  - `kb_reindex`：`force=true` 全量重编码并覆盖向量；缺省/`false` 只补齐缺失或维度/模型不符的向量。
    返回 `{indexed, dim}`。
- 内部工具：`kb_embed_text`（供 `kb.search` 编码查询向量）。
- 设置组 `kb`（E3）由本插件声明全部 5 个字段；`kb.search` 等通过 Host API `get_setting` 读取。
- 向量化语义：ONNX BGE 中文模型，CLS pooling（取 `last_hidden_state[:, 0]`）+ L2 归一化；
  查询侧按 `kb.query_instruction` 决定是否加 BGE 指令前缀，文档侧不加。

## 扩展点

E1（`kb_ingest_chunks`、`kb_reindex`、`kb_embed_text`）、E3（设置组 `kb`）、E6（`KB_EMBED_*`）、E9（健康项 `kb_embed_model`）。

## 依赖

- 插件依赖：`kb.store`（经内部工具 `kb_store_filter_new`、`kb_store_write_items`、
  `kb_store_all_items`、`kb_store_vector_meta`、`kb_store_upsert_embeddings` 访问存储）。
- 第三方依赖（**不加入** `backend/requirements.txt`，按需安装）：
  `numpy`、`onnxruntime`、`tokenizers`。缺失时工具返回 `KB_EMBED_FAILED`（可读提示），不会崩溃。
  本机 `mkap` 环境已包含这三个包。
- 模型目录布局：`<kb.embedding_dir>/onnx/model.onnx` 与 `<kb.embedding_dir>/tokenizer.json`
  （BGE-small-zh-v1.5 的 ONNX 导出布局）。把设置项 `kb.embedding_dir` 指向这样的模型目录即可。

## 配置项（设置组 `kb`，默认值）

| 键 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `kb.top_k` | int | 5 | 检索候选数（1–50） |
| `kb.min_score` | float | 0.45 | 最低相似度阈值（0–1） |
| `kb.embedding_dir` | str | `""` | 本地向量模型目录 |
| `kb.embedding_max_length` | int | 512 | 向量最大长度（16–4096） |
| `kb.query_instruction` | bool | true | 查询侧是否加指令前缀 |

`kb.embedding_dir` 为空或模型文件缺失时：健康项 `kb_embed_model` 报不可用，设置页连通性校验失败，
写入/重建返回 `KB_EMBED_FAILED`，检索返回 `KB_SEARCH_EMBED_FAILED`（均为可读错误，不崩溃）。
修改 `embedding_dir` 或 `embedding_max_length` 后请执行 `kb_reindex`。

## 已知限制

- 编码器缓存按 `(embedding_dir, embedding_max_length)` 建键；`embedding_dir` / 长度变化时
  `on_change` 会清空缓存，查询指令开关改动即时生效。
- 图片、音频等非文本内容不做编码（只编码文本块）。
- 模型加载与编码在请求/任务线程内同步完成；首次加载约 0.2 秒，大批量写入耗时随文本量增长。
