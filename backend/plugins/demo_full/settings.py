"""E3 设置：本插件自己的分组（注意 key 与 demo.settings 的 `demo` 不同）。

设置分组全局唯一，是平台能自动合并的**前提**：
用户看到的是"一个设置页"，平台看到的是"若干互不冲突的分组"。
"""

from core.host import SettingsContribution, SettingsGroup, get_setting


def _check() -> list[dict]:
    """真实检查：读一次配置，不是判空。"""
    limit = get_setting("demofull.max_notes", 50)
    return [
        {
            "name": "示例记录保留条数",
            "ok": isinstance(limit, int) and 1 <= limit <= 100,
            "detail": f"当前上限 {limit} 条",
        }
    ]


def _on_change(changed: dict) -> list[str]:
    return [f"契约自证插件设置已更新：{', '.join(sorted(changed))}"]


SETTINGS = SettingsContribution(
    group=SettingsGroup(
        key="demofull",
        label="示例插件（demo.full）",
        note="本组演示：不同插件使用不同分组，平台合并成一页",
        order=910,
    ),
    fields={
        "demofull.max_notes": {"type": int, "min": 1, "max": 100, "label": "记录保留条数（查询上限）"},
    },
    defaults={
        "demofull.max_notes": 50,
    },
    check=_check,
    on_change=_on_change,
)
