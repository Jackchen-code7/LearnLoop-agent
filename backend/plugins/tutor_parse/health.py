"""E9 健康项：作业表可读性与截图解析配置状态。"""

from core.host import HealthItem, get_setting, resolve_tool


def _check() -> tuple[bool, str]:
    tool = resolve_tool("tutor_parse_list_assignments")
    if tool is None:
        return False, "内部工具 tutor_parse_list_assignments 未注册（tutor.parse 未启用）"
    result = tool.run(ctx=None, limit=1)
    if not result.ok:
        return False, f"作业表不可读：{result.error_code} {result.error}"
    total = (result.data or {}).get("total", 0)
    model = str(get_setting("tutor.multimodal_model", "") or "").strip()
    detail = (
        f"作业表可读，共 {total} 条作业；"
        f"截图解析模型：{'已配置（' + model + '）' if model else '未配置（截图输入将提示改粘贴文字）'}"
    )
    return True, detail


ITEMS = [HealthItem(name="tutor_parse_ready", check=_check, order=60)]
