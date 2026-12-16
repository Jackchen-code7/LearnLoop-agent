"""健康项注册表（E9 落地）。

`/api/health` 是运维与演示的同一入口。插件把"我这个插件现在能不能用"
挂上来，而不是各自再造一个 `/api/xxx/status`——那会让"到底哪坏了"
永远说不清。
"""

from core.contracts.api import HealthItem


class HealthRegistry:
    def __init__(self) -> None:
        self._items: list[HealthItem] = []

    def register(self, item: HealthItem, *, owner: str = "") -> None:
        if not isinstance(item, HealthItem):
            raise ValueError("health 扩展点必须返回 list[HealthItem]")
        if not item.name:
            raise ValueError("健康项 name 不得为空")
        if not callable(item.check):
            raise ValueError(f"健康项 {item.name} 的 check 必须可调用")
        if not item.owner:
            item.owner = owner
        self._items.append(item)

    def all(self) -> list[HealthItem]:
        return sorted(self._items, key=lambda i: (i.order, i.name))

    def run_all(self) -> dict:
        out: dict[str, dict] = {}
        for item in self.all():
            out[item.name] = item.run()
        return out

    def catalog(self) -> list[dict]:
        return [item.to_dict() for item in self.all()]

    def reset(self) -> None:
        self._items.clear()


_REGISTRY = HealthRegistry()


def registry() -> HealthRegistry:
    return _REGISTRY


def reset() -> None:
    _REGISTRY.reset()
