"""协作报表：谁提交了多少次、动了哪些插件、有没有越界改别人的目录。

课程要求"每个人多次提交、完成各自部分的开发及合并"。这份报表就是**证据**，
同时也是一道防线：它会把"某人改了别人插件目录"的提交列出来，
让越界在合并前就被看见，而不是在演示前夜才发现冲突。

在仓库根目录执行：

    python 基本框架/scripts/check_commits.py
    python 基本框架/scripts/check_commits.py --since 2026-01-01
    python 基本框架/scripts/check_commits.py --min-per-author 6 --markdown
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

PLUGIN_PATH = re.compile(r"(?:backend/plugins|frontend/src/plugins)/([A-Za-z0-9_.]+)/")

# 平台内核路径：改动它们需要走 chore/core 分支并由组长合并
CORE_PREFIXES = (
    "backend/core/",
    "backend/infra/",
    "backend/agent/",
    "backend/api/",
    "backend/config/",
    "backend/app.py",
    "frontend/src/plugin-host/",
    "frontend/src/router/",
    "frontend/src/api/",
    "frontend/src/components/",
    "frontend/src/views/",
    "scripts/",
)


def git(*args: str) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, "", "git 未安装或不在 PATH 上"


def read_log(since: str | None) -> list[dict]:
    args = ["log", "--pretty=format:@@C@@%H|%an|%ae|%ad|%s", "--date=short", "--name-only"]
    if since:
        args.insert(1, f"--since={since}")
    code, out, err = git(*args)
    if code != 0:
        print(f"[check_commits] 读取 git 日志失败：{err.strip()}", file=sys.stderr)
        return []

    commits: list[dict] = []
    current: dict | None = None
    for line in out.splitlines():
        if line.startswith("@@C@@"):
            if current:
                commits.append(current)
            head = line[5:]
            parts = head.split("|", 4)
            current = {
                "hash": parts[0] if parts else "",
                "author": parts[1] if len(parts) > 1 else "(未知)",
                "date": parts[3] if len(parts) > 3 else "",
                "subject": parts[4] if len(parts) > 4 else "",
                "files": [],
            }
        elif line.strip() and current is not None:
            current["files"].append(line.strip())
    if current:
        commits.append(current)
    return commits


def plugin_of(path: str) -> str | None:
    m = PLUGIN_PATH.search(path.replace("\\", "/"))
    return m.group(1) if m else None


def is_core(path: str) -> bool:
    norm = path.replace("\\", "/")
    return any(norm.startswith(p) for p in CORE_PREFIXES)


def build_report(commits: list[dict]) -> dict:
    per_author: dict[str, dict] = defaultdict(lambda: {
        "commits": 0, "plugins": set(), "core_files": 0, "dates": set(),
    })
    plugin_editors: dict[str, set] = defaultdict(set)
    core_commits = 0

    for commit in commits:
        author = commit["author"]
        row = per_author[author]
        row["commits"] += 1
        row["dates"].add(commit["date"])

        touched_plugins = set()
        touched_core = 0
        for path in commit["files"]:
            plugin = plugin_of(path)
            if plugin:
                touched_plugins.add(plugin)
                plugin_editors[plugin].add(author)
            elif is_core(path):
                touched_core += 1

        row["plugins"] |= touched_plugins
        row["core_files"] += touched_core
        if touched_core:
            core_commits += 1

    return {
        "total_commits": len(commits),
        "authors": {
            name: {
                "commits": row["commits"],
                "active_days": len(row["dates"]),
                "plugins": sorted(row["plugins"]),
                "core_files": row["core_files"],
            }
            for name, row in sorted(per_author.items())
        },
        "plugin_editors": {k: sorted(v) for k, v in sorted(plugin_editors.items())},
        "core_commits": core_commits,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="多人协作提交报表")
    parser.add_argument("--since", default=None, help="起始日期，如 2026-01-01")
    parser.add_argument("--min-per-author", type=int, default=6, help="每人最少提交数（课程要求多次提交）")
    parser.add_argument("--markdown", action="store_true", help="输出 Markdown 表格")
    args = parser.parse_args()

    commits = read_log(args.since)
    if not commits:
        print("[check_commits] 没有读到提交记录。当前目录是 git 仓库吗？先 git init 并至少提交一次。")
        return 0

    report = build_report(commits)
    failed: list[str] = []

    if args.markdown:
        print(f"共 {report['total_commits']} 次提交\n")
        print("| 成员 | 提交数 | 活跃天数 | 涉及插件 | 内核文件改动 |")
        print("| --- | --- | --- | --- | --- |")
        for name, row in report["authors"].items():
            plugins = ", ".join(row["plugins"]) or "—"
            print(f"| {name} | {row['commits']} | {row['active_days']} | {plugins} | {row['core_files']} |")

        print("\n### 插件归属\n")
        print("| 插件目录 | 改动过的成员 | 提示 |")
        print("| --- | --- | --- |")
        for plugin, editors in report["plugin_editors"].items():
            hint = "正常" if len(editors) == 1 else "多人改动：确认是否事先协商"
            print(f"| {plugin} | {', '.join(editors)} | {hint} |")
    else:
        print(f"提交总数：{report['total_commits']}（其中涉及内核文件的提交 {report['core_commits']} 次）\n")
        print(f"{'成员':<16}{'提交':>6}{'活跃天':>8}  {'涉及插件'}")
        print("-" * 72)
        for name, row in report["authors"].items():
            plugins = ", ".join(row["plugins"]) or "—"
            print(f"{name:<16}{row['commits']:>6}{row['active_days']:>8}  {plugins}")
        print("\n插件归属：")
        for plugin, editors in report["plugin_editors"].items():
            flag = "" if len(editors) == 1 else "  <-- 多人改动，确认是否协商过"
            print(f"  {plugin}: {', '.join(editors)}{flag}")

    print()
    for name, row in report["authors"].items():
        if row["commits"] < args.min_per_author:
            failed.append(f"{name} 提交 {row['commits']} 次，低于要求的 {args.min_per_author} 次")

    if failed:
        print("未达标：")
        for item in failed:
            print(f"  - {item}")
        return 1

    print("全部成员提交次数达标。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
