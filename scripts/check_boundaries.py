"""边界检查：插件有没有 import 平台内部模块。

在仓库根目录执行：

    python 基本框架/scripts/check_boundaries.py            # 检查 backend/plugins
    python 基本框架/scripts/check_boundaries.py --json      # 输出 JSON（CI 用）
    python 基本框架/scripts/check_boundaries.py --files a.py b.py

退出码：0 = 全部合规；1 = 存在越界。
CI 与本地 pre-commit 调的是同一份实现（core/boundary.py），判定不会两处不一致。
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from core.boundary import scan_file, scan_plugin_dir  # noqa: E402

DEFAULT_ROOT = BACKEND / "plugins"


def main() -> int:
    parser = argparse.ArgumentParser(description="检查插件依赖边界")
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help="插件根目录")
    parser.add_argument("--files", nargs="*", default=None, help="只检查这些文件")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    if args.files:
        violations: list[dict] = []
        for item in args.files:
            violations.extend(v.to_dict() for v in scan_file(Path(item)))
        report = {"ok": not violations, "total": len(violations), "violations": violations}
    else:
        scanned = scan_plugin_dir(Path(args.root))
        report = {
            "ok": scanned["ok"],
            "root": scanned["root"],
            "total": scanned["total"],
            "plugins": scanned["plugins"],
        }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif report["ok"]:
        count = len(report.get("plugins", {}))
        print(f"[boundary] 通过：{count} 个插件目录，0 处越界")
    else:
        print("[boundary] 发现越界 import：", file=sys.stderr)
        if "violations" in report:
            for item in report["violations"]:
                print(f"  {item['file']}:{item['line']}  {item['module']}  -> {item['reason']}",
                      file=sys.stderr)
        else:
            for plugin, items in report["plugins"].items():
                for item in items:
                    print(f"  [{plugin}] {item['file']}:{item['line']}  {item['module']}  -> {item['reason']}",
                          file=sys.stderr)
        print("\n修法：改用 core.host 提供的能力；插件内部用相对导入（from .service import X）。",
              file=sys.stderr)

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
