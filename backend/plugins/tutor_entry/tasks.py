"""E4 任务类型：tutoring（对已解析作业执行方案规划 + 知识库关联）。"""

from core.host import TaskType, final_decision, tool_decision


class TutoringDecider:
    """无状态决策：先调用 tutor_plan_steps，失败则不宣布完成而是抛出，让任务终态为 FAILED。"""

    def __init__(self, params: dict):
        self.params = dict(params or {})

    def decide(self, ctx):
        aid = str(self.params.get("assignment_id") or "").strip()
        if not ctx.observations:
            return tool_decision(
                "tutor_plan_steps",
                {"assignment_id": aid},
                "解析作业拆解步骤并调用 kb_search 关联知识点",
            )
        last = ctx.observations[-1]
        if last.ok:
            return final_decision("作业辅导步骤已生成")
        raise RuntimeError(f"作业规划失败：{last.brief}")


def _build_decider(params: dict, registry):
    return TutoringDecider(params)


TASKS = [
    TaskType(
        code="tutoring",
        title="作业辅导",
        description="对已解析并持久化的作业执行步骤规划，并调用 kb_search 关联知识点",
        params_schema={
            "type": "object",
            "properties": {
                "assignment_id": {
                    "type": "string",
                    "description": "已通过提交/解析生成的作业 id",
                },
            },
        },
        build_decider=_build_decider,
    )
]
