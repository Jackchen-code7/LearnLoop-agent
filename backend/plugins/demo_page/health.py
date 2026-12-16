"""健康项：前端插件的后端部分没有状态，这里只报"已随平台启动"。"""

from core.host import HealthItem


def _check() -> tuple[bool, str]:
    return True, "前端页面由 Vite 静态发现，无需后端接口"


ITEMS = [HealthItem(name="demo_page", check=_check, order=11)]
