"""错误码：前缀必须是 DEMO_HELLO_（插件 id 大写、点换下划线）。

不遵守前缀的插件在加载阶段就会被拒绝——错误码是跨模块的公共词汇，
两个插件用同一个码表示不同含义时，前端与 Agent 的处置会互相矛盾。
"""

from core.host import CAT_INPUT, ErrorInfo

ERRORS = {
    "DEMO_HELLO_EMPTY": ErrorInfo(CAT_INPUT, "回显文本不能为空，请传入 text 参数"),
}
