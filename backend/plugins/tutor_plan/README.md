# tutor.plan · 作业辅导 · 规划

## 负责什么

- 按作业解析结果确定性拆解步骤（步骤数受 `tutor.max_steps` 限制）
- 逐步调用 W1 `kb_search` 关联知识点与出处；空命中标记未覆盖，不编造
- 覆盖自检（covered / total / missing），不自动补步骤
- 持久化步骤记录（`plg_tutor_plan_step`），重复规划覆盖旧步骤

## 扩展点

- E1 工具：`tutor_plan_steps`（对外）、`tutor_plan_get_steps`、`tutor_plan_get_step`、`tutor_plan_uncovered_steps`（组内）
- E5 表：`plg_tutor_plan_step`
- E6 错误码：`TUTOR_PLAN_*`
- E9 健康项：`tutor_plan_ready`

## 依赖

- `tutor.parse`（读取作业记录）
- `kb.search`（调用 `kb_search` 检索知识点）

## 配置项（来自设置组 `tutor`，由 tutor.parse 声明）

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `tutor.max_steps` | `10` | 步骤数上限（1–50） |

## 已知限制

- 步骤拆解为确定性规则（按解析条目顺序），不做语义合并或自动补步
- `kb_search` 未注册/失败（含索引为空、向量模型不可用）时返回 `TUTOR_PLAN_KB_UNAVAILABLE`
- 知识点只保存 `item_id`、`provenance`、`score`，原文通过知识库条目查看
