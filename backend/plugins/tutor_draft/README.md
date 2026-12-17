# tutor.draft · 作业辅导 · 草稿检查

## 负责什么

- 草稿问题检查（仅当前级别 L3/L4 可提交）
- 只返回 `problems` 与 `questions`，**不返回任何改写结果**
- 草稿只追加不修改（`plg_tutor_draft_record`）
- 将检查出的问题经组内工具上报 `tutor.guide`，供弱项汇总使用

## 扩展点

- E1 工具：`tutor_review_draft`（对外）、`tutor_draft_list_records`（组内）
- E5 表：`plg_tutor_draft_record`
- E6 错误码：`TUTOR_DRAFT_*`
- E9 健康项：`tutor_draft_ready`

## 依赖

- `tutor.guide`（读取当前级别、上报弱项），间接依赖 `tutor.plan` / `tutor.parse`

## 配置项

无独立设置项；草稿检查为确定性规则，不调用模型。

## 已知限制

- 检查为规则型：空、过短、未体现步骤要求关键词、未说明产出物，不做语义评分或改写
- 弱项上报失败只记录日志，不影响草稿检查结果
- 同一草稿重复提交会各自追加一条记录（不会修改旧记录）
