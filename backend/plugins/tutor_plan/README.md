# tutor.plan · 作业辅导 · 规划

## 负责什么

- 按作业解析结果确定性拆解步骤（步骤数受 `tutor.max_steps` 限制）
- 逐步调用 W1 `kb_search` 关联知识点与出处；空命中标记未覆盖，不编造
- 空命中时按作业级两个独立开关处理：`web_search_enabled` 调 W0 `web_search` 获得联网参考 `web_sources`；`kb_expand_enabled` 再按 W1 联网来源约定调 `kb_ingest_chunks` 写入知识库，并用 `kb_lookup_items` 幂等复用；失败降级为 `warnings`，不中断规划
- 覆盖自检（covered / total / missing），不自动补步骤
- 持久化步骤记录（`plg_tutor_plan_step`）与联网来源记录（`plg_tutor_plan_web_source`），重复规划覆盖旧记录

## 扩展点

- E1 工具：`tutor_plan_steps`（对外）、`tutor_plan_get_steps`、`tutor_plan_get_step`、`tutor_plan_uncovered_steps`（组内）
- E5 表：`plg_tutor_plan_step`、`plg_tutor_plan_web_source`
- E6 错误码：`TUTOR_PLAN_*`
- E9 健康项：`tutor_plan_ready`

## 依赖

- `tutor.parse`（读取作业记录与作业级开关）
- `kb.search` / `kb.store` / `kb.embed`（`kb_search`、`kb_ingest_chunks`、`kb_lookup_items`；来源约定见 W1 契约）
- 平台 W0 联网搜索 Host API（`web_search`；`search.provider` 默认 `off`，需在设置页开启）

## 配置项（来自设置组 `tutor`，由 tutor.parse 声明）

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `tutor.max_steps` | `10` | 步骤数上限（1–50） |
| `tutor.web_max_results` | `3` | 空命中联网搜索最多采用结果数（1–10） |

## 已知限制

- 步骤拆解为确定性规则（按解析条目顺序），不做语义合并或自动补步
- `kb_search` 未注册/失败（含向量模型不可用）时返回 `TUTOR_PLAN_KB_UNAVAILABLE`；开启联网搜索时 `KB_SEARCH_INDEX_EMPTY` 视为空命中，可走联网/扩充分支
- 知识点保存 `item_id`、`provenance`、`score` 及可选来源字段 `source_type`/`source_ref`，原文通过知识库条目查看
- 联网搜索/入库失败不影响整体规划，结果在 `warnings` 与来源 `status/error` 中说明；单条 provenance 超过 512 字符会跳过入库
- 只有 `web_search_enabled=true` 且 `kb_expand_enabled=true` 时空命中结果才会写入知识库
