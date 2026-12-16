"""健康项：空白插件没有可检查的状态，只声明自身已加载。"""

from core.host import HealthItem


def _check() -> tuple:
    return True, "空白插件 A：单插件组，提供空白功能界面"


ITEMS = [HealthItem(name="demo_a", check=_check, order=20)]
