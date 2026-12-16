"""E9 健康项：让"这个插件现在能不能用"出现在 /api/health 里。

注意返回的是 (bool, str)，字符串要写成"人能照着排查的话"，
不要写异常堆栈——健康检查是给演示与运维看的，不是给日志看的。
"""

from core.host import HealthItem, resolve_tool


def _check_echo_tool() -> tuple[bool, str]:
    tool = resolve_tool("demo_echo")
    if tool is None:
        return False, "demo_echo 未注册：检查 manifest 的 tools 扩展点"
    return True, f"demo_echo 已就绪（超时 {tool.spec.timeout_ms}ms）"


ITEMS = [
    HealthItem(name="demo_hello", check=_check_echo_tool, order=10),
]
