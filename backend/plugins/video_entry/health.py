"""E9 健康项：视频知识化接口依赖的工具是否都已注册。"""

from core.host import HealthItem, resolve_tool

_REQUIRED_TOOLS = (
    "video_fetch",
    "video_transcribe",
    "video_chunk",
    "kb_ingest_chunks",
    "video_fetch_create_source",
    "video_fetch_get_source",
    "video_fetch_list_sources",
    "video_fetch_update_source",
    "video_fetch_delete_source",
    "video_fetch_segments",
    "video_fetch_chunks_batch",
)


def _check() -> tuple[bool, str]:
    missing = [name for name in _REQUIRED_TOOLS if resolve_tool(name) is None]
    if missing:
        return False, "视频知识化接口依赖的工具未注册：" + "、".join(missing)
    return True, "视频知识化接口就绪：/api/plugins/video.entry（来源 / 任务）"


ITEMS = [HealthItem(name="video_entry_api", check=_check, order=58)]
