"""E3 设置：设置分组 `kb`（组 kb 全局唯一，由本插件声明全部字段）。"""

from core.host import SettingsContribution, SettingsGroup, get_setting

from .service import encoder as enc_service


def _check() -> list[dict]:
    """真实检查：读当前配置并探查模型文件是否存在。"""
    ok, detail = enc_service.check_model_ready()
    cfg = enc_service.current_config()
    return [
        {"name": "向量模型", "ok": ok, "detail": detail},
        {
            "name": "检索参数",
            "ok": True,
            "detail": (
                f"top_k={get_setting('kb.top_k', 5)}，"
                f"min_score={get_setting('kb.min_score', 0.45)}，"
                f"最大长度={cfg['max_length']}，"
                f"查询指令={'开启' if cfg['use_query_instruction'] else '关闭'}"
            ),
        },
    ]


def _on_change(changed: dict) -> list[str]:
    # 配置已变化：清掉进程内编码器缓存；下次调用按新配置的 (目录, 最大长度) 重建
    enc_service.clear_cache()
    keys = set(changed)
    notes: list[str] = []
    if "kb.embedding_dir" in keys or "kb.embedding_max_length" in keys:
        notes.append("向量模型配置已更新，编码器缓存已清空；更换模型目录后请执行 kb_reindex 重建向量")
    if "kb.query_instruction" in keys:
        notes.append("查询指令开关已更新，即时生效")
    if "kb.top_k" in keys or "kb.min_score" in keys:
        notes.append("检索参数已更新，即时生效")
    if not notes:
        notes.append("知识库设置已更新")
    return notes


SETTINGS = SettingsContribution(
    group=SettingsGroup(
        key="kb",
        label="知识库",
        note="组 kb 共用设置：向量模型、检索候选数与阈值（由 kb.embed 声明）",
        order=800,
    ),
    fields={
        "kb.top_k": {"type": int, "min": 1, "max": 50, "label": "检索候选数（1–50）"},
        "kb.min_score": {"type": float, "min": 0.0, "max": 1.0, "label": "最低相似度阈值（0–1）"},
        "kb.embedding_dir": {
            "type": str, "path": "dir", "allow_empty": True,
            "label": "本地向量模型目录",
        },
        "kb.embedding_max_length": {
            "type": int, "min": 16, "max": 4096,
            "label": "向量最大长度（16–4096）",
        },
        "kb.query_instruction": {"type": bool, "label": "查询侧是否加指令前缀"},
    },
    defaults={
        "kb.top_k": 5,
        "kb.min_score": 0.45,
        "kb.embedding_dir": "",
        "kb.embedding_max_length": 512,
        "kb.query_instruction": True,
    },
    check=_check,
    on_change=_on_change,
)
