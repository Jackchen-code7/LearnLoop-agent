"""契约层：插件与平台之间的**唯一**接口定义。

平台内任何模块都可以 import 这里；插件也可以 import 这里（这是允许的）。
契约只描述形状，不含业务实现。
"""

from core.contracts.api import HealthItem
from core.contracts.manifest import EXTENSION_POINTS, PluginManifest, from_module
from core.contracts.plugin_settings import (
    RESERVED_GROUPS,
    SettingsContribution,
    SettingsGroup,
)
from core.contracts.task import TaskType
from core.contracts.tool import Tool, ToolResult, ToolSpec

__all__ = [
    "EXTENSION_POINTS",
    "HealthItem",
    "PluginManifest",
    "RESERVED_GROUPS",
    "SettingsContribution",
    "SettingsGroup",
    "TaskType",
    "Tool",
    "ToolResult",
    "ToolSpec",
    "from_module",
]
