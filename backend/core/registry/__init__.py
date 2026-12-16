"""注册表集合：平台在运行期持有的全部"可扩展事实"。

每个注册表都满足两条：**登记时校验**、**运行期只读**。
插件加载是唯一写入时机（由 core.loader 两阶段执行）。
"""

from core.registry import blueprints, errors, health
from core.registry import settings as settings_reg
from core.registry import tasks, tools

__all__ = ["blueprints", "errors", "health", "settings_reg", "tasks", "tools", "reset_all"]


def reset_all() -> None:
    """清空全部注册表。仅用于测试与热重载，运行期不得调用。"""
    tools.reset()
    tasks.reset()
    blueprints.reset()
    health.reset()
    settings_reg.reset()
