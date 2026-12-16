"""接口与健康项契约（E2 / E9）。

E2 接口：插件返回 Flask Blueprint。**插件自己的蓝图必须挂在自己
明确定义的 url_prefix 下**（`/api/plugins/...` 或插件自定义前缀），
平台只做登记与纠错，不替插件改路径——路径是插件的对外承诺。

E9 健康项：插件可以往 `/api/health` 里贡献一条检查，
让"插件是否可用"在同一个地方可见，而不是各自造一个状态接口。
"""

from dataclasses import dataclass
from typing import Callable


@dataclass
class HealthItem:
    """一条健康检查。check 返回 (是否正常, 给人看的说明)。"""

    name: str
    check: Callable[[], tuple]
    owner: str = ""
    order: int = 100

    def run(self) -> dict:
        try:
            ok, detail = self.check()
            return {"ok": bool(ok), "detail": str(detail), "owner": self.owner}
        except Exception as exc:  # noqa: BLE001
            # 健康检查自己出错 = 不健康，而不是把整个 /api/health 拖崩
            return {"ok": False, "detail": f"检查执行失败：{exc}", "owner": self.owner}

    def to_dict(self) -> dict:
        return {"name": self.name, "owner": self.owner, "order": self.order}
