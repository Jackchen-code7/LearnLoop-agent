# ingest.chunk · 分块与定位

依赖 `ingest.parse`。通过 `resolve_tool("ingest_chunk")` 调用，传 `file_id` 即可自动解析。已经有解析结果时，把 `blocks` 传给可选参数 `chunks`，可省去重复解析。

返回的 `count` 是块数。`chunks` 每一项包含 `text`、`provenance`。空数组会返回 `INGEST_EMPTY_CONTENT`，无效定位会返回 `INGEST_CHUNK_FAILED`。

## 出处与重试

- 分块遵守 `ingest.chunk_max_chars`。超长文本优先在目标长度附近的标点处分开，连续短段可合并，文档页之间保持独立。
- W1 以出处判重，文档定位只接受 `#page=数字` 或 `#para=数字`。合并段使用首段定位。长页或长段的首块沿用原定位，续块依次分配原段号范围以外的段号。
- 资料库另外保存每块的原始起止位置。定位编号从 1 开始，同样的输入和设置会得到相同的出处。

在后端目录运行 `python -m pytest tests/contract_ingest.py plugins/ingest_chunk/tests` 可验证组内接口、字符上限和 W1 去重。
