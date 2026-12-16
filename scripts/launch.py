#!/usr/bin/env python3
"""一键启动器（仅依赖标准库）。

设计目标：在未激活 conda 环境、未安装前端依赖、存在残留进程的情况下，
仍然可以用一条命令把平台启动起来。

它解决四个具体问题：

  1. 解释器不确定。启动器按优先级探测候选解释器，并逐个验证
     `import flask, flask_sqlalchemy, dotenv` 能否通过，选中第一个可用的；
     失败时打印每个候选的失败原因，而不是抛一句 ModuleNotFoundError。
  2. 前端依赖未安装。首次启动自动执行 `npm install`。
  3. 端口被旧进程占用。启动前检测 5000/5173，给出明确处置方式。
  4. 服务是否"真的就绪"未知。轮询 /api/health 与 5173 端口，就绪后才打开浏览器。

用法（由 start.cmd 调用，也可直接执行）：

    python scripts/launch.py                  # 后端 + 前端
    python scripts/launch.py --backend-only   # 仅后端
    python scripts/launch.py --stop           # 停止
    python scripts/launch.py --data-dir D:\\mkapp-dev
    python scripts/launch.py --no-browser
    python scripts/launch.py --python <path-to-python.exe>
    python scripts/launch.py --force          # 端口被占用时仍然尝试启动

退出码：0 正常；1 启动失败；130 用户中断。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
DEFAULT_DATA = ROOT / "data"

REQUIRED_MODULES = "import flask, flask_sqlalchemy, dotenv"
BACKEND_PORT = 5000
FRONTEND_PORT = 5173

IS_WINDOWS = os.name == "nt"
CREATE_NEW_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------
def step(msg: str) -> None:
    print(f"[start] {msg}", flush=True)


def warn(msg: str) -> None:
    print(f"[warn ] {msg}", flush=True)


def die(msg: str, code: int = 1) -> None:
    print(f"[error] {msg}", file=sys.stderr, flush=True)
    raise SystemExit(code)


def tail(path: Path, lines: int = 30) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "(日志文件不可读)"
    return "\n".join(content[-lines:])


# ---------------------------------------------------------------------------
# 解释器探测
# ---------------------------------------------------------------------------
def candidate_pythons(explicit: str | None):
    """按优先级产出 (路径, 说明)。只产出真实存在的文件。"""
    seen: set = set()

    def emit(path_like, label):
        if not path_like:
            return None
        path = Path(path_like)
        if not path.is_file():
            return None
        key = str(path.resolve()).lower()
        if key in seen:
            return None
        seen.add(key)
        return path, label

    ordered = []
    if explicit:
        ordered.append((explicit, "--python 指定"))
    if os.environ.get("MKAPP_PYTHON"):
        ordered.append((os.environ["MKAPP_PYTHON"], "环境变量 MKAPP_PYTHON"))

    venv = ROOT / (".venv/Scripts/python.exe" if IS_WINDOWS else ".venv/bin/python")
    ordered.append((str(venv), "项目虚拟环境 .venv"))
    ordered.append((sys.executable, "当前解释器"))

    conda_bases = []
    if os.environ.get("MKAPP_CONDA_HOME"):
        conda_bases.append(os.environ["MKAPP_CONDA_HOME"])
    if IS_WINDOWS:
        conda_bases += [f"{drive}:\\miniconda" for drive in ("C", "D", "E", "F")]
    conda_bases += [
        r"C:\ProgramData\miniconda3", r"C:\ProgramData\anaconda3",
        str(Path.home() / "miniconda3"), str(Path.home() / "anaconda3"),
    ]
    for base in conda_bases:
        envs = Path(base) / "envs"
        if envs.is_dir():
            try:
                for env_dir in sorted(envs.iterdir()):
                    exe = env_dir / ("python.exe" if IS_WINDOWS else "bin/python")
                    if exe.is_file():
                        ordered.append((str(exe), f"conda 环境 {env_dir.name}"))
            except OSError:
                continue

    for name in ("python", "python3"):
        found = shutil.which(name)
        if found:
            ordered.append((found, f"PATH 中的 {name}"))

    for path_like, label in ordered:
        hit = emit(path_like, label)
        if hit:
            yield hit


def python_has_deps(exe: Path) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [str(exe), "-c", REQUIRED_MODULES],
            capture_output=True,
            timeout=25,
        )
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"
    if proc.returncode == 0:
        return True, "ok"
    detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
    return False, detail[-1] if detail else f"退出码 {proc.returncode}"


def pick_python(explicit: str | None) -> tuple[Path, list]:
    tried: list = []
    for exe, label in candidate_pythons(explicit):
        ok, detail = python_has_deps(exe)
        tried.append((label, str(exe), ok, detail))
        if ok:
            return exe, tried
    return None, tried


def print_python_report(tried: list) -> None:
    print("\n可用的后端解释器要求：可以执行 `" + REQUIRED_MODULES + "`。\n")
    print(f"{'来源':<22}{'解释器':<58}{'结果'}")
    print("-" * 110)
    for label, exe, ok, detail in tried:
        mark = "可用" if ok else "不可用"
        print(f"{label:<22}{exe:<58}{mark}")
        if not ok:
            print(f"{'':<22}{'':<58}{detail}")
    print(
        "\n处置方式（任选其一）：\n"
        "  1) 在本仓库创建虚拟环境并安装依赖：\n"
        "       cd backend\n"
        "       python -m venv ../.venv\n"
        "       ..\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt\n"
        "  2) 直接指定已有环境：\n"
        "       start.cmd --python <path-to-python.exe>\n"
        "  3) 设置环境变量 MKAPP_PYTHON 指向该解释器后再次执行 start.cmd。\n"
    )


# ---------------------------------------------------------------------------
# 端口与进程
# ---------------------------------------------------------------------------
def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def port_listener_pid(port: int) -> int | None:
    """Windows 下从 netstat 解析监听该端口的 PID。"""
    if not IS_WINDOWS:
        return None
    try:
        out = subprocess.run(
            ["netstat", "-ano"], capture_output=True, text=True, timeout=15
        ).stdout
    except Exception:  # noqa: BLE001
        return None
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3] == "LISTENING" and parts[1].endswith(f":{port}"):
            try:
                return int(parts[4])
            except ValueError:
                continue
    return None


def process_name(pid: int) -> str:
    if not IS_WINDOWS:
        return ""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=15,
        ).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""
    if not out or out.startswith("INFO:"):
        return ""
    return out.split(",")[0].strip('"').lower()


def kill_tree(pid: int) -> None:
    if IS_WINDOWS:
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
        )
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def read_pid(path: Path) -> int | None:
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def write_pid(path: Path, pid: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(pid), encoding="utf-8")


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
def read_backend_port(data_dir: Path) -> int:
    settings_file = data_dir / "settings.json"
    try:
        raw = json.loads(settings_file.read_text(encoding="utf-8"))
        port = int((raw.get("server") or {}).get("port") or BACKEND_PORT)
        return port if 1 <= port <= 65535 else BACKEND_PORT
    except (OSError, ValueError, TypeError):
        return BACKEND_PORT


def say(msg: str) -> None:
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# 就绪判定
# ---------------------------------------------------------------------------
def wait_backend(port: int, timeout: float = 90.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return True
        except urllib.error.HTTPError as exc:
            # 503 = 服务已响应但数据库不可用，仍算"进程起来了"
            if exc.code == 503:
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.5)
    return False


def wait_port(port: int, timeout: float = 90.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if port_in_use(port):
            return True
        time.sleep(0.5)
    return False


# ---------------------------------------------------------------------------
# 停止
# ---------------------------------------------------------------------------
def stop_all(data_dir: Path, backend_port: int) -> int:
    run_dir = data_dir / "run"
    killed = 0
    for name in ("frontend", "backend"):
        pid = read_pid(run_dir / f"{name}.pid")
        if pid:
            kill_tree(pid)
            killed += 1
            step(f"已停止 {name}（PID {pid}）")
        try:
            (run_dir / f"{name}.pid").unlink()
        except OSError:
            pass

    for port, label in ((backend_port, "后端"), (FRONTEND_PORT, "前端")):
        if not port_in_use(port):
            continue
        pid = port_listener_pid(port)
        if not pid:
            continue
        name = process_name(pid)
        if name in ("python.exe", "pythonw.exe", "node.exe", "cmd.exe"):
            kill_tree(pid)
            killed += 1
            step(f"已停止占用端口 {port} 的进程（{label}，PID {pid}）")
        else:
            warn(f"端口 {port} 被 {name or '未知进程'}（PID {pid}）占用，未终止")

    if not killed:
        step("没有发现运行中的平台进程")
    return 0


# ---------------------------------------------------------------------------
# 启动
# ---------------------------------------------------------------------------
def start_backend(python: Path, data_dir: Path, backend_port: int):
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "backend.log"
    log_file = open(log_path, "wb")

    env = os.environ.copy()
    env["MKAP_DATA_DIR"] = str(data_dir)
    env["PYTHONUNBUFFERED"] = "1"

    proc = subprocess.Popen(
        [str(python), "app.py"],
        cwd=str(BACKEND),
        stdin=subprocess.DEVNULL,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        env=env,
        creationflags=CREATE_NEW_GROUP,
    )
    write_pid(data_dir / "run" / "backend.pid", proc.pid)
    step(f"后端已启动（PID {proc.pid}），日志：{log_path}")
    return proc, log_path, log_file


def ensure_frontend_deps() -> bool:
    if (FRONTEND / "node_modules").is_dir():
        return True

    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        warn("未找到 npm，跳过前端启动。安装 Node.js 18+ 后重试，或使用 --backend-only。")
        return False

    say("[start] 首次启动：安装前端依赖（npm install，可能需要数分钟）……")
    proc = subprocess.run(["cmd", "/c", npm, "install"], cwd=str(FRONTEND)) if IS_WINDOWS \
        else subprocess.run([npm, "install"], cwd=str(FRONTEND))
    if not (FRONTEND / "node_modules").is_dir():
        warn(f"npm install 未成功（退出码 {proc.returncode}），前端未启动")
        return False
    return True


def start_frontend(data_dir: Path):
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "frontend.log"
    log_file = open(log_path, "wb")

    env = os.environ.copy()
    cmd = ["cmd", "/c", npm, "run", "dev"] if IS_WINDOWS else [npm, "run", "dev"]

    proc = subprocess.Popen(
        cmd,
        cwd=str(FRONTEND),
        stdin=subprocess.DEVNULL,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        env=env,
        creationflags=CREATE_NEW_GROUP,
    )
    write_pid(data_dir / "run" / "frontend.pid", proc.pid)
    step(f"前端已启动（PID {proc.pid}），日志：{log_path}")
    return proc, log_path, log_file


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
# 兼容 Windows 习惯的单破折号写法（-Stop / -DataDir）。argparse 的大小写敏感，
# 且单破折号多字符选项存在前缀歧义，因此在解析前统一归一化。
ARG_ALIASES = {
    "-stop": "--stop",
    "-backendonly": "--backend-only",
    "-backend-only": "--backend-only",
    "-datadir": "--data-dir",
    "-data-dir": "--data-dir",
    "-python": "--python",
    "-nobrowser": "--no-browser",
    "-no-browser": "--no-browser",
    "-force": "--force",
}


def normalize_argv(argv: list) -> list:
    return [ARG_ALIASES.get(item.lower(), item) for item in argv]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="launch.py",
        description="媒体知识化平台一键启动器",
        add_help=True,
    )
    parser.add_argument("--stop", action="store_true", help="停止前后端")
    parser.add_argument("--backend-only", action="store_true", help="仅启动后端")
    parser.add_argument("--data-dir", default="", help="数据目录（默认 <仓库根>/data）")
    parser.add_argument("--python", default="", help="后端解释器路径（默认自动探测）")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--force", action="store_true", help="端口被占用时仍尝试启动")
    return parser


def main(argv: list) -> int:
    args = build_parser().parse_args(normalize_argv(argv))

    data_dir = Path(args.data_dir).expanduser().resolve() if args.data_dir \
        else DEFAULT_DATA.resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    backend_port = read_backend_port(data_dir)

    if args.stop:
        return stop_all(data_dir, backend_port)

    # ---- 端口预检 ----
    for port, label in ((backend_port, "后端"), (FRONTEND_PORT, "前端")):
        if port_in_use(port):
            pid = port_listener_pid(port)
            owner = f"（PID {pid}，{process_name(pid) or '未知进程'}）" if pid else ""
            if args.force:
                warn(f"端口 {port}{owner} 已被占用，按 --force 继续尝试")
            else:
                die(
                    f"端口 {port}{owner} 已被占用。\n"
                    f"      处置：先执行 start.cmd --stop 清理残留进程，或改用 --force 覆盖启动。"
                )

    # ---- 解释器 ----
    step("探测后端解释器……")
    python, tried = pick_python(args.python or None)
    if python is None:
        print_python_report(tried)
        return 1
    step(f"使用解释器：{python}")

    # ---- 后端 ----
    backend_proc, backend_log, backend_fh = start_backend(python, data_dir, backend_port)
    step(f"等待 http://127.0.0.1:{backend_port}/api/health 就绪……")
    if not wait_backend(backend_port):
        warn("后端在 90 秒内未就绪，日志尾部：")
        say(tail(backend_log))
        backend_fh.close()
        kill_tree(backend_proc.pid)
        return 1
    step(f"后端就绪：http://127.0.0.1:{backend_port}/api/health")

    frontend_proc = None
    frontend_fh = None
    frontend_url = f"http://127.0.0.1:{FRONTEND_PORT}"

    if not args.backend_only:
        if ensure_frontend_deps():
            frontend_proc, frontend_log, frontend_fh = start_frontend(data_dir)
            step(f"等待 {frontend_url} 就绪……")
            if wait_port(FRONTEND_PORT):
                step(f"前端就绪：{frontend_url}")
            else:
                warn("前端在 90 秒内未就绪，日志尾部：")
                say(tail(frontend_log))
        else:
            frontend_url = f"http://127.0.0.1:{backend_port}/api/health"

    target = frontend_url if (frontend_proc and not args.backend_only) else \
        f"http://127.0.0.1:{backend_port}/api/health"
    if not args.no_browser:
        try:
            webbrowser.open(target)
        except Exception:  # noqa: BLE001
            pass

    say("")
    say("平台已启动。按 Ctrl+C 停止全部服务。")
    say(f"  前端：{frontend_url}" if not args.backend_only else "  前端：未启动（--backend-only）")
    say(f"  后端：http://127.0.0.1:{backend_port}/api/health")
    say(f"  插件：http://127.0.0.1:{backend_port}/api/platform/plugins")
    say(f"  日志：{data_dir / 'logs'}")
    say("")

    try:
        while True:
            if backend_proc.poll() is not None:
                warn("后端进程已退出，日志尾部：")
                say(tail(backend_log))
                break
            if frontend_proc is not None and frontend_proc.poll() is not None:
                warn("前端进程已退出，日志尾部：")
                say(tail(Path(data_dir / "logs" / "frontend.log")))
                break
            time.sleep(1)
    except KeyboardInterrupt:
        say("\n[start] 收到中断信号，正在停止……")
    finally:
        for proc in (frontend_proc, backend_proc):
            if proc is not None and proc.poll() is None:
                kill_tree(proc.pid)
        for fh in (frontend_fh, backend_fh):
            if fh is not None:
                try:
                    fh.close()
                except OSError:
                    pass
        for name in ("frontend", "backend"):
            try:
                (data_dir / "run" / f"{name}.pid").unlink()
            except OSError:
                pass
        step("已停止")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
