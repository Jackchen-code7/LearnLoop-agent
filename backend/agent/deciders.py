"""决策源：决定"下一步做什么"。

需求 NFR-T1 要求「决策循环须可注入替代决策源」——这是本模块存在的唯一理由，
也是整个 Agent 可测试性的地基。两个实现：

  - ScriptedDecider：按预设序列返回，用于验证编排分支（正常/失败/超步数/人工中断）
  - LLMDecider：真实模型决策，通过 function calling 选择工具

两者接口完全一致，编排循环对它们无感知。没有这一层，
"模型输出不确定"就会成为放弃测试的理由。
"""

import json
import logging
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

KIND_TOOL = "tool"
KIND_FINAL = "final"
KIND_HUMAN = "need_human"


@dataclass
class Decision:
    kind: str
    tool: str = ""
    args: dict = field(default_factory=dict)
    reason: str = ""
    content: str = ""
    question: str = ""
    tokens: int = 0

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "tool": self.tool,
            "args": self.args,
            "reason": self.reason,
            "content": self.content,
            "question": self.question,
        }


class BaseDecider:
    def decide(self, ctx) -> Decision:
        raise NotImplementedError


class ScriptedDecider(BaseDecider):
    """按预设序列返回决策。序列耗尽即宣布完成。

    这是 D3 验证编排通路的默认决策源，也是后续自动化测试的主力：
    想测"工具失败后换路"，就写一段包含失败工具的脚本，不需要真模型。
    """

    def __init__(self, script: list[Decision], final_text: str = "预设序列已执行完毕"):
        self._script = list(script)
        self._final_text = final_text

    def decide(self, ctx) -> Decision:
        if not self._script:
            return Decision(kind=KIND_FINAL, content=self._final_text)
        return self._script.pop(0)


SYSTEM_PROMPT = """你是「媒体知识化 Agent 平台」的任务编排器。

你的职责不是亲自完成任务，而是决定**下一步调用哪个工具**。

规则：
1. 每次只决定一个动作：调用一个工具，或宣布任务完成。
2. 调用工具时，参数必须严格符合该工具的参数定义，不得臆造参数。
3. 若工具执行失败，判断是重试、改走其他工具、还是放弃，并在 reason 中说明理由。
4. 当所需结果已经具备，或已无有价值的下一步时，给出最终结论。
5. 只能从给定工具清单中选择，不得臆造工具名。
6. 若必须由用户提供信息才能继续，说明需要问什么。"""


class LLMDecider(BaseDecider):
    """真实模型决策。通过 function calling 获取结构化选择。"""

    def __init__(self, registry):
        from infra.llm import gateway

        self.registry = registry
        self.gateway = gateway()

    def decide(self, ctx) -> Decision:
        user_prompt = (
            f"任务类型：{ctx.task_type}\n"
            f"任务输入：{json.dumps(ctx.params, ensure_ascii=False)}\n\n"
            f"已执行步骤：\n{ctx.history_text()}\n\n"
            f"可用工具：\n{self.registry.describe()}\n\n"
            f"请决定下一步。"
        )
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        resp = self.gateway.chat(messages, tools=self.registry.schemas())
        message = resp["message"]
        tokens = resp.get("total_tokens", 0)

        calls = getattr(message, "tool_calls", None)
        if calls:
            call = calls[0]
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            return Decision(
                kind=KIND_TOOL,
                tool=call.function.name,
                args=args,
                reason=(message.content or "").strip()[:200],
                tokens=tokens,
            )

        content = (getattr(message, "content", "") or "").strip()
        return Decision(kind=KIND_FINAL, content=content, tokens=tokens)
