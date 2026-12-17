"""E1 工具：知识库仓储的内部工具（组 kb 内通过 resolve_tool 调用）。

这些工具属于 W1 契约 1.5 节所说的"组内内部工具"，不对外承诺；
对外工具（kb_ingest_chunks / kb_search / kb_ask / kb_reindex）由上层插件注册。
每个工具都做参数防御并把失败转成结构化 ToolResult，不抛异常穿透。
"""

from core.host import Tool, ToolResult, ToolSpec

from .service import repo
from .service.repo import StoreError

_ERRORS = ["KB_STORE_NOT_FOUND", "KB_STORE_DB_FAILED", "BAD_PARAMS"]


def _failure(exc: Exception) -> ToolResult:
    if isinstance(exc, StoreError):
        return ToolResult.failure(exc.code, exc.detail)
    return ToolResult.failure("KB_STORE_DB_FAILED", f"{type(exc).__name__}: {exc}")


class WriteItemsTool(Tool):
    spec = ToolSpec(
        name="kb_store_write_items",
        description="【知识库组内部】把条目与其向量在同一事务写入知识库（按 provenance 幂等跳过）。",
        schema={
            "type": "object",
            "properties": {
                "entries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string"},
                            "provenance": {"type": "string"},
                            "source_ref": {"type": "string"},
                            "source_type": {"type": "string"},
                            "vector": {"type": "array", "items": {"type": "number"}},
                            "model": {"type": "string"},
                        },
                        "required": ["text", "provenance", "vector"],
                    },
                },
            },
            "required": ["entries"],
        },
        timeout_ms=30000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.write_items(kwargs.get("entries"))
            return ToolResult.success(
                data,
                summary=f"写入 {data['indexed']} 条，跳过 {data['skipped']} 条",
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class FilterNewTool(Tool):
    spec = ToolSpec(
        name="kb_store_filter_new",
        description="【知识库组内部】按 provenance 查重：返回已存在与尚不存在的清单。",
        schema={
            "type": "object",
            "properties": {
                "provenances": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["provenances"],
        },
        timeout_ms=10000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            provs = kwargs.get("provenances")
            if not isinstance(provs, list):
                return ToolResult.failure("BAD_PARAMS", "provenances 必须是字符串数组")
            data = repo.filter_new(provs)
            return ToolResult.success(
                data,
                summary=f"待写入 {len(data['new'])} 条，已存在 {len(data['existing'])} 条",
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class ListItemsTool(Tool):
    spec = ToolSpec(
        name="kb_store_list_items",
        description="【知识库组内部】分页列出知识条目，可按 source_ref、source_type 过滤。",
        schema={
            "type": "object",
            "properties": {
                "source_ref": {"type": "string"},
                "source_type": {"type": "string"},
                "limit": {"type": "integer"},
                "offset": {"type": "integer"},
            },
        },
        timeout_ms=10000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            limit = int(kwargs.get("limit", 20))
            offset = int(kwargs.get("offset", 0))
        except (TypeError, ValueError):
            return ToolResult.failure("BAD_PARAMS", "limit / offset 必须为整数")
        if limit < 1 or limit > 100 or offset < 0:
            return ToolResult.failure("BAD_PARAMS", "limit 须在 1~100，offset 须 ≥ 0")
        try:
            data = repo.list_items(
                source_ref=kwargs.get("source_ref"),
                source_type=kwargs.get("source_type"),
                limit=limit,
                offset=offset,
            )
            return ToolResult.success(
                data, summary=f"共 {data['total']} 条，本页 {len(data['items'])} 条"
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class GetItemTool(Tool):
    spec = ToolSpec(
        name="kb_store_get_item",
        description="【知识库组内部】按 item_id 取单条知识条目详情。",
        schema={
            "type": "object",
            "properties": {"item_id": {"type": "string"}},
            "required": ["item_id"],
        },
        timeout_ms=10000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.get_item(kwargs.get("item_id"))
            return ToolResult.success(data, summary=f"条目 {data['id']}（{data['source_type']}）")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class AllItemsTool(Tool):
    spec = ToolSpec(
        name="kb_store_all_items",
        description="【知识库组内部】一次返回全部条目（不含向量），供重建索引使用。",
        schema={"type": "object", "properties": {}},
        timeout_ms=30000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.all_items()
            return ToolResult.success(data, summary=f"共 {len(data['items'])} 条条目")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class VectorMetaTool(Tool):
    spec = ToolSpec(
        name="kb_store_vector_meta",
        description="【知识库组内部】返回向量表元信息（item_id / dim / model），不含向量本体。",
        schema={"type": "object", "properties": {}},
        timeout_ms=10000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.vector_meta()
            return ToolResult.success(data, summary=f"共 {len(data['vectors'])} 条向量")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class LoadIndexTool(Tool):
    spec = ToolSpec(
        name="kb_store_load_index",
        description="【知识库组内部】加载全部「条目 + 向量（base64 float32）」供语义检索构建内存索引。",
        schema={"type": "object", "properties": {}},
        timeout_ms=30000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.load_index()
            return ToolResult.success(
                data, summary=f"加载 {len(data['items'])} 条向量（维度 {data['dim']}）"
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class UpsertEmbeddingsTool(Tool):
    spec = ToolSpec(
        name="kb_store_upsert_embeddings",
        description="【知识库组内部】按 item_id 写入或覆盖向量（重建索引使用）。",
        schema={
            "type": "object",
            "properties": {
                "embeddings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "item_id": {"type": "string"},
                            "vector": {"type": "array", "items": {"type": "number"}},
                            "model": {"type": "string"},
                        },
                        "required": ["item_id", "vector"],
                    },
                },
            },
            "required": ["embeddings"],
        },
        timeout_ms=60000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.upsert_embeddings(kwargs.get("embeddings"))
            return ToolResult.success(data, summary=f"写入 {data['indexed']} 条向量")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class LookupItemsTool(Tool):
    spec = ToolSpec(
        name="kb_lookup_items",
        description=(
            "按 provenance 列表或来源标识（source_ref）查询知识库中已存在的条目，返回 item_id 与出处信息。"
            "只读、幂等、不依赖向量模型；用于写入幂等复用（拿到被 skipped 条目的 item_id）或按来源列举条目。"
            "至少提供 provenances 或 source_ref 之一。"
        ),
        schema={
            "type": "object",
            "properties": {
                "provenances": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "要查询的 provenance 列表（1–200 个非空字符串）；按输入顺序返回已命中的条目",
                },
                "source_ref": {
                    "type": "string",
                    "description": "来源标识（如 material_ref / web-<hash>）；返回该来源下最多 500 条",
                },
            },
        },
        timeout_ms=10000,
        max_retry=0,
        error_codes=["KB_STORE_BAD_PARAMS", "KB_STORE_DB_FAILED"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        provenances = kwargs.get("provenances")
        source_ref = kwargs.get("source_ref")
        if provenances is not None:
            if not isinstance(provenances, list):
                return ToolResult.failure("KB_STORE_BAD_PARAMS", "provenances 必须是字符串数组")
            cleaned: list = []
            for value in provenances:
                if not isinstance(value, str) or not value.strip():
                    return ToolResult.failure("KB_STORE_BAD_PARAMS", "provenances 的每一项都必须是非空字符串")
                cleaned.append(value.strip())
            unique = list(dict.fromkeys(cleaned))
            if not unique:
                return ToolResult.failure("KB_STORE_BAD_PARAMS", "provenances 不得为空")
            if len(unique) > 200:
                return ToolResult.failure("KB_STORE_BAD_PARAMS", "provenances 一次最多 200 个")
            provenances = unique
        if source_ref is not None:
            if not isinstance(source_ref, str) or not source_ref.strip():
                return ToolResult.failure("KB_STORE_BAD_PARAMS", "source_ref 必须是非空字符串")
            source_ref = source_ref.strip()
        if provenances is None and source_ref is None:
            return ToolResult.failure("KB_STORE_BAD_PARAMS", "至少提供 provenances 或 source_ref 之一")
        try:
            data = repo.lookup_items(provenances=provenances, source_ref=source_ref)
            items = data.get("items") or []
            return ToolResult.success(data, summary=f"查询到 {len(items)} 条知识条目")
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


class StatsTool(Tool):
    spec = ToolSpec(
        name="kb_store_stats",
        description="【知识库组内部】返回条目数、向量数、当前向量维度与最近索引时间。",
        schema={"type": "object", "properties": {}},
        timeout_ms=10000,
        error_codes=_ERRORS,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        try:
            data = repo.stats()
            return ToolResult.success(
                data,
                summary=f"{data['items']} 条目 / {data['embeddings']} 向量 / 维度 {data['dim']}",
            )
        except Exception as exc:  # noqa: BLE001
            return _failure(exc)


TOOLS = [
    WriteItemsTool(),
    FilterNewTool(),
    ListItemsTool(),
    GetItemTool(),
    AllItemsTool(),
    VectorMetaTool(),
    LoadIndexTool(),
    UpsertEmbeddingsTool(),
    LookupItemsTool(),
    StatsTool(),
]
