"""E1 工具扩展点：最小的一个工具。

工具名全局唯一（跨插件），建议带插件短前缀（demo_、kb_、tut_），
避免撞名后要在别人的分支上改名。
"""

from core.host import Tool, ToolResult, ToolSpec

# 每个工具都要有明确的用途说明；模型就是靠 description 判断什么时候该调它。
MAX_ECHO_CHARS = 2000


class EchoTool(Tool):
    spec = ToolSpec(
        name="demo_echo",
        description="把传入的文本原样返回。用于验证工具注册、编排调用、轨迹落库是否打通。",
        schema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "要回显的文本，不超过 2000 字"},
            },
            "required": ["text"],
        },
        timeout_ms=5000,
        max_retry=0,
        error_codes=["DEMO_HELLO_EMPTY", "DEMO_HELLO_TOO_LONG"],
        idempotent=True,
    )

    def run(self, ctx, **kwargs) -> ToolResult:
        text = str(kwargs.get("text") or "").strip()
        if not text:
            return ToolResult.failure("DEMO_HELLO_EMPTY", "text 为空或全是空白")
        if len(text) > MAX_ECHO_CHARS:
            return ToolResult.failure(
                "DEMO_HELLO_TOO_LONG", f"文本 {len(text)} 字，超过上限 {MAX_ECHO_CHARS}"
            )
        # summary 是给事件流与轨迹用的一句话；不写它前端就只能显示 JSON 截断串
        return ToolResult.success(
            {"text": text, "length": len(text)},
            summary=f"回显 {len(text)} 个字符",
        )


# 加载器读的就是这个属性名（manifest 里写 tools.py:TOOLS）
TOOLS = [EchoTool()]
