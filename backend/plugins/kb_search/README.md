# kb.search · 知识库语义检索

知识库内核（W1，组 `kb`）的检索层：对知识库条目做余弦检索，返回带出处与相关度的命中列表。

## 负责什么

- 对外工具（E1）：`kb_search`
  - 入参 `{query, top_k?}`；`top_k` 缺省取设置 `kb.top_k`（夹到 1–50）。
  - 流程：空 query 检查 → 经 `kb_embed_text`（kb.embed 的内部工具）编码查询向量 →
    经 `kb_store_load_index`（kb.store 的内部工具）从 `plg_kb_store_embedding` 加载全部向量 →
    余弦点积（向量均已归一化）→ 过滤 `score < kb.min_score` → 按 `score` 降序取前 `top_k`。
  - 返回 `{hits: [{item_id, text, provenance, score, source_ref, source_type}]}`。
  - 不维护持久索引文件：每次从向量表加载，**进程重启后自动从表重建索引**。
- 错误码：`KB_SEARCH_EMPTY_QUERY`（空查询）、`KB_SEARCH_INDEX_EMPTY`（索引为空或全部向量维度不符）、
  `KB_SEARCH_EMBED_FAILED`（向量模型未配置或查询编码失败）。
- 来源类型枚举（`source_type`）：`document` / `video` / `other`。

## 扩展点

E1（`kb_search`）、E6（`KB_SEARCH_*`）、E9（健康项 `kb_search_index`）。

## 依赖

- 插件依赖：`kb.embed`（传递依赖 `kb.store`）。
- 内部调用：`kb_embed_text`（kb.embed）、`kb_store_load_index`（kb.store）。
- 第三方依赖：无额外第三方依赖（纯 Python 点积，不引入 numpy / 向量数据库）。

## 配置项

本插件不声明设置；读取同组设置 `kb.top_k`（默认 5）与 `kb.min_score`（默认 0.45），
两者由 `kb.embed` 声明（见契约第五节）。改动即时生效。

## 已知限制

- 在线服务：每次检索都会从表加载全部向量（单机中小规模知识库，数千条量级以内），
  不保留进程内跨请求索引缓存。
- 更换向量模型后若未 `kb_reindex`：维度不一致的旧向量会被跳过；若全部不匹配，
  返回 `KB_SEARCH_INDEX_EMPTY` 并提示重建索引。
- 分数为余弦相似度（0–1 之间；BGE 归一化向量点积），不提供重排序（rerank）。
