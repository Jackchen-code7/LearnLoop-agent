"""E3 设置：设置分组 `tutor`（组 tutor 全局唯一，由 tutor.parse 声明全部字段）。"""

from core.host import SettingsContribution, SettingsGroup, get_setting

_LEVELS = ("L1", "L2", "L3", "L4")


def _check() -> list[dict]:
    """真实检查：读取当前配置，报告默认级别、步骤上限与多模态模型是否配置。"""
    level = get_setting("tutor.default_level", "L1")
    max_steps = get_setting("tutor.max_steps", 10)
    web_max = get_setting("tutor.web_max_results", 3)
    model = str(get_setting("tutor.multimodal_model", "") or "").strip()
    return [
        {
            "name": "默认帮助级别",
            "ok": level in _LEVELS,
            "detail": f"当前默认级别 {level}（可选 L1–L4）",
        },
        {
            "name": "步骤数上限",
            "ok": isinstance(max_steps, int) and 1 <= max_steps <= 50,
            "detail": f"当前上限 {max_steps}（1–50）",
        },
        {
            "name": "空命中联网结果数",
            "ok": isinstance(web_max, int) and 1 <= web_max <= 10,
            "detail": f"空命中时每次最多采用 {web_max} 条联网搜索结果（1–10）",
        },
        {
            "name": "截图解析模型",
            "ok": bool(model),
            "detail": (
                f"已配置多模态模型：{model}"
                if model
                else "未配置：截图解析不可用，将提示改粘贴文字"
            ),
        },
    ]


def _on_change(changed: dict) -> list[str]:
    notes: list[str] = []
    keys = set(changed)
    if "tutor.default_level" in keys:
        notes.append("默认帮助级别已更新，仅对之后新建的作业生效")
    if "tutor.max_steps" in keys:
        notes.append("步骤数上限已更新，重新规划作业时生效")
    if "tutor.web_max_results" in keys:
        notes.append("空命中联网结果数已更新，重新规划作业时生效")
    if "tutor.multimodal_model" in keys:
        notes.append("截图解析多模态模型配置已更新")
    if not notes:
        notes.append("作业辅导设置已更新")
    return notes


SETTINGS = SettingsContribution(
    group=SettingsGroup(
        key="tutor",
        label="作业辅导",
        note="组 tutor 共用设置：默认级别、步骤数上限与截图解析模型（由 tutor.parse 声明）",
        order=820,
    ),
    fields={
        "tutor.default_level": {
            "type": str,
            "choices": list(_LEVELS),
            "label": "默认帮助级别（L1–L4）",
        },
        "tutor.max_steps": {
            "type": int,
            "min": 1,
            "max": 50,
            "label": "步骤数上限（1–50）",
        },
        "tutor.web_max_results": {
            "type": int,
            "min": 1,
            "max": 10,
            "label": "空命中联网搜索最多采用结果数（1–10）",
        },
        "tutor.multimodal_model": {
            "type": str,
            "allow_empty": True,
            "label": "截图解析多模态模型名（留空=未配置）",
        },
    },
    defaults={
        "tutor.default_level": "L1",
        "tutor.max_steps": 10,
        "tutor.web_max_results": 3,
        "tutor.multimodal_model": "",
    },
    check=_check,
    on_change=_on_change,
)
