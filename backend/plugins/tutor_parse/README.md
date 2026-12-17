# tutor.parse · 作业辅导 · 解析

## 负责什么

- 解析作业要求：文本（确定性规则）、纯文本类文档（txt/md/markdown）、截图（需多模态模型）
- 持久化作业记录（`plg_tutor_parse_assignment`）与当前帮助级别
- 声明并维护设置分组 `tutor`（默认级别、步骤数上限、截图解析模型）
- 向组内提供作业读取/列表/级别更新内部工具

## 扩展点

- E1 工具：`tutor_parse_assignment`（对外）、`tutor_parse_get_assignment`、`tutor_parse_list_assignments`、`tutor_parse_set_level`（组内）
- E3 设置：分组 `tutor`（唯一声明者）
- E5 表：`plg_tutor_parse_assignment`
- E6 错误码：`TUTOR_PARSE_*`
- E9 健康项：`tutor_parse_ready`

## 配置项（默认值）

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `tutor.default_level` | `L1` | 新作业默认帮助级别（L1–L4） |
| `tutor.max_steps` | `10` | 步骤数上限（1–50） |
| `tutor.multimodal_model` | `""` | 截图解析模型名；留空=未配置 |

## 已知限制

- 文档解析只支持纯文本类格式（txt/md/markdown 等）；PDF/DOCX 不支持，会返回 `TUTOR_PARSE_FAILED` 并提示改粘贴文字
- 截图解析依赖 `tutor.multimodal_model` 与平台模型密钥；未配置时不调用模型，返回 `TUTOR_PARSE_MULTIMODAL_MISSING`
- 文本/文档解析为确定性规则，不调用模型
