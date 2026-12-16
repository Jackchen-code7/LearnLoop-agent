"""依赖边界扫描：**插件不许碰内核**。

为何以模块而非评审方式实现边界检查：
边界一旦被突破，后续实现会普遍效仿；且此类越界不会立即报错
（`from infra.models import db` 在插件中可正常执行），仅在内核重构时集中暴露。

规则（公约第 4 条）：

  允许：标准库、第三方库、`core.host`、`core.contracts.*`、插件内部相对导入
  禁止：`api` / `agent` / `infra` / `domains` / `config` / `utils` / `tools`
        以及其他 `core.*` 子模块（注册表、加载器、错误目录）
  禁止：绝对导入 `plugins.xxx`（应改为包内相对导入，否则换插件目录名就失效）

`scripts/check_boundaries.py` 与 CI 调的是同一份实现，本地与远端判定一致。
"""

import ast
from dataclasses import dataclass
from pathlib import Path

# 允许插件使用的平台模块（前缀匹配）
ALLOWED_PLATFORM_PREFIXES = ("core.host", "core.contracts")

# 平台内部模块根（一旦出现在插件 import 里就是越界）
FORBIDDEN_ROOTS = {
    "api",
    "agent",
    "infra",
    "domains",
    "config",
    "utils",
    "tools",
}

FORBIDDEN_MESSAGE = (
    "插件不得直接引用平台内部模块，请改用 core.host 提供的能力"
)

# 插件目录内部自身 import 的平台包名（绝对导入）也不允许
ABS_PLUGIN_PREFIX = "plugins."


@dataclass
class Violation:
    file: str
    line: int
    module: str
    reason: str

    def to_dict(self) -> dict:
        return {
            "file": self.file,
            "line": self.line,
            "module": self.module,
            "reason": self.reason,
        }

    def __str__(self) -> str:
        return f"{self.file}:{self.line}  import {self.module}  -> {self.reason}"


def _check_module(module: str) -> str | None:
    """返回违规原因；None 表示合法。"""
    if not module:
        return None

    root = module.split(".")[0]

    if module == "core" or module.startswith("core."):
        if any(module == p or module.startswith(p + ".") for p in ALLOWED_PLATFORM_PREFIXES):
            return None
        return f"{module} 不是插件可用面（只允许 core.host 与 core.contracts.*）"

    if root in FORBIDDEN_ROOTS:
        return FORBIDDEN_MESSAGE

    if module.startswith(ABS_PLUGIN_PREFIX):
        return "插件内部请用相对导入（from .service import X），不要写绝对包名"

    return None


def scan_file(path: Path) -> list[Violation]:
    violations: list[Violation] = []
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except SyntaxError as exc:
        return [Violation(str(path), exc.lineno or 0, "<syntax>", f"语法错误：{exc.msg}")]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                reason = _check_module(alias.name)
                if reason:
                    violations.append(Violation(str(path), node.lineno, alias.name, reason))
        elif isinstance(node, ast.ImportFrom):
            # 相对导入（level > 0）是插件内部引用，允许
            if getattr(node, "level", 0):
                continue
            module = node.module or ""
            reason = _check_module(module)
            if reason:
                violations.append(Violation(str(path), node.lineno, module, reason))
    return violations


def scan_plugin_dir(root: Path) -> dict:
    """扫描一个插件根目录（每个子目录视为一个插件）。"""
    root = Path(root)
    per_plugin: dict[str, list[dict]] = {}
    total = 0

    if not root.is_dir():
        return {"root": str(root), "plugins": {}, "total": 0, "ok": True}

    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or entry.name.startswith(("_", ".")):
            continue
        found: list[Violation] = []
        for py in sorted(entry.rglob("*.py")):
            # tests/ 下的文件允许直接引用内核：测试需要造数据、直连数据库，
            # 用 Host API 反而会绕远路。实现代码（插件主体）没有这个豁免。
            rel = py.relative_to(entry).as_posix()
            if rel.startswith("tests/"):
                continue
            found.extend(scan_file(py))
        per_plugin[entry.name] = [v.to_dict() for v in found]
        total += len(found)

    return {
        "root": str(root),
        "plugins": per_plugin,
        "total": total,
        "ok": total == 0,
    }


def scan_file_map(files: list) -> list[dict]:
    """扫描一组显式文件（CI 只检改动文件时用）。"""
    out: list[dict] = []
    for item in files:
        out.extend(v.to_dict() for v in scan_file(Path(item)))
    return out
