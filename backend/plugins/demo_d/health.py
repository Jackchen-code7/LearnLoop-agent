"""健康项：报告组入口已加载。

注意这里**不查询插件加载报告**：
  1. 插件不得引用 `core.loader` 等内核模块（边界规则，CI 会拦截）；
  2. 依赖链的完整性由加载器保证——若 `demo.b` / `demo.c` / `demo.e` 任一缺失，
     本插件根本不会加载，这段检查也不会被执行。

因此健康项只声明"入口已就绪"这一事实；依赖链的实际状态由
`/api/platform/groups` 与设置页的插件清单呈现。
"""

from core.host import HealthItem


def _check() -> tuple:
    return True, "组入口 demo.d 已加载（依赖链完整性由加载器保证）"


ITEMS = [HealthItem(name="demo_d", check=_check, order=23)]
