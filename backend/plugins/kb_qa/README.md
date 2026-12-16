# kb.qa · 知识库检索增强问答

知识库内核（W1，组 `kb`）的问答层：基于检索结果生成带引用的回答；知识库无覆盖时如实告知且不调用模型。

## 负责什么

- 对外工具（E1）：`kb_ask`
  - 入参 `{question}`。
  - 流程：空问题检查 → 调用 `kb_search`（kb.search，默认 top_k 与 `kb.min_score` 阈值）→
    - 索引为空或无命中（或相关度均低于阈值）→ **不调用模型**，返回
      `{answer: "知识库暂无覆盖：…", citations: [], covered: false, reason: …}`；
    - 有命中 → 把命中结果按 `[1] [2] …` 编号拼入上下文（上限 6000 字，按条目边界截断）→
      调用 Host API `llm_chat` → 解析模型输出 JSON（容忍 ```json 围栏与前后文字）→
      校验引用：只保留出自本次检索命中的 `item_id`（越界编号、不存在的 item_id 一律丢弃）→
      无有效引用或模型声明资料不足 → `covered=false`、`citations=[]`（不编造出处）。
  - 返回 `{answer, citations: [{item_id, provenance}], covered, reason}`。
- 提示词要求模型只输出 JSON：
  `{"answer": "带 [1] 标注的回答", "citations": [1], "sufficient": true}`。
- 错误码：`KB_QA_EMPTY_QUESTION`、`KB_QA_LLM_FAILED`（模型未配置密钥或调用失败）、
  `KB_QA_COVERAGE_NONE`（质量类；无覆盖一般以 `covered=false` 成功返回，本码用于显式失败场合）。
  检索失败（`KB_SEARCH_EMBED_FAILED` 等）除索引为空按无覆盖处理外，会透传搜索错误码。

## 扩展点

E1（`kb_ask`）、E6（`KB_QA_*`）、E9（健康项 `kb_qa_llm`）。

## 依赖

- 插件依赖：`kb.search`（传递依赖 `kb.embed`、`kb.store`）。
- 平台能力：Host API `llm_chat`、`llm_available`（模型网关与密钥由平台管理）；内部调用 `kb_search`。
- 失败码中透传的上游码：`KB_SEARCH_INDEX_EMPTY`、`KB_SEARCH_EMBED_FAILED`、`KB_EMBED_FAILED`。

## 配置项

本插件不声明设置。问答依赖平台模型网关配置与 `.env` 中的 `MKAP_LLM_API_KEY`
（未配置时 `kb_ask` 返回 `KB_QA_LLM_FAILED`；检索与浏览仍可用）。

## 已知限制

- 仅依据检索命中的知识条目回答，不做多轮对话记忆。
- 上下文长度上限 6000 字符，超长时按条目边界截断靠后的命中。
- 模型输出异常（非 JSON、无引用）时降级为 `covered=false`，不返回未经引用校验的内容。
