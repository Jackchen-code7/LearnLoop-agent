"""E4 任务类型扩展点：注册一种任务，平台就能调度它。

平台完全不知道 `demo_run` 是干什么的——它只知道这个类型的 params 长什么样、
决策源怎么构造。这就是"新增功能不改编排核心"的实现方式。
"""

from core.host import TaskType, final_decision, scripted_decider, tool_decision


def _build_decider(params: dict, registry):
    """(params, registry) -> Decider。registry 可以用来检查工具是否可用。"""
    text = str((params or {}).get("text") or "你好")

    steps = [
        tool_decision("demo_echo", {"text": text}, "先回显一遍输入，确认工具通路"),
        tool_decision("demo_full_note", {"body": f"任务输入：{text}"}, "把输入登记到本插件的表"),
    ]
    return scripted_decider(steps, final_text="示例任务完成：已回显并登记一条记录")


TASKS = [
    TaskType(
        code="demo_run",
        title="示例任务",
        description="回显输入并写入一条本插件的记录（不需要模型）",
        params_schema={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "要处理的文本"},
            },
        },
        build_decider=_build_decider,
    )
]
