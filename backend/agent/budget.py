"""预算与步数控制（需求 5.5 节）。

三条硬上限：回合数、执行时长、token 消耗。
超限不是异常，而是**正常的终止路径之一**——任务进入"部分完成"，
保留已有成果，允许学生续跑。把超限处理成崩溃或报错，
用户会丢掉已经付出了成本的部分成果。
"""

import time
from dataclasses import dataclass

from config import constants
from config.settings import load_settings


@dataclass
class Budget:
    max_steps: int
    max_seconds: int
    token_limit: int

    steps_used: int = 0
    tokens_used: int = 0
    started_at: float = 0.0

    @classmethod
    def from_settings(cls) -> "Budget":
        """从用户设置构造，并把上限夹紧在常量硬上限之内。

        设置可以被调小（更保守），但不能被调大突破常量——
        否则"预算封顶"这条约束等于没有。
        """
        b = load_settings()["budget"]
        return cls(
            max_steps=max(1, min(int(b.get("max_steps", 40)), constants.LIMIT_MAX_STEPS)),
            max_seconds=max(
                30, min(int(b.get("max_task_seconds", 1800)), constants.LIMIT_MAX_TASK_SECONDS)
            ),
            token_limit=max(1000, int(b.get("token_limit", 500000))),
        )

    def start(self) -> None:
        self.started_at = time.time()

    def tick(self) -> None:
        self.steps_used += 1

    def add_tokens(self, n: int) -> None:
        self.tokens_used += max(0, int(n or 0))

    def exceeded(self) -> tuple[bool, str]:
        if self.steps_used >= self.max_steps:
            return True, f"达到最大回合数 {self.max_steps}"
        if self.started_at and (time.time() - self.started_at) >= self.max_seconds:
            return True, f"达到最长执行时长 {self.max_seconds}s"
        if self.tokens_used >= self.token_limit:
            return True, f"达到 token 预算 {self.token_limit}"
        return False, ""

    def snapshot(self) -> dict:
        return {
            "steps_used": self.steps_used,
            "max_steps": self.max_steps,
            "tokens_used": self.tokens_used,
            "token_limit": self.token_limit,
            "elapsed_seconds": round(time.time() - self.started_at, 1) if self.started_at else 0,
        }
