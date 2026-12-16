"""健康项：纯占位插件，只声明自身已加载。"""

from core.host import HealthItem


def _check() -> tuple:
    return True, "空白插件 B：依赖链底层，无界面"


ITEMS = [HealthItem(name="demo_b", check=_check, order=21)]
