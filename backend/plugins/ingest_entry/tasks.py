"""以任务为单位分阶段摄入，只有 W1 确认写入后才推进断点。"""

from core.host import DomainError, TaskType, db, final_decision, tool_decision

from .models import Material
from .service import store

_BATCH_SIZE = 32


class IngestDecider:
    def __init__(self, params):
        self.file_id = params.get("file_id")
        self.sent = 0

    def decide(self, ctx):
        last = ctx.observations[-1] if ctx.observations else None
        if last is None:
            try:
                row = store.begin(self.file_id, ctx.task_id)
            except DomainError as exc:
                raise RuntimeError(f"{exc.code}: {exc.message}") from exc
            if not row.chunk_count:
                return tool_decision("ingest_parse", {"file_id": row.file_id}, "提取文档文字与位置")
        else:
            row = db.session.get(Material, self.file_id)
            if not last.ok:
                # 平台只保留 ToolResult.brief()，失败格式为「错误码: 原因」。
                code, separator, reason = last.brief.partition(": ")
                row.state = "failed"
                row.error_code = code if separator else "INTERNAL"
                row.reason = reason if separator else last.brief
                db.session.commit()
                raise RuntimeError(last.brief)

            if last.tool == "ingest_parse":
                row.warnings = ctx.ingest_parsed["warnings"]
                db.session.commit()
                return tool_decision(
                    "ingest_chunk", {"file_id": row.file_id},
                    "清洗文本并构造带出处的分块",
                )
            if last.tool == "ingest_chunk":
                store.save_chunks(row, *ctx.ingest_chunked)
                del ctx.ingest_parsed, ctx.ingest_chunked
            if last.tool == "kb_ingest_chunks":
                row.indexed_count += self.sent
                db.session.commit()

        if row.indexed_count == row.chunk_count:
            row.state = "indexed"
            db.session.commit()
            return final_decision(f"{row.title} 已入库，共 {row.chunk_count} 个知识块")

        batch = store.chunks_after(row.id, row.indexed_count, _BATCH_SIZE)
        if not batch:
            raise DomainError("INGEST_CHUNK_FAILED", "缺少已保存的分块，请重新上传")
        self.sent = len(batch)
        return tool_decision(
            "kb_ingest_chunks",
            {
                "material_ref": row.id,
                "source_type": "document",
                "chunks": [{"text": c.text, "provenance": c.provenance} for c in batch],
            },
            f"写入知识库第 {batch[0].seq}–{batch[-1].seq} 块，共 {row.chunk_count} 块",
        )


def _build(params, registry):
    return IngestDecider(params)


TASKS = [TaskType(
    code="ingest_document",
    title="解析资料并入库",
    description="解析上传文件，按出处分块并写入知识库",
    params_schema={
        "type": "object",
        "properties": {"file_id": {"type": "string", "description": "已上传的资料文件标识"}},
        "required": ["file_id"],
    },
    build_decider=_build,
)]
