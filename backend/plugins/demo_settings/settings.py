"""E3 设置扩展点。

实现时须满足以下三点：

1. `group.key` 必须全局唯一，且不能占用平台保留组
   （server / ui / plugins / model / budget / log）。
2. `defaults` 的键必须与 `fields` 的键**完全一致**（都是完整键 `demo.xxx`），
   否则默认值永远不会生效——平台在加载阶段会直接拒绝这种声明。
3. 校验钩子返回 `[{"key","message"}]`，**只报错不落盘**；
   落盘由平台统一做，插件拿不到写入权。
"""

from core.host import SettingsContribution, SettingsGroup, get_setting


def _validate(patch: dict, merged: dict) -> list[dict]:
    """跨字段一致性校验：平台逐字段检查完之后调用它。"""
    problems: list[dict] = []

    # 例：开了"转大写"却要求"保留原文"，语义自相矛盾
    if merged.get("demo.upper") and merged.get("demo.keep_case"):
        problems.append({
            "key": "demo.keep_case",
            "message": "与「回显转大写」互斥：两者只能开一个",
        })

    return problems


def _check() -> list[dict]:
    """连通性/可用性自检：结果会出现在设置页的「校验」与 /api/health 里。

    这里演示的是"真实取值"，不是"非空判断"——真的去读一遍配置。
    """
    text = get_setting("demo.echo_text", "")
    return [
        {
            "name": "示例回显文本",
            "ok": bool(text),
            "detail": f"当前值：{text!r}" if text else "未配置：填写「回显文本」后保存",
        }
    ]


def _on_change(changed: dict) -> list[str]:
    """配置变更后的收尾。返回给人看的生效提示。"""
    return [f"示例插件设置已更新：{', '.join(sorted(changed))}（立即生效）"]


SETTINGS = SettingsContribution(
    group=SettingsGroup(
        key="demo",
        label="示例插件（demo.settings）",
        note="这一组由插件声明，平台自动渲染；本插件没有任何前端代码",
        order=900,
    ),
    fields={
        "demo.echo_text": {"type": str, "min_len": 1, "label": "回显文本"},
        "demo.upper": {"type": bool, "label": "回显时转大写"},
        "demo.keep_case": {"type": bool, "label": "保留原文大小写（与转大写互斥）"},
        "demo.repeat": {"type": int, "min": 1, "max": 5, "label": "重复次数"},
    },
    defaults={
        "demo.echo_text": "你好，世界",
        "demo.upper": False,
        "demo.keep_case": False,
        "demo.repeat": 1,
    },
    validate=_validate,
    check=_check,
    on_change=_on_change,
)
