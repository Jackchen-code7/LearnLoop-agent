# tutor.guide · 作业辅导 · 分级指导

## 负责什么

- L1–L4 分级指导：L1 确定性拼装（不调用模型），L2–L4 经平台 `llm_chat` 生成
- 返回 `allowed` / `forbidden` / `submittable`（前端不得硬编码级别语义）
- L4 强制加「AI 生成，不可提交」且 `submittable=false`
- 级别切换与留痕（`plg_tutor_guide_level_log`）
- 弱项汇总（`tutor_expose_weakpoints`，供 W5 只读消费）：草稿检查问题 + 未覆盖知识点
- 提供 `/api/plugins/tutor.guide/assignments/<id>/level`、`/guide`、`/levels` 接口

## 扩展点

- E1 工具：`tutor_guide`、`tutor_expose_weakpoints`（对外）；`tutor_guide_set_level`、`tutor_guide_level_logs`、`tutor_guide_record_weakpoint`（组内/接口）
- E2 接口：`/api/plugins/tutor.guide`
- E5 表：`plg_tutor_guide_level_log`、`plg_tutor_guide_weakpoint`
- E6 错误码：`TUTOR_GUIDE_*`
- E9 健康项：`tutor_guide_ready`

## 依赖

- `tutor.plan`（经内部工具读取步骤），间接依赖 `tutor.parse` 与 `kb.search`
- 平台 Host API：`llm_chat` / `llm_available` / `resolve_tool` / `db`

## 配置项

无独立设置项；L2–L4 使用平台模型网关（`MKAP_LLM_API_KEY` / `model.llm_model`）。

## 已知限制

- 未配置模型密钥时仅 L1 可用；L2–L4 返回 `TUTOR_GUIDE_LLM_FAILED`（不伪造内容）
- L1 未规划步骤时按作业解析条目确定性拼装，知识点标「知识库暂无覆盖」
- 级别未变化时不写留痕（`logged=false`）；级别变化写一条留痕
- 弱项按 `(topic, source, ref)` 去重，按严重度、更新时间降序返回
