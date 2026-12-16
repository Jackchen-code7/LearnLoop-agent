"""蓝图注册表（E2 落地）。

平台把"注册哪些蓝图"从硬编码列表改成插件声明。三条约束：

  1. 每个蓝图必须有非空 `url_prefix`——没有前缀的蓝图会占用整个站点的根路径，
     一旦两个插件都这么干，冲突现场极难排查。
  2. 插件蓝图不得使用 `/api` 这个裸前缀（那是平台命名空间），
     推荐 `/api/plugins/<插件 id>`。
  3. 蓝图名（`bp.name`）全局唯一，Flask 的端点名依赖它。
"""

from flask import Blueprint

_PLATFORM_PREFIXES = ("/api", "/api/", "")


class BlueprintRegistry:
    def __init__(self) -> None:
        self._bps: list[Blueprint] = []
        self._owners: dict[str, str] = {}

    def register(self, bp: Blueprint, *, owner: str = "", allow_platform: bool = False) -> None:
        problems = validate(bp, owner=owner, allow_platform=allow_platform)
        if problems:
            raise ValueError(
                f"蓝图 {getattr(bp, 'name', '?')!r} 不合规，拒绝注册：{'; '.join(problems)}"
            )
        self._bps.append(bp)
        self._owners[bp.name] = owner or "(platform)"

    def all(self) -> list[Blueprint]:
        return list(self._bps)

    def owner_of(self, name: str) -> str:
        return self._owners.get(name, "")

    def catalog(self) -> list[dict]:
        return [
            {
                "name": bp.name,
                "url_prefix": bp.url_prefix or "",
                "owner": self._owners.get(bp.name, ""),
            }
            for bp in self._bps
        ]

    def reset(self) -> None:
        self._bps.clear()
        self._owners.clear()


def validate(bp, *, owner: str = "", allow_platform: bool = False) -> list[str]:
    problems: list[str] = []
    if not isinstance(bp, Blueprint):
        return ["必须返回 flask.Blueprint 实例"]

    prefix = (bp.url_prefix or "").rstrip("/")
    if not prefix:
        problems.append("url_prefix 不得为空")
    elif not prefix.startswith("/"):
        problems.append("url_prefix 必须以 / 开头")
    elif prefix in _PLATFORM_PREFIXES and not allow_platform:
        problems.append(
            "不得占用平台命名空间 /api；插件请使用 /api/plugins/<插件 id>"
        )

    if not bp.name:
        problems.append("蓝图 name 不得为空")
    return problems


_REGISTRY = BlueprintRegistry()


def registry() -> BlueprintRegistry:
    return _REGISTRY


def reset() -> None:
    _REGISTRY.reset()
